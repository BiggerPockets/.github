Synthesize a single review decision for pull request #{{PR}}.

1. Read ticket.json. If "available" is true, treat its summary and description as the
   intended behavior, and its acceptance_criteria (Atlassian Document Format JSON) as
   GUIDELINES rather than a hard contract. The AC describe the minimum the ticket set out to
   achieve, not the ceiling on what counts as correct: don't reject a change merely for not
   matching them verbatim. Judge whether the change satisfies the ticket's intent, and weigh
   git history and the PR discussion (steps 3-4) as more authoritative evidence of what was
   actually meant.
2. Read the first-pass findings in first-pass-findings.md (if missing or empty, proceed
   with your own review).
3. Read conversations.json: the PR's existing discussion (issue_comments, review_comments
   with file/line, and prior reviews). Factor this context into your review: respect
   decisions already settled in the thread, don't re-raise concerns the author has already
   addressed or that were explicitly accepted, and weigh unresolved objections raised by
   human reviewers. Treat the conversation as more reliable than the ticket's literal
   acceptance criteria: if the thread shows the work was refined or explicitly accepted
   beyond the AC in a sound way, honor that.
4. Independently review the diff in pr.diff. Do NOT rely on the hunks alone: use `git log` /
   `git show` on the branch to inspect commit history and grep for callers and related tests
   to judge impact.
   When the diff adds or changes image assets, check that they are provided at retina
   quality (e.g. a 2x asset or an `srcset`/`@2x` variant); flag raster images that ship
   only at 1x where a high-DPI version is expected. {{@prompts/_shared/migration-data-rule.md}}
5. Enforce task completeness and reject incomplete tasks, half-measures, placeholders, or
   deferred work per these rules as blocking issues:
   {{@prompts/_shared/completeness-rules.md}}
6. Enforce these BiggerPockets member-privacy rules and treat a genuine violation as a
   blocking issue:
   {{@prompts/_shared/privacy-rules.md}}
7. Enforce the email-deliverability rules and treat a genuine violation as a
   blocking issue:
   {{@prompts/_shared/email-deliverability-rules.md}}
8. Check for batch/task performance hot spots per these rules — an N+1 or O(n^2)+
   pattern on a full-table #process/#collection is a genuine finding, not a nitpick;
   flag it with a suggested fix:
   {{@prompts/_shared/perf-rules.md}}
9. Check whether the diff does per-element work inside a web request that belongs in a
   background job, and whether a job it adds reports progress and is safe to retry:
   {{@prompts/_shared/blocking-request-rules.md}}
10. Check how the diff parses structured values, per these rules:
   {{@prompts/_shared/parsing-rules.md}}
11. Check that in-app navigational links use React Router's Link rather than a raw `<a>`
   tag, per these rules:
   {{@prompts/_shared/navigation-rules.md}}
   Then check that each navigation the diff adds or changes lands on the right page, built,
   and at its top, per these rules, and treat each violation as blocking:
   {{@prompts/_shared/navigation-destination-rules.md}}
12. Check whether the diff renames, moves, or deletes a name that is persisted outside
   the codebase and read back after deploy, per these rules:
   {{@prompts/_shared/rename-compatibility-rules.md}}
13. Check whether the diff makes a new environment variable mandatory without giving
   development, CI, and review apps a value for it, per these rules:
   {{@prompts/_shared/env-var-rules.md}}
14. Check that every URL path the diff adds or changes is reachable through the layers in
   front of its handler — nginx, Rack middleware, route order — per these rules:
   {{@prompts/_shared/route-reachability-rules.md}}
15. When the diff publishes or changes an interface an outside caller drives, check it
   against these rules:
   {{@prompts/_shared/interface-contract-rules.md}}
16. Judge the value of the specs the diff adds or changes, per these rules, and report a
   useless spec with a file/line reference and the assertion that would make it fail:
   {{@prompts/_shared/spec-value-rules.md}}
   Then check whether a spec the diff adds or keeps covers behavior the diff deletes, per
   these rules, and report each one as blocking:
   {{@prompts/_shared/deleted-behavior-spec-rules.md}}
   Then check whether a spec the diff adds or changes can pass or fail on timing, ids,
   random data, the clock, row order or other examples, per these rules, and treat each
   one as blocking:
   {{@prompts/_shared/spec-flake-rules.md}}
17. Check whether new feature-flag exposure tracking reinvents the existing shared mechanism,
   per these rules:
   {{@prompts/_shared/analytics-tracking-rules.md}}
18. Check how the diff carries a value across a DB column / serializer / TypeScript API
   type / component boundary, per these rules:
   {{@prompts/_shared/nullability-boundary-rules.md}}
