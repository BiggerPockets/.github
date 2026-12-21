Every value a request supplies is chosen by whoever sent it: a query string, a form or
JSON body, a header, a cookie. Bots send a key in a shape the code does not expect
(`?q[]=x` or `?q[a]=b` where it reads one string, a string where it reads an object),
junk where it reads a number, date, URL or JSON, a number far out of range, or no value
for a key it requires. Each of those must end in a 4xx the code chose. An exception that
becomes a 500 is the finding.

For each read of request input the diff adds or changes, follow the value to where it is
used and report as blocking, under category `correctness`, when the diff:
- calls a method on it that only one type has (`params[:q].strip`, `.downcase`, `.split`,
  `.to_sym`, `.to_i`, `=~`), which raises on an array or a hash;
- reaches through it without checking each level (`params[:filter][:location]`,
  `params.dig(:a, :b)`, `params.require(:a).permit(...)`, `params.require(:a).require(:b)`),
  which raises when the outer value is a string or an array;
- hands it, unchecked, to code that needs one value: `find_by(slug: params[:slug])` raises
  on a hash, a URL helper raises on unpermitted parameters, the session store cannot
  serialize them, and a model, service or job that calls string methods on it raises. A
  filter meant to take a list (`where(id: ids)`) is fine when the list is read as an array
  of single values, as `params.permit(ids: [])` does;
- parses it with a call that raises on bad input (`Integer(...)`, `Float(...)`,
  `Date.parse`, `Time.zone.parse`, `JSON.parse`, `URI.parse`) and does not handle that;
- passes a number from it to `page`, `per_page`, `limit` or `offset` with no upper and lower
  bound;
- uses it to pick a method, class, column or sort order (`send`, `constantize`, `order`,
  a hash lookup) without an allowlist;
- calls a method on a required value without checking it is there.

The fix to name: read a required value with `params.expect(:id)`, which answers 400 when
it is missing or the wrong shape. `params.expect(user: [:name])` does the same for the
object but not for each key inside it, so a key the code then calls a method on still needs
a presence check. For an optional value, check the shape before using it and answer 400,
through the helper the app already has for strict parameter reads when it has one. Grep the
controller concerns before asking for a new check. Use
`Integer(value.to_s, 10, exception: false)` for numbers, a clamp for paging values, and an
allowlist with a default for a sort or a type name. Ask for
a spec that sends the malformed value and expects the 4xx.

Do not report:
- an array or a hash arriving where the value was read through `params.expect`, a scalar
  `permit` filter, or the app's strict helper, since those refuse both. Two cases stay
  findings: the value is absent and the code calls a method on it, or a JSON body can
  supply a number or boolean and the code calls a string method without `to_s`;
- a path segment used as a string, since the router only ever supplies a string there;
- a deliberate fallback, such as an unknown sort that selects the default order or a page
  below 1 that shows the first page;
- a read the diff does not add or change. Mention it as non-blocking when it sits beside
  one the diff does change.
