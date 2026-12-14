Decide who may do something with the access-control system the app already has. In a Rails
app that is its role system, usually rolify (`has_role?`, `add_role`, `remove_role`, a
`Role` model, roles scoped to a resource class or record), checked in Pundit policies under
`app/policies`, with roles granted and removed where staff manage roles today. Grep for
`has_role?` and `add_role` before deciding the app has none.

Report as blocking, under category `security`, when the diff adds a second way to record
that a member is allowed something, beside the role system:
- a table or model whose rows say a member holds a status or capability: a grant with
  `granted`/`revoked` states, `granted_by`/`revoked_by` or `granted_at` columns, or one row
  per member (a unique index on the user column) that policies or controllers check to
  allow or refuse;
- a boolean or enum column on the user record (`is_creator`, `staff_level`) used the same
  way;
- a list of user ids or emails in a constant, setting or environment variable that gates
  access;
- a new admin screen or console task to grant or revoke that status, outside the one that
  manages roles;
- a policy or `before_action` that reads any of the above where it would otherwise call
  `has_role?`.

Why this blocks: staff then have two places to look to answer "what can this member do?",
two screens to grant and revoke access, and two sets of checks to audit. Code that asks the
role system (an admin's view of a member's roles, impersonation rules, a role audit, a
member's deletion) misses the new status, and the two drift apart.

The fix to name: make it a role. Grant it with `add_role` (scoped to a resource if it
applies to one), check it with `has_role?` in the Pundit policy, and let staff grant and
remove it where they manage roles today. Data that belongs to the status but is not access
itself, such as a limit or a profile, can live on its own record keyed to the member, with
the role deciding access. If the role system lacks something the change needs, such as a
record of who granted a role, extend it for every role rather than building a second system
beside it.

Do not report:
- Ownership or membership of a specific record that is part of the domain: an `owner_id`,
  a membership row in a group or community with its own join date, settings and per-group
  role.
- A purchase, subscription or entitlement a member bought or was given, such as access to a
  paid product, checked by its own record.
- A feature flag that rolls a feature out, rather than deciding which members may use it.
- A new role name added to the existing role system, or a new policy that checks existing
  roles.
- As blocking, a new check on a separate grant that existed before the diff. Report it as
  non-blocking instead, naming the role it should become.
