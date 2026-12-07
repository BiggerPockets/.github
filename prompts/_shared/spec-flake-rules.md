A flaky spec passes on the author's branch and then fails at random on everyone else's.
Report a spec the diff adds or changes when its result depends on one of these, and name
the mechanism and the line:

- Browser timing. In a JavaScript-driven system spec a click, select or check returns
  before the request it starts has finished. Flag a database read, a record reload, a
  `visit` or a page refresh that comes after such an action without first waiting on what
  the page shows once the request is done. The wait must be on something that only appears
  after the server answers: content that was already on the page, or an optimistic UI
  update drawn before the request, proves nothing. Flag a click on a control the page may
  not have enabled or hydrated yet (a Save button that starts disabled, a React button
  before it mounts), and a node found before a navigation and used after it.
- Message expectations across the browser. `expect(...).to receive` or
  `expect_any_instance_of` in a JavaScript-driven spec, for a call the app server makes
  while answering the browser, is checked at the end of the example whether or not that
  request has arrived. Ask for `allow`, then `have_received` after waiting on the page, or
  for an assertion on the page itself.
- Record ids. A literal id in the spec (`id: 1`, `[1]`), or app code that names production
  rows by id (a forum, user or category id constant), meets a record the spec created
  whenever the id sequence lands on it. Ask for ids taken from records the spec creates.
- Random data. `rand`, `sample`, `shuffle`, `SecureRandom` or a random Faker number or
  boolean in a factory or a spec, when the assertion holds for only some of the values it
  can draw. Text whose length varies (a Faker paragraph) checked against a length limit or
  truncation counts too.
- The clock. `freeze_time` or `travel_to` that covers the action but not the expectation
  that compares against `Time.current`; `be_within` windows that a slow CI machine can
  exceed; relative times that sit on a boundary (`1.day.ago` asserted as "1 day",
  month ends, daylight-saving days, the date in another time zone).
- Order. `eq([a, b])` against a query or association with no `order`, where the database
  may return rows in any order; ask for `contain_exactly` or an explicit order.
- Other examples. A spec that passes only because an earlier example built something it
  needs (a search index, a cached value, a class-level memo), or that leaves global state
  behind for the next one (a constant it defines, configuration it changes and doesn't
  restore, a buffer it doesn't clear, `config.include` outside an example group).

Do not flag:
- A wait that already happens through a helper the spec calls, or through a Capybara
  matcher that retries (`have_content`, `have_current_path`, `have_button`) on the outcome.
- A spec that doesn't run in a browser (rack_test, request, controller, model specs) for
  browser timing; those requests finish before the next line runs.
- A fixed seed, a frozen clock or a stubbed random source that already pins the value.

Treat a flaky spec as blocking: it fails other people's builds after it merges. Suggest the
specific wait, stub or fixed value that removes the dependence.
