When the diff adds or changes the condition that decides whether a page is indexed (a
robots meta tag or `X-Robots-Tag` header set to `noindex`, a canonical that points at
another URL, a `robots.txt` rule), find the sitemap that lists that kind of page and check
that it lists the same set of pages. The sitemap config is usually outside the diff, so grep
for the sitemap generator and for the page's route helper or path pattern, and read it. Do
not assume it was updated because the diff does not touch it.

Report as blocking, under category `routing`, when:
- the sitemap still lists pages the diff now marks `noindex`, or canonicalizes to another URL;
- the diff makes a set of pages indexable and the sitemap that covers that kind of page
  leaves them out.

When the page decides at request time from its own data (for example, `noindex` when a
results list is empty), the sitemap needs an equivalent query, since it is built in a batch
and cannot render the page to find out.

Why this blocks: a sitemap that lists `noindex` pages sends search engines conflicting
signals, spends crawl budget on pages that will not be indexed, and surfaces as "Submitted
URL marked noindex" errors in Search Console. The page and the sitemap each pass their own
specs, so the mismatch stays invisible until someone checks the live site.

The fix to name: filter the sitemap by the same condition the page uses, ideally through one
shared scope or method that both call, so the two cannot drift apart again.

A sitemap change that ships separately is not a finding only when the ticket, the PR
description, the discussion or another PR in stack.json says so. Quote that sentence.
