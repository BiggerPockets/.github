#!/usr/bin/env bash
# Writes stack.json: the reviewed PR plus the open PRs stacked below it (following base
# branches down) and above it (based on its head branch). Env: PR, GITHUB_REPOSITORY, GH_TOKEN.
set -euo pipefail

# Written first so a failed lookup still hands the review an empty stack.
echo '{"pr": null, "below": [], "above": []}' > stack.json

fields=number,title,body,baseRefName,headRefName
pr_json=$(gh pr view "$PR" --repo "$GITHUB_REPOSITORY" --json "$fields")

below='[]'
base=$(jq -r .baseRefName <<<"$pr_json")
seen=" $(jq -r .headRefName <<<"$pr_json") "
for _ in 1 2 3 4 5 6 7 8 9 10; do
  case "$seen" in *" $base "*) break ;; esac
  seen="$seen$base "
  parent=$(gh pr list --repo "$GITHUB_REPOSITORY" --state open --head "$base" \
    --json "$fields" --jq '.[0] // empty')
  [ -n "$parent" ] || break
  below=$(jq --argjson p "$parent" '. + [$p]' <<<"$below")
  base=$(jq -r .baseRefName <<<"$parent")
done

above=$(gh pr list --repo "$GITHUB_REPOSITORY" --state open \
  --base "$(jq -r .headRefName <<<"$pr_json")" --json "$fields")

jq -n --argjson pr "$pr_json" --argjson below "$below" --argjson above "$above" \
  '{pr: $pr, below: $below, above: $above}' > stack.json
echo "Wrote stack.json ($(jq '.below | length' stack.json) PRs below, $(jq '.above | length' stack.json) above)"
