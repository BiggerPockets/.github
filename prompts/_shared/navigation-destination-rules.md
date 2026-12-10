Check where each navigation the diff adds or changes takes a person, and where on that page
they land. Report each of these as blocking, under category `navigation`:

- **Scroll position carried onto a new page.** React Router does not reset scroll on a
  client-side navigation, so a forward navigation to a different page keeps the old page's
  scroll offset and drops the person part-way down the new one. Flag a new route, `Link`,
  `NavLink` or `navigate()` call that moves forward to a different page when nothing in the
  app resets scroll for it: no `<ScrollRestoration />` under a data router, no
  scroll-to-top effect keyed on the location's pathname in the layout or route component,
  and no `window.scrollTo(0, 0)` on mount. Grep the router setup and layouts before
  reporting; a reset that already covers the new route means there is nothing to flag.
  Back/forward navigation that restores the earlier offset, a hash link to an anchor, and a
  change that only updates query params or a tab on the same page should keep the scroll,
  so do not flag them.
- **A link to the wrong or an unbuilt destination.** Flag a link, button, redirect or
  `navigate()` target whose destination does not match what the control says or what the
  ticket asks for (a "View profile" link that opens settings, a stale or misspelled path, a
  route param from the wrong record), and one whose destination does not exist yet: no
  route matches the path in `config/routes.rb` or the frontend router, the route renders a
  placeholder, or the link is `#`/`href=""`/a TODO. Confirm the route exists or is missing
  by grepping the routes and router, not from the path's name.

An unbuilt destination is not a finding when the work is already accounted for: read
ticket.json, conversations.json and stack.json (the PR's description, and the title and
description of each open PR stacked below and above it). If the ticket, the PR description,
the discussion or another PR in the stack says the destination is built separately or is
intentionally left for later, do not report it. If stack.json is absent or its `available`
is false, the PR description and stack could not be read: judge from the ticket and
discussion alone, and do not treat the missing stack as evidence that nothing mentions it. Give every finding the file/line of the navigation, the
destination it reaches, and the destination it should reach or the reset it needs.
