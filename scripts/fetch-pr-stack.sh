#!/usr/bin/env bash
# Writes stack.json: the reviewed PR plus the open PRs stacked below it (following base
# branches down) and above it (following head branches up). Env: PR, GITHUB_REPOSITORY, GH_TOKEN.
set -euo pipefail

echo '{"available": false}' > stack.json

fields=number,title,body,baseRefName,headRefName
pr_json=$(gh pr view "$PR" --repo "$GITHUB_REPOSITORY" --json "$fields")
head=$(jq -r .headRefName <<<"$pr_json")
max_prs=20

below='[]'
base=$(jq -r .baseRefName <<<"$pr_json")
seen=" $head "
while [ "$(jq length <<<"$below")" -lt "$max_prs" ]; do
  case "$seen" in *" $base "*) break ;; esac
  seen="$seen$base "
  parent=$(gh pr list --repo "$GITHUB_REPOSITORY" --state open --head "$base" \
    --json "$fields" --jq '.[0] // empty')
  [ -n "$parent" ] || break
  below=$(jq --argjson p "$parent" '. + [$p]' <<<"$below")
  base=$(jq -r .baseRefName <<<"$parent")
done

above='[]'
queue=("$head")
while [ "${#queue[@]}" -gt 0 ] && [ "$(jq length <<<"$above")" -lt "$max_prs" ]; do
  branch=${queue[0]}
  queue=("${queue[@]:1}")
  children=$(gh pr list --repo "$GITHUB_REPOSITORY" --state open --base "$branch" --json "$fields")
  while IFS= read -r child_head; do
    [ -n "$child_head" ] || continue
    case "$seen" in *" $child_head "*) continue ;; esac
    seen="$seen$child_head "
    queue+=("$child_head")
  done < <(jq -r '.[].headRefName' <<<"$children")
  above=$(jq --argjson c "$children" '. + $c | unique_by(.number)' <<<"$above")
done

jq -n --argjson pr "$pr_json" --argjson below "$below" --argjson above "$above" \
  '{available: true, pr: $pr, below: $below, above: $above}' > stack.json
echo "Wrote stack.json ($(jq '.below | length' stack.json) PRs below, $(jq '.above | length' stack.json) above)"
