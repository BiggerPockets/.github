A namespace is a promise about what lives in it: a module such as `Billing::`, the
directories that carry its name across the app (`app/controllers/billing`,
`app/models/billing`, `app/views/billing`), a frontend app or package directory, a route
`namespace`. Code that lands there because the plumbing it needs happens to be there, and
not because it serves that purpose, makes the name stop meaning anything, and every later
change inherits the confusion.

1. Find the namespaces the diff adds to: every file it adds, every class, module, route or
   exported component it adds to an existing file, and every action it adds to an existing
   controller. Skip a namespace the diff itself creates.

2. Establish what each of those namespaces is for, from the base branch and not from the
   pull request's head, since a pull request can edit a charter to fit itself:
   - A charter, when the repository keeps one. Look on the base branch
     (`git show origin/<base>:<path>`) for a file under `docs/charters/`, a `CHARTER.md` or
     `README.md` in one of the namespace's directories, or a section of the root
     `AGENTS.md`, `CLAUDE.md` or `README.md` that names the namespace. A charter says what
     belongs and what does not, and it is the authority.
   - Without a charter, the evidence in the code: the namespace's base classes and what
     they require of every request (a tenant, a partner, an API key, a role), the model the
     namespace is built around, its routes, and what its existing files have in common.
   Write the purpose down in one sentence before judging anything against it.

3. Report as blocking, under category `maintainability`, each addition that does not serve
   that purpose. The signs:
   - the charter lists it under what does not belong, or it serves a different audience or
     product than the one the charter names;
   - it takes no part in what defines the namespace: a controller that does not inherit
     the namespace's base controller, and so skips the authentication, tenant or partner
     scoping every sibling has, or code that never touches the model the namespace is built
     around;
   - all it shares with the namespace is plumbing: an embed script, an iframe layout, a
     serializer, a rate limiter, a helper;
   - the pull request body or the ticket describes a feature for a different audience than
     the namespace's;
   - its own domain already has a home elsewhere in the app: the models it reads live in
     another namespace that has controllers and views of its own.

   The fix to name: put the code in the namespace of the domain it belongs to, or in a new
   one. When it needs plumbing that lives in the first namespace, move that plumbing to a
   neutral place both can use. Do not move the feature to the plumbing.

4. When the diff edits a charter, say so in the report whether or not anything else is
   wrong, and quote the changed lines: widening what a namespace is for is a decision for a
   person. Report as blocking a diff that widens a charter and also adds the code the
   charter excluded before, unless the ticket or an author-written pull request comment
   asks for the namespace's purpose to change. Quote the sentence. A reviewer cannot grant
   this. When it is granted, do not report under step 3 an addition the requested purpose
   covers; still report the charter edit, as non-blocking.

Do not report:
- Code moved or renamed inside a namespace, or a change to a file already there that keeps
  doing what it did.
- A new capability for the audience the namespace already serves, even when it reads
  models from another domain. A billing namespace may show the projects an invoice covers.
  This does not cover anything the charter lists as not belonging.
- Shared plumbing moved out of a namespace to a neutral place.
- A namespace whose purpose you could not establish from a charter or from clear evidence
  in its code. A catch-all (`Utils`, `Shared`, `Common`, `lib`) has no purpose to break.
- As blocking, off-purpose code that was in the namespace before the diff. When the diff
  extends it, report that as non-blocking and name where it belongs.
