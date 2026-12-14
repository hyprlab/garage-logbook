#!/usr/bin/env python3
"""Check the repository's documentation still holds its shape.

These are Hylki's rules for keeping the README a front door rather than the
manual, and docs/ from drifting:

  * every relative link and #anchor in a Markdown file resolves
  * README.md stays under its line budget: detail belongs in docs/
  * every docs/*.md is listed in docs/README.md and linked from somewhere
  * docs/ holds documentation, not artwork (that is data/repo/)
  * the top level holds only README.md and CHANGELOG.md
  * the documentation is free of em dashes
  * CHANGELOG.md keeps its "## Unreleased" section

Run it after touching any .md; tools/prepare-release.sh runs it too. It
prints what is wrong and exits non-zero, or says everything is in order.
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# The README is the front door, not the manual. Raising this is a decision,
# not a formality: what pushed it over probably belongs in docs/.
README_MAX_LINES = 180

# The Markdown allowed at the top level: the front page and the history.
# Everything else is documentation and lives in docs/ (SECURITY.md included:
# GitHub finds a security policy in docs/ as readily as at the top).
TOP_LEVEL_MD = {"README.md", "CHANGELOG.md"}

# An em dash is a colon, a comma or a full stop that has not decided which it
# is. The changelog is a record of what was published and keeps its own.
EM_DASH_OK = {"CHANGELOG.md"}

problems: list[str] = []


def problem(where: str, what: str) -> None:
    problems.append(f"{where}: {what}")


def ignored(files: list[pathlib.Path]) -> set[pathlib.Path]:
    # A file git ignores or excludes is somebody's local notes (CLAUDE.md is
    # local only), so it is neither checked nor counted as unexpected.
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "check-ignore", "--stdin"],
            input="\n".join(str(f) for f in files),
            capture_output=True,
            text=True,
        ).stdout
    except OSError:
        return set()
    return {pathlib.Path(line) for line in out.splitlines()}


def markdown_files() -> list[pathlib.Path]:
    files = sorted(ROOT.glob("*.md")) + sorted(ROOT.glob("docs/*.md"))
    skip = ignored(files)
    return [f for f in files if f not in skip]


def anchors(path: pathlib.Path) -> set[str]:
    """The #fragments GitHub makes from a file's headings."""
    out = set()
    for line in prose_blocks(path.read_text()).splitlines():
        m = re.match(r"#+\s+(.*)", line)
        if not m:
            continue
        slug = m.group(1).lower().replace("&", "")
        slug = re.sub(r"[^\w\s-]", "", slug).strip().replace(" ", "-")
        out.add(slug)
    return out


def prose_blocks(text: str) -> str:
    """The text without its fenced code blocks."""
    return re.sub(r"^\s*```.*?^\s*```", "", text, flags=re.S | re.M)


def prose(text: str) -> str:
    """The text with its code out: a fenced block or an inline span is an
    example, and paths and commands in them are not links."""
    return re.sub(r"`[^`]*`", "", prose_blocks(text))


def links(text: str):
    """Every local target a page points at: Markdown links, and the HTML
    <img src>/<source srcset> the README's banner is built from."""
    text = prose(text)
    for m in re.finditer(r"\]\(([^)\s]+)\)", text):
        yield m.group(1)
    for m in re.finditer(r'(?:src|srcset|href)="([^"]+)"', text):
        yield m.group(1)


def check_links() -> None:
    for f in markdown_files():
        for link in links(f.read_text()):
            if re.match(r"^[a-z][a-z0-9+.-]*:", link, re.I):
                continue  # http:, https:, mailto: and friends
            path, _, frag = link.partition("#")
            target = (f.parent / path).resolve() if path else f.resolve()
            rel = f.relative_to(ROOT)
            if not target.exists():
                problem(str(rel), f"broken link: {link}")
            elif frag and target.suffix == ".md" and frag not in anchors(target):
                problem(str(rel), f"broken anchor: {link}")


def check_readme_length() -> None:
    lines = len((ROOT / "README.md").read_text().splitlines())
    if lines > README_MAX_LINES:
        problem(
            "README.md",
            f"{lines} lines, over the {README_MAX_LINES}-line budget: the detail probably belongs in docs/",
        )


def check_docs_index() -> None:
    index = ROOT / "docs/README.md"
    if not index.exists():
        problem("docs/README.md", "missing: it is the index of docs/")
        return
    listed = set(re.findall(r"\]\((\w[\w-]*\.md)\)", index.read_text()))
    body = "\n".join(f.read_text() for f in markdown_files() if f != index)
    for doc in sorted(ROOT.glob("docs/*.md")):
        if doc == index:
            continue
        if doc.name not in listed:
            problem("docs/README.md", f"{doc.name} is not in the index")
        if doc.name not in body:
            problem(f"docs/{doc.name}", "nothing links to it")


def check_where_things_live() -> None:
    for f in sorted((ROOT / "docs").rglob("*")):
        if f.is_file() and f.suffix != ".md":
            problem(
                f"docs/{f.relative_to(ROOT / 'docs')}",
                "not documentation: artwork goes in data/repo/",
            )
    top = sorted(ROOT.glob("*.md"))
    skip = ignored(top)
    for f in top:
        if f.name not in TOP_LEVEL_MD and f not in skip:
            problem(f.name, "top-level Markdown belongs in docs/")


def check_em_dashes() -> None:
    for f in markdown_files():
        if f.name in EM_DASH_OK:
            continue
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if "—" in line:
                problem(
                    f"{f.relative_to(ROOT)}:{n}",
                    "em dash: a colon, a comma or a full stop replaces it",
                )


def check_changelog() -> None:
    if "\n## Unreleased" not in (ROOT / "CHANGELOG.md").read_text():
        problem("CHANGELOG.md", 'no "## Unreleased" section for work to collect in')


for check in (
    check_links,
    check_readme_length,
    check_docs_index,
    check_where_things_live,
    check_em_dashes,
    check_changelog,
):
    check()

if problems:
    print("\n".join(problems))
    print(f"\n{len(problems)} problem(s). See tools/check-docs.py for the rules.")
    sys.exit(1)
print("docs in order")
