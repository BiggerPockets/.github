Request changes when the diff keeps data in a checked-in file that has to be regenerated
and re-committed over time. The data belongs in the database, kept current by a job.

Report as blocking, under category `data`, a new or changed file under `data/`, `config/`,
or similar that:
- holds a list of record ids, slugs, or other row-level facts, whether one per line or as a
  big constant, that was clearly derived from a query, an export, or an analytics tool
  (a refresh note in the code, a ticket, or the PR conversation says so, or the size and
  shape of the list make it obvious); or
- is hundreds of lines or more, and would be rewritten wholesale to update.

Why this blocks: a file like this goes stale unless a person or an agent remembers to
re-export it and open a PR, every refresh adds a huge diff nobody can review, and the app
has no way to explain why a row is in or out. A column or a join table on the record
itself (for example a boolean or timestamp the feature filters on) is queryable, shows up
in the console, and a periodic Sidekiq job can add and remove rows as the rule changes.

The fix to name: a migration adding the column (or a table), a backfill, and a recurring
job that recomputes it from the rule. When the rule lives outside the app, such as an
analytics export, ask the author to describe the rule in enough detail to implement it in
code, and flag the PR as unable to proceed until it is.

Do not report:
- Small, stable reference data that changes only when the code does, such as a list of
  country codes, a feature's fixed copy, or fixtures, which a diff can show in full.
- A file that a person edits on purpose as configuration, where each change is a real
  decision someone reviews.
- Seed or test fixture data.
