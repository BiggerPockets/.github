In Rails code (controllers, views, helpers, presenters, serializers, mailers, jobs, JSON-LD
and other structured data), build every URL to a page the app serves with its named route
helper. Report as blocking, under category `routing`, when the diff:
- builds an absolute URL by prefixing a host onto a path: a site constant (`SITE_URL`), a
  literal (`"https://www.biggerpockets.com"`), or `request.base_url` /
  `request.protocol + request.host` joined to a `_path` helper or to a hand-written path
  string, as in `"#{SITE_URL}#{market_path(slug)}"`;
- spells out a route as a string (`"/markets/#{slug}"`, `"/markets"`) when a named helper
  for that route exists. Check `config/routes.rb` or `bin/rails routes` before deciding
  none does.

Why this blocks: the hand-built host is wrong on staging, review apps and local
development, and a re-spelled path silently goes stale when the route changes.

The fix to name: the `_url` helper for an absolute URL (`market_url(slug)`, `markets_url`,
`state_market_url(state)`), the `_path` helper for a relative one.

Do not report a hardcoded literal for a value that has no route, such as a JSON-LD `@id`
like the `"#organization"` id, or a URL on another site.
