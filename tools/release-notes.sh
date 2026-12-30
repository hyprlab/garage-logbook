#!/usr/bin/env bash
# Print a draft GitHub release body for one version.
#
#   tools/release-notes.sh 0.4.0 > /tmp/notes-0.4.0.md
#
# The draft is that version's section of CHANGELOG.md (read from the tag once
# it exists), its Keep a Changelog headings renamed for the release page:
# "Added" to "New features", "Fixed" and "Security" to "Fixes", the rest to
# "Changes". It is a draft: shorten each line to a few words and its issue, as
# in docs/RELEASING.md ("Release notes"), before `gh release create`.
#
# With the tag present, it ends with a "Full changelog" compare link against
# the previous tag OF THE SAME KIND (a beta against the previous beta, a stable
# against the previous stable; a first beta against the last stable). No
# commit list: the compare link has it.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${1:?usage: tools/release-notes.sh X.Y.Z[-beta.K]}"
TAG="v$VERSION"

if git rev-parse -q --verify "refs/tags/$TAG" >/dev/null && git cat-file -e "$TAG:CHANGELOG.md" 2>/dev/null; then
    source_cmd=(git show "$TAG:CHANGELOG.md")
else
    source_cmd=(cat CHANGELOG.md)
fi

"${source_cmd[@]}" | python3 -c '
import re, sys
version = sys.argv[1]
text = sys.stdin.read()
m = re.search(r"^## \[" + re.escape(version) + r"\][^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
if not m:
    sys.exit(f"CHANGELOG.md has no section for {version}.")
names = {"Added": "New features", "Fixed": "Fixes", "Security": "Fixes"}
groups = {"New features": [], "Changes": [], "Fixes": []}
head = "Changes"
for line in m.group(1).splitlines():
    if h := re.match(r"### (\w+)", line):
        head = names.get(h.group(1), "Changes")
    elif line.startswith("- "):
        groups[head].append(line[2:].strip())
    elif line.strip() and groups[head]:
        groups[head][-1] += " " + line.strip()
out = []
for head, lines in groups.items():
    if lines:
        out += [f"### {head}:", ""] + [f"- {l}" for l in lines] + [""]
print("\n".join(out).rstrip())
' "$VERSION"

if git rev-parse -q --verify "refs/tags/$TAG" >/dev/null; then
    if [[ "$VERSION" == *-* ]]; then
        prev=$(git tag -l 'v*-*' --sort=-v:refname | grep -vx "$TAG" | head -1 || true)
    fi
    # A stable, or the first beta (nothing earlier of its kind): the newest
    # stable the tag contains.
    if [ -z "${prev:-}" ]; then
        prev=$(git tag -l 'v*' --sort=-v:refname | grep -vE -- '-' | grep -vx "$TAG" \
               | while read -r t; do git merge-base --is-ancestor "$t" "$TAG" && { echo "$t"; break; }; done || true)
    fi
    if [ -n "$prev" ]; then
        repo=$(git remote get-url origin 2>/dev/null | sed -E 's#^(git@[^:]+:|ssh://git@[^/]+/|https://github\.com/)##; s#\.git$##' || true)
        if [[ "$repo" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]]; then
            echo
            echo "---"
            echo
            echo "**Full changelog:** [$prev...$TAG](https://github.com/$repo/compare/$prev...$TAG)"
        fi
    fi
fi
