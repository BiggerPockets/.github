# .github

Org-wide GitHub defaults and shared reusable workflows.

## Reviews by BiggiePockets

`.github/workflows/biggiepockets-review.yml` is a **reusable** workflow that runs a
two-stage AI code review on a pull request:

1. **First pass** — reviews the diff against the PR's JIRA ticket and writes findings.
2. **Verify & synthesize** — validates the first pass's findings, reviews the diff
   independently (grepping for callers/tests, factoring in the existing PR discussion),
   checks the change against the ticket's acceptance criteria, and decides a single verdict.

Both stages run on [pi](https://www.npmjs.com/package/@earendil-works/pi-coding-agent)
against models listed in `scripts/pi/models.json`; either stage can run any of them. An
unlisted slug fails the run early, by name, because pi could not resolve it.

The **BiggiePockets** service account then submits the resulting `approve` /
`request_changes` review on the PR. If the PR has no `BIG-XXXXX` key in its title (or the
ticket can't be fetched), the review degrades gracefully to a diff-based review instead of
failing.

The two stages run as separate GitHub Actions jobs. The first pass uploads the reviewed
commit's diff, ticket/discussion context, and findings as a short-lived artifact; Stage 2
downloads that immutable handoff. If Stage 2 is rate-limited, use **Re-run failed jobs** on
the workflow run. GitHub reruns only the Stage 2 job, reusing the completed first pass
instead of paying for it again.

The jobs are named for what the stage does, not for what runs it: `first_pass` and
`synthesis`, taking a `first_pass_model` and a `synthesis_model` input. Both stages run on
pi, against whichever models those inputs name. The Datadog spans still name the harness:
`pi.first_pass` and `pi.synthesize`.

The review logic lives centrally in this repo. Each consuming repo only adds a thin
**caller** workflow that owns the triggers and gating and delegates to this one.

### Installing it in a repo

Do this once per repo you want BiggiePockets to review.

#### 1. Install nothing

Both stages run [`@earendil-works/pi-coding-agent`](https://www.npmjs.com/package/@earendil-works/pi-coding-agent),
a plain npm CLI that the workflow installs onto the runner itself (`npm install -g`).
There is no GitHub app, no OIDC, and no per-repo installation. pi authenticates to
OpenRouter with the shared `OPENROUTER_API_KEY` described below — no OAuth login or
personal token is required.

#### 2. Add the caller workflow

Create `.github/workflows/biggiepockets-review.yml` in the target repo:

```yaml
name: BiggiePockets Code Review

# Thin caller for the org-wide reusable review workflow in BiggerPockets/.github.
# This file owns the triggers and gating; the review logic lives centrally.
on:
  pull_request:
    types: [review_requested]
  workflow_dispatch:
    inputs:
      pr:
        description: 'PR number to review'
        required: true
        type: string

# The reusable workflow's jobs need read scopes. Declare them explicitly so the
# caller works regardless of the repo's default token permissions.
permissions:
  contents: read
  pull-requests: read

jobs:
  review:
    # React to a manual dispatch, or to BiggiePockets specifically being requested.
    if: >-
      github.event_name == 'workflow_dispatch' ||
      github.event.requested_reviewer.login == 'BiggiePockets'
    uses: BiggerPockets/.github/.github/workflows/biggiepockets-review.yml@main
    with:
      pr: ${{ github.event.pull_request.number || inputs.pr }}
      # The BiggerPockets/.github ref to resolve review prompts from. Defaults to `main`,
      # so callers tracking `@main` can omit it. If you pin the `uses:` ref above to a tag
      # or SHA, pass the matching ref here too — otherwise prompts silently track main.
      registry_ref: main
      # OpenRouter slug for the Stage 2 (pi) pass, used when the SYNTHESIS_MODEL Actions
      # variable is unset (the reusable workflow reads that variable itself, and it wins
      # when set). Omit it to fall back to claude-sonnet-5.5; the slug must be one of the
      # models listed in `scripts/pi/models.json`.
      # synthesis_model: anthropic/claude-sonnet-5.5
      # OpenRouter slug for the Stage 1 first pass, used when the FIRST_PASS_MODEL Actions
      # variable is unset (the reusable workflow reads that variable itself, and it wins
      # when set). Omit it to fall back to gpt-5.6-luna; the slug must be one of the models
      # listed in `scripts/pi/models.json`.
      # first_pass_model: openai/gpt-5.6-luna
    secrets: inherit
```

#### 3. Make the secrets available

The reusable workflow consumes several secrets via `secrets: inherit`: credentials for the
the AI review provider (`OPENROUTER_API_KEY`, shared by both stages),
an Atlassian email + API token to fetch the PR's JIRA ticket for intent, and a personal access
token for the BiggiePockets service account that submits the review. Configure them as
**organization secrets** (recommended — set once, available to every repo) or as per-repo
secrets if you prefer to scope them.

It also reports per-review traces to the `biggiepockets-review` app in Datadog LLM
Observability via `secrets.DATADOG_API_KEY`: verdict, timing, prompt template and version
(tracked as prompts, see below), the model each
stage ran (`FIRST_PASS_MODEL`/`SYNTHESIS_MODEL` env vars in the workflow — both are
OpenRouter model slugs and must be set; each comes from its Actions variable when set and
otherwise from its input, `first_pass_model` and `synthesis_model`, so a repo's models are
visible in its own traces), and the actual
findings text from the
first pass and the summary Stage 2 wrote,
so review quality is inspectable, not just counted. This secret is optional — reviews still
run and post normally without it, but no metrics are reported.

The exact secret names each step expects are visible in the `env:` and `with:` blocks of
[`.github/workflows/biggiepockets-review.yml`](.github/workflows/biggiepockets-review.yml).

#### Cost tracking (Datadog LLM Observability)

`secrets.DATADOG_API_KEY` also turns on cost tracking. Every LLM span in the review
trace carries its token usage — input, output, total, and cached-read counts — under
`metrics`, and Datadog prices the span from its own model pricing catalog. Cost is
therefore attributed per pass and per model on the same trace as the quality metrics,
and shows up in LLM Observability's spend views without a separate report.

For the catalog to recognise a model, a span has to name it the way Datadog does: the
bare model and the provider that originated it. The workflow runs everything through
OpenRouter, whose slugs look like `openai/gpt-5.6-sol`, so `scripts/llm-usage.py`
splits the slug into `model_name: gpt-5.6-sol` / `model_provider: openai` and records
the routing as a `gateway:openrouter` tag.

Cost is never computed in the reporting script: `scripts/llm-usage.py` holds no rate
table. Instead each span carries whichever of the two things Datadog needs. For a model
in the catalog, token counts are enough. For one it does not carry, the span reports a
`total_cost` metric taken at face value.

Both passes record usage the same way. pi runs in `--mode json` and writes a JSON event
stream. Every assistant message carries the token usage of its own request and, on
OpenRouter, the request's generation id (`responseId`). `scripts/llm-usage.py` adds the
tokens up over the pass and looks each generation up through OpenRouter's
`GET /api/v1/generation`, which returns what OpenRouter charged for it. The sum is the
span's `total_cost`. If any turn cannot be looked up, the span carries no cost. Nothing in
this repository stores a model's price or estimates a cost from one: prices change on
OpenRouter's schedule and nothing here would keep a copy current. Every model either
stage may run on is pinned, without prices, in `scripts/pi/models.json` (the catalog pi ships predates them, and the live catalog refresh is
a background fetch, not a startup step — a committed pin is what makes a fresh runner
deterministic); adding or rolling a model means changing that file in the same commit.
Each stage reads its own event stream and hands the totals to the reporting job. Only
usage objects and generation ids are read — never message content, transcripts, prompts,
or diffs.

Each span also carries a **`turn_count`**. A pass's token counts are totals over its turns,
so a multi-turn pass counts its conversation prefix once per turn: a first pass showing
1.15M input tokens is a ~29-turn session over an ~80k working context, not an 1.15M-token
prompt. Without the turn count those two are indistinguishable, and sizing a context
window off the cumulative figure would demand roughly fourteen times what the pass needs.

Two **organization-level variables** (`vars`, not secrets — **Settings → Secrets and
variables → Actions → Variables** at the org level) configure where the trace lands.
Both are optional, and nothing here is committed to the repository:

- `DD_SITE` — the Datadog site to report to (e.g. `datadoghq.eu`, `us5.datadoghq.com`).
  Defaults to the public `datadoghq.com`. Set this to the organization's actual site;
  a private or internal Datadog hostname belongs in this variable and nowhere else.
- `DD_LLMOBS_ML_APP` — the LLM Obs `ml_app` the review trace is grouped under.
  Defaults to `biggiepockets-review`.

Cost tracking is best-effort and never fails a review. With no `DATADOG_API_KEY` the
whole reporting step is skipped, and a missing event stream, an absent rollout, or
malformed usage data degrades to fewer metrics on the span.

#### Endpoint routing and attribution

OpenRouter is a gateway. One model slug is served by many endpoints — as of writing,
`deepseek-v4.1-flash` by 23 of them, spanning more than a factor of three in price and
far more than that in speed — and OpenRouter picks one per call. That single fact sits
behind three separate problems: a review crawls or is killed by the 900-second timeout
because a slow endpoint took the call, spend drifts because an expensive one did, and
neither can be investigated afterwards because nothing downstream records which it was.

Both stages address this in two steps, using `scripts/pi/openrouter.py`.

**Before a pass runs**, the workflow asks OpenRouter which endpoints are currently
serving the model and builds a routing preference from that live field: fastest first,
under a price ceiling. The preference reaches OpenRouter as pi's own
`compat.openRouterRouting`, which pi sends as the request's `provider` object. It is
written into the copy of the config that pi reads, for one run and for the one model
that pass uses; `scripts/pi/models.json` is not edited.

*The ceiling is derived, not written down.* A ceiling pinned in this repository fails
silently in both directions: set above the field it excludes nothing, and set below it
`max_price` is a hard filter, so the review has nowhere to run at all. Instead the
ceiling is set at the cheapest point that still admits six endpoints. That is expressed
as room to reroute because room is what a ceiling trades away — roughly, it is as tight
as today's field allows while never leaving fallbacks stranded.

*Sorting on speed is only safe because of the ceiling.* An endpoint sets both its own
price and its own serving rate, so "fastest" is a position it can simply buy. The two
settings are sound together and neither is sound alone.

*Fallbacks stay on.* A degrading endpoint is the common cause of a slow review, and
moving off it mid-run is the entire point of ranking endpoints in the first place.

*fp4 endpoints are never used.* Endpoints serving 4-bit floating-point weights are
left out of the field before the ceiling is set, and the preference carries a
`quantizations` allowlist without `fp4`, which OpenRouter enforces on fallbacks too.

*No provider may store or train on a request.* Every request carries private source, so every
OpenRouter call sends `data_collection: "deny"`, and OpenRouter routes only to providers that
neither store nor train on prompts. It is not a preference: pi's config adds it to every model
whether or not the rest of the routing could be built, and the gym's judge and
`structure_findings.py` send it on their own calls. It holds whatever the OpenRouter account's
own privacy setting is.

**After a pass exits**, the workflow reports which endpoints actually served it. pi
records `responseId` on every completed assistant turn, and on OpenRouter that is the
generation id, so the ids are already in `pi-output.jsonl` with no change to pi. Each
resolves through `GET /api/v1/generation` to the serving endpoint and its real latency,
generation time and billed cost. A record can lag the response that produced it, so a
missing one is retried, and the lookups run after the verdict is submitted so they never
hold it up. The review's Datadog span then carries:

- **`stage2_provider:<name>`** — the endpoint that served the most calls. Grouping span
  duration and status by this tag is what turns "this review was slow" into "this
  endpoint is slow", across runs. Spaces become underscores (`Together AI` →
  `Together_AI`) so a name stays one tag.
- **`stage2_endpoint:<name>`** — one per endpoint the run touched. A run spanning
  several is itself the signal that one degraded partway through.
- **`openrouter.latency_ms_max` / `openrouter.generation_ms_total`** — per-call timings
  from inside the pass, next to the span duration, which is wall clock for the whole of
  it.
- **`openrouter.billed_cost`** — what OpenRouter actually charged for the calls
  attributed.

Measuring this rather than asserting it up front is what lets routing keep its
fallbacks, and it is why the report survives the timeout: every turn that finished wrote
its id before the kill, and those are the turns that describe the stall. Only ids and
per-call statistics are read, never prompt or completion text.

Like cost tracking, both halves are best-effort and never fail a review. If the endpoint
catalog cannot be reached the pass runs on OpenRouter's default routing, exactly as it
did before this existed; if the lookups do not resolve, the span is tagged
`stage2_provider:unattributed` — a findable state rather than missing data.

#### 4. Set workflow permissions

With the move off `claude-code-action`, the review no longer needs OIDC (`id-token`),
so the default **"Read repository contents"** setting is fine — repos that previously
had to loosen their workflow permissions for the review can leave them restrictive.
The reusable workflow's jobs declare `contents: read` and `pull-requests: read` only;
the review itself is submitted with the `BIGGIEPOCKETS_PAT` secret, not the repo's
`GITHUB_TOKEN`. Callers that already declare `id-token: write` in their caller file can
remove it, but leaving it is harmless.

#### 5. Give BiggiePockets access

The **BiggiePockets** service account must have access to the repo so it can be requested
as a reviewer and post the review. Add it as a collaborator (or via a team) with at least
write access.

### Using it

Once installed, trigger a review either way:

- **Request a review** — add **BiggiePockets** as a reviewer on the PR. The workflow fires
  on `review_requested` and only runs when BiggiePockets specifically is the requested
  reviewer.
- **On demand** — run the `BiggiePockets Code Review` workflow via **Actions →
  workflow_dispatch** and pass the PR number. (Available once the caller file is on the
  repo's default branch.)

### Weekly model freshness check

`.github/workflows/model-freshness-check.yml` runs every Monday and checks the models
pinned in `scripts/pi/models.json` against OpenRouter's live catalog and prices. It does two
things.

It opens (or comments on) an issue when something is worth a look:

- a pinned model has dropped out of the catalog, or its uptime has slipped below 95%;
- a reasoning-capable model with comparable context and healthy uptime has shipped that is
  cheaper than the stage's default model **and** reviews no worse than it. The default is
  the review workflow's `first_pass_model` or `synthesis_model` input default.

It also opens (or refreshes) a pull request adding **newer releases of pinned models** to
`models.json`, such as `openai/gpt-6.1-sol` when `openai/gpt-5.6-sol` is pinned
(`scripts/pi/model_successors.py`). A newer release is a model in the same family with a
higher version; other tiers (`-pro`), dated snapshots, batch variants and `-latest` aliases
don't count. Listing a model changes no review, so that PR is safe to merge. Moving a stage
onto the new model is a judgment call on review quality that no API can make, and stays a
separate change.

**Each stage is checked separately** (`--stage=stage1|stage2`), because they pin different
models and run very different workloads, and each gets its own chart and its own issue
thread. The chart plots effective $/1M against the model's coding score from llm-stats.com's
leaderboard (`index_code`), so price is read against the capability that matters for a code
review rather than against raw context length.

The shortlist is ranked **strongest first, not cheapest first**. Every candidate has already
passed the "cheaper than the default" filter, so ranking on price again just re-answers
"what is cheapest" — which fills all five slots with the bottom of the catalog and buries the
model actually worth switching to. Two models are left off entirely: one that reviews worse
than the default model (a downgrade, not a candidate), and one the leaderboard doesn't
cover (no capability number to weigh its price against). A *pinned* model with no score is
still charted, in a separate "no score" column — what is already running has to be shown
either way. If the leaderboard is unreachable the check falls back to price ranking, since a
degraded shortlist beats an empty one.

Two things make those numbers mean what they say:

- **Effective $/1M, not the list input rate.** Review prompts are almost entirely re-sent
  context, so the prompt-cache discount dominates real cost. The effective rate blends each
  model's input/cacheRead/output rates by the stage's own token mix, measured from its spans
  in Datadog LLM Observability over a trailing 90 days. Reading that mix correctly depends on
  which harness recorded the span: pi reports fresh input and cache reads as **disjoint**
  counts that add, while Codex reports input as the **whole** figure with cache reads already
  inside it. Adding the two on a Codex span double-counts the cache and inflates the apparent
  fresh-input share by an order of magnitude, which makes cache-hostile models look cheap.
- **Working context, not billed input.** A model is flagged as having inadequate context
  against what the pass has to *hold*, which is not what it is billed for. Tokens are
  reported as a running session total, so a multi-turn pass counts its prefix once per turn.
  The turn-aware estimate uses the accumulated fresh input plus output for a multi-turn pass,
  and the whole input for a single-turn one (a cache read is a billing discount, not a
  smaller prompt). Gating on the cumulative figure instead would rule out every candidate,
  including the model currently running the stage. Spans with no `turn_count` are left out of
  the estimate rather than guessed at, so no model is flagged on context until enough spans
  carry one.

Without `DD_API_KEY`/`DD_APP_KEY` the check still runs; it falls back to the raw input rate
and draws no context threshold.

### Prompt registry and the prompt A/B test

The review-stage prompts are not inline in the workflow. They live in this repo under
`prompts/` and are resolved at runtime by `scripts/resolve-prompts.sh`:

```
prompts/
  registry.json                              # arms + control arm + split + first-pass prompt
  first-pass.md                              # Stage 1 prompt (template)
  first-pass-system.md                       # Stage 1 system prompt (not registry-versioned)
  claude-synthesize.md                       # Stage 2 control arm (template)
  claude-synthesize-thesis-first.md          # Stage 2 thesis-first arm (template)
  _shared/{completeness,privacy,migration-data,perf,parsing,navigation,rename-compatibility,route-reachability,route-helper-url,interface-contract,spec-value,env-var,analytics-tracking,nullability-boundary,backfill-side-effect,access-control,indexability,request-param,namespace-charter}-rules.md  # shared rule blocks
```

- **The Stage 1 system prompt.** `prompts/first-pass-system.md` replaces pi's stock system
  prompt for the first pass. pi's default casts the model as an editor that writes files and
  spends a long block on pi's own documentation — both wrong for a read-only review, and the
  latter is noise. Ours states how to operate: keep going rather than yield early, verify
  before claiming, report security findings rather than soften them, use git history to
  establish intent, cite real paths and line numbers, and treat the final message as the
  deliverable. *What* to review stays in `first-pass.md`. It sits outside the registry's
  arm/version machinery, so its SHA-256 prefix is tagged onto the span as
  `first_pass_system_version` — editing it changes review behavior as surely as a Roll does
  and has to be just as visible in Datadog.

  Its bar for what counts as a reportable finding — report what the author would fix if
  they knew, skip what rests on unstated assumptions or on speculation about code nobody
  looked at — is adapted from the review rubric in
  [`openai/codex`](https://github.com/openai/codex)
  (`codex-rs/prompts/templates/review/rubric.md`, Apache-2.0). The criteria are adapted;
  that rubric's output format is not, since Stage 1 owes Stage 2 a markdown report and
  leaves the verdict to it.
- **Stage 1's findings block.** The Stage 1 report ends with a fenced `findings` block of
  JSON listing each finding's severity, category and locations (file plus line range, every
  place the defect lives). Stage 2 reads the report as prose; the block is there so a
  finding can be compared by machine, which is how the gym matches findings by location.
  The categories are the review's own: one per rule the prompt enforces (`completeness`,
  `privacy`, `email`, `data`, `performance`, `parsing`, `navigation`, `compatibility`,
  `configuration`, `routing`, `interface`, `tests`, `analytics`), and `correctness`,
  `security`, `intent` and `maintainability` for everything else. `maintainability` also
  covers two rules of its own: comments a reader does not need, and code added to a
  namespace whose purpose it does not serve.
- **Namespace charters.** The `namespace-charter` rule compares code a pull request adds to
  a namespace with that namespace's charter: a file under `docs/charters/`, a `CHARTER.md`
  or `README.md` in one of its directories, or a section of the root `AGENTS.md`,
  `CLAUDE.md` or `README.md`. It reads the charter from the base branch, so a pull request
  cannot edit a charter to fit itself, and it reports any charter edit for a person to
  decide. Without a charter it judges from clear evidence in the namespace's own code, and
  reports nothing when that is not enough. Expect it to catch little without a charter: in
  local replays it flagged misplaced code only when one was on the base branch.
- **Templates + shared blocks.** Each prompt references the shared rule blocks via
  `{{@prompts/_shared/<name>.md}}`, so the Stage 1 and Stage-2 prompts can never drift out of
  sync. Prompts resolve `{{PR}}`, `{{PROMPT_NAME}}`, `{{PROMPT_VERSION}}` too.
- **Content-derived versions.** `prompt_version` is a content hash of the template plus the
  shared blocks it includes — it changes only when that prompt's text changes, not per PR
  or per arm, so Datadog LLM Obs can attribute quality to the exact prompt text that ran.
- **One arm per pull request.** Two Stage-2 prompts sit in the registry — `control` and
  `thesis-first` — and each review runs exactly one of them. `scripts/resolve-prompts.sh`
  hashes `<repo>:<pr>` into a bucket 0-99 and assigns the PR to the experiment arm when
  that bucket falls under `experiment_split_percent` (50 today), so the arms split traffic
  evenly and every review costs a single Stage-2 pass. Assignment is a pure function of
  repo and PR number: re-running a review reuses the same arm, and one PR never sees two
  review styles.
- **The assigned arm decides.** Whichever arm a PR draws writes the posted summary *and*
  the approve / request-changes verdict. No separate control gate holds the decision back,
  which is the tradeoff for one pass per review: an experiment prompt affects real review
  outcomes on its share of PRs. Set `experiment_split_percent` to `0` to route every
  review to `control_arm` without removing the arm. The arm is never named in the review
  comment — a reviewer who knows which prompt wrote a summary can't judge it blind.
- **Comparison is between PRs, not within one.** No PR is reviewed twice, so there is no
  paired A/B to diff on a single PR. Compare the arms by grouping Datadog on `arm` across
  many reviews — verdict rate, latency, tokens. That needs volume before it means
  anything; a gap in approve rate over a dozen PRs is noise.
- **Prompt Tracking.** Every LLM span carries the prompt that produced it under
  `meta.input.prompt` — the registry template with its `{{PR}}`-style placeholders intact,
  plus the values that filled them as `variables`, plus `id`/`name`/`version`. Keeping the
  placeholders is what makes each prompt one tracked prompt in Datadog rather than a new
  template per PR, so the [Prompts view](https://app.datadoghq.com/llm/traces) shows call
  volume, latency, tokens, and a version diff per prompt, and any span can be replayed in
  the Playground with its exact template and variables. A version starts when the prompt
  text changes (a Roll), since `version` is the same content hash reported as a tag.
- **Datadog.** Each review is one trace, tagged with the arm that ran it:

  ```
  biggiepockets.review → pi.first_pass, pi.synthesize
  ```

  A tag key resolves to one value per submitted payload, so an `arm` tag is only
  trustworthy while a payload carries a single arm — which it does by construction now
  that one arm runs per review. Tags include `arm`, `arm_role` (`control`/`experiment`),
  `prompt_name`, `prompt_version`, `verdict`, `assignment_bucket`, and
  `experiment_split_percent`. Recording the bucket and the split keeps an assignment
  auditable: changing the split later can't rewrite what an already-recorded review ran
  under. A stable `run_id` (`repo-pr-runid`) joins offline evals and panel ratings to the
  exact review.

  Spans carrying an `arm_agreement`, `experiment_verdict`, or `label_assignment` tag came
  from an earlier setup and are not comparable to these; exclude them when grouping by
  arm.

**Registry operations** (kept distinct so a formatting experiment can't silently change the
production prompt):

- **Roll** — edit a prompt or shared-rule file; its content-derived `prompt_version` bumps.
- **Apply** — point `control_arm` or an arm at a different stored prompt in
  `registry.json`, or change `experiment_split_percent` (no version change). Callers tracking `@main` pick the change up on their next run. A
  caller that pins `uses:` to a tag or SHA needs BOTH that `@ref` and its `registry_ref`
  input bumped in lockstep — Apply owns that ref-bump explicitly.
- **Split** — add a new arm entry in `registry.json` + its prompt file, and give it a
  share of traffic via `experiment_split_percent`.
- **Merge** — fold a variant's content into another prompt and remove the arm.

A `validate-prompts.yml` workflow guards the registry: it fails a PR if a template has
dangling includes, `registry.json` references a missing prompt, two arms point at the
same prompt, an arm's prompt fails to resolve, arm assignment isn't stable for a fixed PR,
the resolver isn't deterministic, or a shared-rule edit doesn't bump versions.

### Model gym: regression set for the first-pass model

Stage 1's model is set by the `first_pass_model` workflow input — `vars.FIRST_PASS_MODEL`,
falling back to `openai/gpt-5.6-luna` — so changing one organization variable changes what reaches a
human reviewer across every repo at once. Nothing in a review notices a model that quietly stops reporting a
class of defect: a finding that is never written leaves no trace, the run still passes, and
Stage 2 verifies only what it was handed. The findings a *previous* first-pass model wrote
are the only surviving record of what was catchable on those diffs, so they become the
regression set.

`sol-first-pass-findings.yaml` is that set for `openai/gpt-5.6-sol`: one record per pull
request, holding the PR to review, the findings Sol reported for it, and which of those
findings the author went on to fix.

A replay is scored against the fixed findings only. Sol's findings as a whole are one
model's view of the diff, shaped by its blind spots and by the prompt it ran under; the ones
the author fixed are defects that turned out to be real, and they stay real whichever
prompt or model is replayed. `scripts/gym/confirm_findings.py` marks them. For each finding
it compares the lines the finding cites at the reviewed commit with the same file at the
pull request's final head, and counts the finding as fixed when a later commit changed a
cited line (within three lines) before the pull request merged. The fixed findings go to
`expected_output.confirmed_findings`; each finding's status (`fixed`, `untouched`,
`unknown`) and the counts go to `metadata.confirmation`. A pull request that is still open,
or closed without merging, confirms nothing. A record with no confirmed finding is not
replayed.

The proxy errs in known directions. A cited line can change for an unrelated reason, which
confirms a finding that was not real. A fix made in a different file, or a real defect the
author chose not to fix, drops a real finding. The confirmed set is smaller than the truth,
and what is in it is mostly right.

**The dataset is not stored in this repository, and must not be.** This repository is
public. The findings quote private source: roughly 226 distinct `file:line` anchors across
`biggerpockets/biggerpockets`, `biggerpockets/pockets-app` and `biggerpockets/claude-skills`,
each paired with a description of a specific defect in that file. That is a map of private
code and its weak points. It lives instead in the private
[`BiggerPockets/pi-gym-data`](https://github.com/BiggerPockets/pi-gym-data) repo, which
`gym-experiment.yml` checks out at run time; `gym/` is also gitignored here so a local export
cannot be committed by accident before it's pushed there.

```
scripts/gym/export_sol_findings.py       # Datadog LLM Obs spans -> that YAML
scripts/gym/download_dataset_records.py  # Datadog LLM Obs dataset -> that YAML, once spans have expired
scripts/gym/confirm_findings.py          # marks the findings each PR's author went on to fix
scripts/gym/rescore_results.py           # re-scores saved gym results against those, without re-running
scripts/gym/finding_locations.py         # matches a replay's findings block to those by file and line
scripts/gym/structure_findings.py        # restates prose findings (dataset and saved reviews) as findings blocks
scripts/gym/location_agreement.py        # how far matching by location, and by category, agrees with the judge
scripts/gym/upload_gym_dataset.py        # that YAML -> a Datadog LLM Obs experiments dataset (for scoring)
```

Refreshing or widening the set is: export, label it with `confirm_findings.py` (it needs an
authenticated `gh` CLI that can read the reviewed repositories), then push the file to `pi-gym-data` (`git add`,
commit, push — it's an ordinary private git repo) so the workflow's checkout picks it up, and
separately upload it to Datadog so an experiment there stays in sync. The two destinations are
independent: `pi-gym-data` is what this workflow reads, the Datadog dataset is a scoring/analysis
mirror of the same file.

The same constraint applies to anything a run produces. A replay's review, the judge's
verdict and pi's error output all quote the private code under review, so a gym run sends
them to Datadog and keeps them out of this repository's job logs and artifacts, which are
world-readable.

**Every record is pinned to the commit that was reviewed**, and that is what makes the
file usable weeks later. A pull request is not a stable artifact: commits land on it after
a review, its base branch advances, and it eventually merges and closes — 95 of the 97
pull requests here are already closed. The findings cite exact `file:line` anchors, so
replaying "PR 31230" against whatever that PR looks like today would show a candidate
model different code from the one Sol read, and every drifted anchor would score as a
missed finding that was never there to miss. That failure is silent and it biases the
result toward false alarm, which is the worst way for a regression check to be wrong.

The span carries no SHA, but its `run_id` tag embeds the GitHub Actions run, and that run
records the `head_sha` it checked out. So each record carries `head_sha` (the exact
reviewed commit) plus the `base_ref`/`base_sha` it was diffed against, and a harness
reconstructs the review diff as:

```sh
git diff $(git merge-base <base_sha> <head_sha>) <head_sha>
```

Both anchors are needed: 15 of these 97 pull requests are stacked on another branch
rather than on `main`, so assuming `main` silently produces the wrong diff for them. Pinning the commit also restores the *whole tree*, not just the diff — Stage 1
explores the repo, so its findings routinely cite collaborating files the PR never
touched, and those only resolve at the reviewed commit.

Two things this cannot pin. A commit can become unreachable if its branch was deleted
after a force-push; `head_sha` is recorded either way, so a harness can detect and skip
such a row rather than review the wrong code. And the JIRA ticket a finding argues
against ("the ticket requires X") is live and may since have been edited — nothing in the
span or the run captures its state at review time, so a finding that turns on acceptance
criteria can go stale even with the diff pinned correctly. Treat a candidate's "miss" on
a ticket-intent finding as a prompt to check the ticket, not as an automatic regression.

**What's in it, and what isn't.** Records are drawn from the Stage 1 first-pass span —
`pi.first_pass`, or `codex.review` for the rows exported before that stage moved to pi —
which carries the first pass's findings text plus the repo, PR, model and Stage-2 verdict as
tags. Included are passes that finished (`@status:ok`), wrote findings
(`first_pass_findings_lines > 0`), and whose review Stage 2 verified into `request_changes` —
that verdict is the closest available ground truth short of re-adjudicating every finding by
hand, and it is the set whose loss would actually cost something. Passes Stage 2 approved are
excluded by default (`--verdict any` includes them), because an approval usually means Stage 2
judged those findings not worth blocking on. A pass whose text reports nothing actionable is
dropped: there is no finding in it for a candidate model to miss.

Each PR appears once. A PR is re-reviewed on every push and the span is reported once per
Stage-2 attempt, so the raw query returns the same review many times over; the most recent
qualifying pass wins.

**Retention bounds it.** LLM Obs holds spans for a limited window, so the file covers what was
still queryable when it was exported — not all history. Re-run the exporter periodically and
merge rather than expecting one run to be complete; `--since`/`--until` set the window.

**Running it.** The exporter refreshes or widens the set; the uploader pushes it into a
Datadog LLM Obs experiments project, creating the project and dataset when absent:

```sh
pip install -r scripts/gym/requirements.txt

# Needs an authenticated `gh` as well as the Datadog keys: the reviewed commit comes
# from the GitHub Actions run, not from the span.
DD_API_KEY=... DD_APP_KEY=... python3 scripts/gym/export_sol_findings.py \
    --model openai/gpt-5.6-sol --since now-30d --out ../private-gym/sol-first-pass-findings.yaml

python3 scripts/gym/upload_gym_dataset.py --project 'biggiepockets-review-gym' --dry-run
DD_API_KEY=... DD_APP_KEY=... python3 scripts/gym/upload_gym_dataset.py \
    --project 'biggiepockets-review-gym'
```

`DD_SITE` selects the Datadog site, as elsewhere in this repo. Uploading is additive and never
deletes rows, so re-uploading the same file appends duplicates — refresh into a new
`--dataset` name unless you mean to extend an existing one. `--dry-run` needs no credentials
and prints the first record exactly as it would be sent.

Both keys are required, and the application key is the one usually missing: sending spans (what
the review workflow does) needs only an API key, while reading spans and writing datasets need
an application key too.

The datasets API stores `input`, `expected_output` and `metadata`. It has no per-record tags
field in this version — it accepts one and drops it, and a read-back shows `tags: []` — so the
uploader folds the YAML's tag dimensions into `metadata` instead. `repo`, `pr` and `severity`
are skipped there because they are already structured fields; `source_model` is the one that
earns a per-record slot, since it is what tells rows apart the moment a second model's findings
are appended to the same dataset.

**Scoring a candidate.** An experiment reads `input`, checks out `head_sha`, runs the
candidate first-pass model over the diff reconstructed above, and compares its output to
`expected_output.findings`. The
question is *did it report this defect*, not *did it phrase it the same way*, so the evaluator
wants an LLM judge rather than string equality. `metadata.severity` (`blocker`, `blocking`,
`non-blocking`) lets a judge weight a missed blocking finding above a missed nitpick, and
`metadata.trace_id`/`span_id` link every row back to the review it came from.

Every record has the same shape, deliberately — an experiment iterates all of them through one
evaluator, and a single row with a different shape breaks the run or, worse, silently scores
wrong. Keep new records structurally identical to their neighbours.

#### Running a gym experiment

`.github/workflows/gym-experiment.yml` (Actions → **Gym experiment** → Run workflow) replays
the recorded reviews against **one** model and reports how many of the confirmed findings
that model also finds.

**It needs its own secrets.** `biggiepockets-review.yml` is a `workflow_call` workflow, so the
credentials it names resolve from the *calling* repo through `secrets: inherit` — they are not
secrets of this repo, and a review has never actually run here. Organization secrets do not
reach here either: this repository is public so that other apps can call the review workflow,
and the organization's secrets are scoped to private repositories. That is the same reason
`model-freshness-check.yml` carries its own `DD_API_KEY`/`DD_APP_KEY` rather than inheriting
them. The gym needs its own copies:

```sh
gh secret set OPENROUTER_API_KEY --repo BiggerPockets/.github   # runs the replays
gh secret set GYM_REPO_TOKEN     --repo BiggerPockets/.github   # reads the target repos + the dataset repo
gh secret set GYM_RESULTS_TOKEN  --repo BiggerPockets/.github   # saves each replay's result to the dataset repo
gh secret set JIRA_EMAIL         --repo BiggerPockets/.github   # ticket context
gh secret set JIRA_API_TOKEN     --repo BiggerPockets/.github
```

`GYM_REPO_TOKEN` is deliberately not the review service account's `BIGGIEPOCKETS_PAT`. These
secrets live in a **public** repository, and that PAT can write — it exists to submit reviews.
The gym only reads the target repos, so a fine-grained PAT with read-only **Contents** and **Pull requests**
on the repositories in the dataset is sufficient, and a leak of it cannot change anything.
`GYM_RESULTS_TOKEN` is the one token that writes: a fine-grained PAT with read-write
**Contents** on `BiggerPockets/pi-gym-data` and no other repository, so a leak of it can
touch only the gym's own data. The JIRA token cannot be narrowed the same way; if that matters, run the gym from a private caller
instead (this workflow can be converted to `workflow_call` without making this repo private —
only a thin caller file moves).

**The dataset itself lives in [`BiggerPockets/pi-gym-data`](https://github.com/BiggerPockets/pi-gym-data),**
a private repo the workflow checks out (path `gym-data/`) with `GYM_REPO_TOKEN` before planning
or replaying anything — the same token used to read the PR repos the dataset points at, so its
fine-grained PAT needs `pi-gym-data` added to its repository access list alongside them. The
`dataset` workflow input is a path *within* that repo (default `gym/sol-first-pass-findings.yaml`);
add a new dataset there without editing this repo at all.

The JIRA pair is not optional in practice. Without it every replay degrades to a diff-only
review, while the recorded findings were written with the ticket in hand — many of them turn on
ticket intent, so the candidate would be marked down for missing findings it was never given
the information to make. The workflow checks every secret up front and stops rather than producing
a number that looks like a regression.

**One model per run.** The `model` input is a single OpenRouter slug, and the plan job
rejects a comma-separated list. To evaluate a different model, dispatch the workflow again
with that model. The summarizer likewise reports on exactly one model and fails if handed
verdicts from more than one. `judge_model` must differ from `model`.

```sh
gh workflow run gym-experiment.yml -f model=openai/gpt-5.6-luna -f limit=3
```

Each record becomes one matrix job, so a replay invokes `pi` exactly the way the
production first pass does — same system prompt, same tool allowlist, same OpenRouter routing —
differing only in checking out the recorded commit. Start with `limit: 3`, read the findings
yourself to confirm the judge is calling matches sensibly, then spend the full run.

Three things the harness controls for, each of which would otherwise quietly bias the result:

- **The commit**, as described above.
- **The conversation.** BiggiePockets posts its review back onto the pull request, so today's
  discussion usually contains the findings being tested for. Every comment is filtered to
  `created_at < reviewed_at`, so a candidate cannot read the answer off the page.
- **What counts as a miss.** A replay is scored only against the findings the author fixed,
  so a finding Sol made that was never acted on cannot count against the candidate. Because
  those defects do not depend on the prompt that found them, every labeled record is replayed
  under the gym's one first-pass prompt, whichever version recorded it.
- **The prompt.** Every run replays the same first-pass prompt: `prompts/` as of the commit in
  `GYM_PROMPT_SHA` in `gym-experiment.yml`, which resolves to version `GYM_PROMPT_VERSION`
  (`a0b44117a10c`). It does not follow `main` or the branch the workflow is dispatched from, so
  two runs always differ only in the model. Each job fails unless the prompt it resolved is that
  version, and `tests/test_gym_prompt_pin.py` fails if any job reads prompts from anywhere else.

Scoring is per-finding recall judged by a third model — the question is *did it report this
defect*, not *did it phrase it the same way*, so string comparison is the wrong instrument.
Severity weighting comes from the dataset, not the judge, so it cannot drift between runs.
Findings the evaluated model reports beyond the confirmed ones are counted as `extra` and
never penalised: the confirmed set holds only the defects Sol found, not every defect in the
diff. Review output is also non-deterministic, so no model would recover every confirmed
finding on every run — read the recall as "how many of the defects the authors fixed this
model reports", not as a score out of a perfect 100.

**Each replay is also matched by location.** The first-pass prompt ends every report with a
fenced `findings` block of JSON: each finding's severity, category and every file and line range
it lives at. `scripts/gym/finding_locations.py` counts a confirmed finding as found when a
candidate finding names the same file at an overlapping line range (within 3 lines), and the
result carries this as `location_score` beside the judge's `score`, with the number of findings
on which the two agree. The run summary reports both. Location is weaker evidence than the
judge's reading: two defects can share a line, and one review can cite a defect at its caller
while another cites its definition. The confirmed findings are prose, so their locations come
from their `path:line` citations. `structure_findings.py` restates prose findings in the block's
form once, with a model told to take locations only from each finding's own text, and writes
them to the dataset as `expected_output.structured_findings` and to saved results as
`structured_findings`. `location_agreement.py` then reports, over every saved result, how often
a match by location, and by location and category, gives the judge's verdict.

**Concurrency is bounded by credit, not throughput.** OpenRouter reserves credit against every
in-flight request rather than charging only what a request finally costs, so running many
large-context replays at once returns `402 Payment Required: This request would exceed your
available credits given your current in-flight requests`. A full run at 8-way parallelism once
failed this way on well over half its jobs while a 3-record run at the same setting passed
cleanly, so the symptom only appears at scale. The replay step retries a pass that ends on a 402
without findings, up to three passes in all with a growing pause between them, so a brief
over-commit costs time rather than the replay. A replay that is still refused after that is
recorded as failed. Tune `max_parallel` (default 3) and top up the balance before a wide run.

That key is shared organization-wide, so this ceiling is shared with real reviews happening at
the same time — a wide gym run can starve production PR reviews of credit, not just itself.

**Each replay's result is saved to `pi-gym-data`.** Every replay job, whether it succeeded or
not, writes one JSON file to `results/<dataset name>/<run id>-<attempt>-<model label>/<record id>.json`
in the private dataset repo (`scripts/gym/gym_results.py`). The file holds the record's
repository, pull request and commits; the size of the reviewed diff (files, added and deleted
lines, counted from the `pr.diff` the model reviewed); the model and judge; the prompt
(`replay_prompt_version`, always the gym's pinned version, and `registry_sha`, the commit of
this repo the replay's scripts ran from, plus `recorded_prompt_version`, the version that
produced the recorded findings); the judge's scores
and per-finding verdict; the model's review; the recorded findings; the OpenRouter attribution;
and, for a failed replay, why it failed. This is the durable per-record copy of every run, so a
run can be analysed at any time, for example recall by diff size, without depending on how long
any other system keeps it. A re-run of the workflow gets a new attempt number, so its files sit
beside the first attempt's.

**Results also go to Datadog, when it is reachable.** `pi-gym-data` is the primary copy, so
Datadog is not required: if the keys are missing or rejected, or the experiment cannot be
created, the Datadog steps log a warning and the run carries on without it. Each run is one
LLM Observability experiment, named
`first-pass-recall`, in the `biggiepockets-review-gym` project (the `datadog_project`
input), against the dataset the dataset file names in its `dataset.name`. Each replayed
record is one span in it: the model's review as output, the recorded findings as
expected output, the judge's per-finding verdict and the OpenRouter attribution as metadata,
and `recall`, `weighted_recall`, `matched_count`, `missed_count`, `baseline_count`,
`extra_count`, `empty_output` and, when pi's exit status was recorded, `timed_out` as
evaluation metrics. A replay that failed is
posted as an errored span with no recall metrics. The experiment is tagged with the model,
the judge and the prompt version, and every run of the pipeline shares the experiment name,
so runs can be listed together over time.

The replays read the dataset from `pi-gym-data`; the experiment points at the Datadog copy.
Before any replay, the plan job checks that every planned record exists in the Datadog
dataset, and records the run without Datadog if one does not — re-upload with
`upload_gym_dataset.py` after changing the file. The Datadog writes use this repository's `DD_API_KEY`/`DD_APP_KEY`.

GitHub keeps only counts: the run summary, the `gym-summary` artifact, and a per-replay
artifact holding `score.json` (the judge's counts), `attribution.json` (the OpenRouter
endpoints that served the replay) and, for a replay that failed, a `FAILED` marker.

Each workflow step is one call to a script in `scripts/gym/steps/`, which takes its inputs
from the step's `env:`. The Python they call is in `scripts/gym/`; the Datadog client the
gym scripts share is `scripts/gym/datadog_api.py`.

**Member data.** The findings are model-written prose about source code, not member records.
Datadog's sensitive data scanner masks matches in the stored span before this ever reads them,
and the exporter scrubs email addresses again so the committed file doesn't depend on that
scanner's configuration.
