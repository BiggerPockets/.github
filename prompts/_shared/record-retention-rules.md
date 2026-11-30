Request changes when the diff stores something a person asks the app to do, and a person
can ask for it more than once, without keeping a record of each request. An export, a
report, an import, a data or deletion request, a verification, a payout, a resend: each
time it is asked for, the diff must create a new row, and that row must stay.

Report as blocking, under category `data`, when the diff:
- starts a new request by deleting or destroying the earlier ones (`destroy_all`,
  `delete_all`, `destroy!` followed by `create!`), so only the latest request is ever on
  record;
- reuses one row per member or per subject for every request (`find_or_create_by`,
  `first_or_create`, `create_or_find_by`, an `upsert`, or an `update!` that resets the
  row's status or timestamps for the new request), or enforces it with a `has_one`
  association or a unique index on the owner column of a table that holds requests;
- expires, cleans up, or retries a request by destroying its row, when what has to go is
  only its payload: the attached file, the generated content, or the personal data in it.

Why this blocks: the row is the record that the request happened: who asked, when,
whether it finished, and what it produced. Support needs it to answer "I asked for my data
last week", privacy obligations need it to show a data request was fulfilled, and a limit
such as "two exports a year" cannot be counted once earlier rows are gone. When the next
request erases the last one, a failed request leaves no trace to debug.

The fix to name: create a new row for every request. Find the current one by querying for
the latest, not by keeping only one. To expire or replace a request, purge its payload (for
example `file.purge`) and mark the row expired, but keep the row. To stop duplicate
requests, return the request still in progress instead of starting another; never delete
one to make room for the next.

Do not report:
- Purging a request's file, attachment, or generated content while its row stays.
- Rows deleted because the member's account is deleted, or by a retention policy the
  ticket or the PR names that removes requests after a stated age.
- State where only the current value matters and nobody asked for anything: a setting, a
  preference, a cache, a draft, or a progress counter on a request row.
- A request row that existed before the diff, unless the diff adds the deletion or the
  reuse.