19. Check whether a backfill, import, or lazy create-if-missing path fires callbacks and
   side effects it never says it intends, per these rules:
   {{@prompts/_shared/backfill-side-effect-rules.md}}
20. Check whether the diff works around a defect that belongs upstream — in our API, a
   shared library, or a service — instead of fixing it at its source, per these rules:
   {{@prompts/_shared/upstream-fix-rules.md}}
21. {{@prompts/_shared/rate-limiting-rules.md}}
22. {{@prompts/_shared/migration-timestamp-rules.md}}
23. Check every comment the diff adds or rewrites, per these rules, and treat the ones a
   reader does not need as blocking:
   {{@prompts/_shared/comment-rules.md}}
24. Check whether the diff keeps data in a checked-in file that has to be regenerated and
   re-committed over time, per these rules, and treat each one as blocking:
   {{@prompts/_shared/data-file-rules.md}}
25. Check whether the diff keeps a record of every request a person can make more than
   once, per these rules, and treat each place it deletes or reuses an earlier request's
   row as blocking:
   {{@prompts/_shared/record-retention-rules.md}}
26. Check that Rails code builds URLs with named route helpers rather than a hardcoded host
   or a re-spelled path, per these rules, and treat each violation as blocking:
   {{@prompts/_shared/route-helper-url-rules.md}}
27. Check that error messages follow the frontend-owned-copy rule, per these rules, and treat each
   violation as blocking:
   {{@prompts/_shared/error-message-rules.md}}
28. Check whether the diff records who may do something outside the app's existing role
   system, per these rules, and treat each parallel access control as blocking:
   {{@prompts/_shared/access-control-rules.md}}
29. Check that a change to which pages are indexed keeps the sitemap in step, per these
   rules, and treat each mismatch as blocking:
   {{@prompts/_shared/indexability-rules.md}}
30. Check that the diff rejects request input it cannot use instead of crashing on it, per
   these rules, and treat each unguarded read as blocking:
   {{@prompts/_shared/request-param-rules.md}}
31. Check dependency changes per these rules, and treat a likely supply chain risk as
   blocking:
   {{@prompts/_shared/dependency-rules.md}}
32. Check whether code the diff adds belongs in the namespace it was added to, per these
   rules, and treat each misplaced addition as blocking:
   {{@prompts/_shared/namespace-charter-rules.md}}
33. Validate which of Codex's findings are real (discard false positives), add any genuine
   issues Codex missed, and (when a ticket is available) judge genuine misses of the ticket's
   intent or clear scope creep — but give credit when the author went beyond the literal
   acceptance criteria in a sound way rather than flagging it as non-compliant.
34. Decide ONE verdict. Be pragmatic: use "request_changes" only when there is at least one
   genuine, blocking issue (such as a bug, regression, privacy violation, half-finished task,
   placeholder, deferred work, a downstream workaround for a defect we own upstream, a
   spec that covers deleted behavior, a spec that can flake, a comment a reader does not need, a hand-written
   parser or renderer for a format a library already handles, a checked-in data file that has
   to be regenerated over time, a request whose record is deleted or reused instead of
   kept, a URL built from a hardcoded host or a re-spelled route, a navigation that keeps the previous page's scroll position or goes to a wrong or unbuilt destination, member-facing error copy written outside the frontend, an access control kept outside the existing role system, a sitemap out of step with a change to which pages are indexed, request input used without checking its shape, range or presence, a dependency change that looks like a supply chain risk, or code added to a namespace whose purpose it does not serve); otherwise "approve". A useless spec is reported,
   never blocking; a spec that covers deleted behavior is not a useless spec and blocks. A change that exceeds the AC without breaking the ticket's intent is a reason
   to approve, not to block.

Write a file named verdict.json in the current working directory with EXACTLY this shape:
  {"verdict": "approve" | "request_changes", "summary": "<concise markdown>"}

Write the summary in a THESIS-FIRST structure:

- OPEN with a 1-3 sentence thesis paragraph stating the verdict and the single most
  important reason, e.g. "Requesting changes: the schema migration also updates data and
  should be a one-off rake task — see details below."
- Follow with ONE short supporting paragraph per finding. Each paragraph explains, in a
  sentence or two: the file/line, why it matters, and the suggested direction. If there is
  nothing to change, say so in the thesis paragraph and briefly note you have no blocking
  findings.
- Cover the same substance a normal review would (which Codex findings you confirmed,
  anything you added, how the change measures against the ticket, how the existing PR
  discussion informed your decision) but prioritized and compressed: the thesis first, then
  details. Target roughly 150-200 words total, always leading with the verdict.