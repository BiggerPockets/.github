Apply this only when the diff changes a dependency manifest or lockfile (Gemfile,
Gemfile.lock, package.json, yarn.lock, bun.lock, package-lock.json, composer.json,
composer.lock, go.mod, go.sum) or a `uses:` line in a GitHub Actions workflow. Skip it
for every other pull request, and review a Dependabot PR as the dependency change it is.

- List each package added, removed or changed with its old and new version, direct or
  transitive, in the summary.
- Flag each package that is newly added, including a new transitive one. A bump that pulls
  in a package nobody asked for is a finding.
- Flag a version published less than 7 days ago. Take the date from the lockfile or the
  package registry; if you cannot reach either, say the age is unchecked.
- Flag a new install or lifecycle script (`preinstall`, `install`, `postinstall`,
  `prepare`, a gem extension, a Go `generate` hook), a changed registry or resolved URL, a
  git or tarball source, and an action referenced by anything other than a full 40-character
  commit SHA.

Request changes when any of this looks like a supply chain risk, such as an unexpected new
package, a very fresh release, a script that runs on install, or a source that moved off
the official registry. Say what a human should check upstream: the package's repository and
release notes, its maintainers and recent ownership changes, and the diff between the
old and new published versions. Do not request changes for an ordinary bump of a
long-published release.
