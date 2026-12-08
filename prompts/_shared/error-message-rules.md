The frontend owns what a member reads when something fails. An API error carries a
machine-readable code and the field it concerns (JSON:API `code` and `source.pointer`); the
frontend maps those to its own copy. Report as blocking, under category `error-copy`, when
the diff:
- (a) turns a field key into words ad hoc in frontend code, such as
  `field.replace(/_/g, ' ')` plus capitalising the first letter, or a one-off
  `humanize`/`titleize` of a `source.pointer` segment, instead of using the one shared
  field-naming helper;
- (b) shows server `detail`, `title` or `full_messages` text to members in frontend code,
  where a code-to-copy mapping on the frontend should own the wording. A generic frontend
  fallback such as "Something went wrong" is the preferred pattern, not a violation;
- (c) adds server code that writes a member-facing sentence meant for the frontend to show
  (an error `detail` or `title` composed for display, a hand-built `full_messages` string),
  when a `code` plus `source.pointer` would do.

Good: `{ code: 'taken', source: { pointer: '/data/attributes/email' } }` on the server, and
the frontend renders `${fieldName('email')} ${copyFor('taken')}`.
Bad: the server returns `detail: 'Email has already been taken'` and the frontend prints it,
or the frontend builds "Email" from `'email'` with its own `replace` and `toUpperCase`.

Do not report server text that is not shown to members, such as logs, internal or admin
tools, or API responses read only by other services. Confirm the text reaches a member
before reporting; a string that merely contains the word "error" is not evidence.
