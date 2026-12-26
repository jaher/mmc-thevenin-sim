#!/usr/bin/env bash
# Run from the repository root on a machine signed in to GitHub CLI.
set -euo pipefail
repo=jaher/mmc-thevenin-sim
site="https://jaher.github.io/mmc-thevenin-sim/"
sha=$(git rev-parse HEAD)
[[ $(git branch --show-current) == main && -z $(git status --porcelain) ]] ||
    { echo 'Expected a clean main branch.' >&2; exit 1; }
python3 -m unittest -v
gh auth status --hostname github.com
endpoint="repos/$repo/pages"
push_main() {
    git -c credential.helper= -c 'credential.helper=!gh auth git-credential' \
        push "https://github.com/$repo.git" "$sha:refs/heads/main"
}
# Switch the source BEFORE the push. Otherwise the same push can also start
# GitHub's branch build, which publishes the README over the tested artifact.
has_pages=$(gh api "repos/$repo" --jq .has_pages)
if [[ $has_pages == false ]]; then
    gh api --method POST "$endpoint" -f build_type=workflow --silent
else
    source_type=$(gh api "$endpoint" --jq .build_type)
    if [[ $source_type != workflow ]]; then
        gh api --method PUT "$endpoint" -f build_type=workflow --silent
    fi
fi
source_type=$(gh api "$endpoint" --jq .build_type)
if [[ $source_type != workflow ]]; then
    echo "Pages source is '$source_type'. Select GitHub Actions in Settings > Pages before pushing." >&2
    exit 1
fi
push_main
run_id=''
for i in {1..30}; do
    run_id=$(gh api "repos/$repo/actions/runs?head_sha=$sha" --jq \
        '[.workflow_runs[] | select(.path == ".github/workflows/pages.yml")][0].id // empty')
    [[ -n "$run_id" ]] && break
    sleep 4
done
[[ -n "$run_id" ]] || { echo "No Pages workflow found for $sha" >&2; exit 1; }
gh run watch "$run_id" --repo "$repo" --exit-status
[[ $(gh api "repos/$repo/commits/main" --jq .sha) == "$sha" ]]
[[ $(gh api "repos/$repo/actions/runs/$run_id" --jq '[.head_sha,.conclusion] | join(" ")') == "$sha success" ]]
python3 verify_site.py "$site" --bytes-only
echo "$site verified at $sha via https://github.com/$repo/actions/runs/$run_id"
