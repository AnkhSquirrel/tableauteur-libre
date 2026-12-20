#!/bin/sh
# Release notes for tag $1, from the Conventional Commits since the previous tag (all of them for the first one),
# grouped by type. Commits go straight to main, so there are no pull requests to list.
# Run locally: sh .github/release-notes.sh v0.1.0
set -eu
tag=$1
previous=$(git describe --tags --abbrev=0 "$tag^" 2>/dev/null || true)
range=${previous:+$previous..}$tag

section() {
    lines=$(git log --no-merges --format='- %s (%h)' "$range" | grep -E "^- ($2)(\(|!|:)" || true)
    if [ -n "$lines" ]; then
        printf '## %s\n\n%s\n\n' "$1" "$lines"
    fi
}

section "Features" "feat"
section "Fixes" "fix"
section "Performance" "perf"
section "Other changes" "refactor|docs|style|test|chore|build|ci"
if [ -n "$previous" ]; then
    echo "**Full changelog**: https://github.com/${GITHUB_REPOSITORY:-AnkhSquirrel/tableauteur-libre}/compare/$previous...$tag"
fi
