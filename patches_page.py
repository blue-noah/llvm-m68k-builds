#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///
"""Write docs/patches.html from the table of the patches in README.md.

Usage: patches_page.py [--check]

The README is the only place where a patch is described. With --check nothing is written: it fails
if the page is old, if a patch has no row or a row no patch, or if the first page of the site does
not name a patch. CI runs it on every pull request.
"""

import argparse
import html
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPOSITORY = "https://github.com/blue-noah/llvm-m68k-builds/blob/main/patches/"
NOT_AN_ERROR = "Not an error: "


@dataclass
class Patch:
    number: str
    title: str
    file: str
    text: str
    tests: str

    @property
    def is_fix(self) -> bool:
        return not self.text.startswith(NOT_AN_ERROR)


def rows(readme: str) -> dict[str, tuple[str, str]]:
    """The text and the tests of each patch, by its number."""
    found: dict[str, tuple[str, str]] = {}
    for line in readme.splitlines():
        if match := re.fullmatch(r"\| `(\d{4})` \| (.*) \| (.*) \|", line):
            found[match[1]] = (match[2], match[3])
    return found


def title(patch: str) -> str:
    """The subject of a patch, which git can fold on more lines."""
    match = re.search(
        r"^Subject: \[PATCH[^\]]*\] (?:\[M68k\] )?(.*(?:\n .*)*)", patch, re.MULTILINE
    )
    if not match:
        raise ValueError("a patch without a subject")
    return " ".join(match[1].split())


def inline(text: str) -> str:
    """Markdown's `code` as HTML: the table has nothing else."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(text, quote=False))


def section(patch: Patch) -> str:
    text = patch.text.removeprefix(NOT_AN_ERROR)
    text = text[0].upper() + text[1:]
    fix = ' <span class="fix">correction</span>' if patch.is_fix else ""
    return (
        f'<article class="patch" id="{patch.number}">\n'
        f'<h3><a href="{REPOSITORY}{patch.file}">{patch.number}</a> {inline(patch.title)}{fix}</h3>\n'
        f"<p>{inline(text)}.</p>\n"
        f'<p class="tests">Tests: {inline(patch.tests)}</p>\n'
        "</article>"
    )


def page(patches: list[Patch]) -> str:
    fixes = sum(patch.is_fix for patch in patches)
    return PAGE.format(
        count=len(patches),
        fixes=fixes,
        others=len(patches) - fixes,
        patches="\n".join(map(section, patches)),
    )


PAGE = """<!doctype html>
<!-- Written by patches_page.py from README.md: do not change it by hand. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>The patches - llvm-m68k-builds</title>
<meta name="description" content="What each of the {count} patches to LLVM's backend for the Motorola 68000 family changes, why, and the test that covers it.">
<link rel="canonical" href="https://blue-noah.github.io/llvm-m68k-builds/patches.html">
<link rel="icon" type="image/svg+xml" href="favicon.svg">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="band"><div class="in">
<nav aria-label="Pages">
<a href="./">llvm-m68k-builds</a>
<a href="https://github.com/blue-noah/llvm-m68k-builds/releases/latest">Download</a>
<a href="https://github.com/blue-noah/llvm-m68k-builds">Source</a>
</nav>
<h1>The {count} patches</h1>
<p class="lead">{fixes} correct an error. {others} make smaller or faster code. They apply in this order to the LLVM of Rust's nightly. “The game” is HiraHira. The number of each patch opens its file.</p>
</div></header>
<main class="band"><div class="in">
{patches}
</div></main>
<footer class="band muted"><div class="in">
<p>Tests without a folder are in <code>llvm/test/CodeGen/M68k</code>. Not affiliated with the LLVM or the Rust projects.</p>
</div></footer>
</body>
</html>
"""


def problems(files: list[str], described: list[str], first_page: str) -> list[str]:
    numbers = [name[:4] for name in files]
    found = [f"{n} has no row in README.md" for n in numbers if n not in described]
    found += [f"{n} is in README.md and not in patches/" for n in described if n not in numbers]
    found += [
        f"{n} is not in docs/index.html"
        for n in numbers
        if f'href="patches.html#{n}"' not in first_page
    ]
    if f"The {len(files)} patches" not in first_page:
        found.append(f"docs/index.html does not say that the patches are {len(files)}")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description="Write docs/patches.html from README.md.")
    parser.add_argument("--check", action="store_true", help="only say if the page is old")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    files = sorted((here / "patches").glob("*.patch"))
    described = rows((here / "README.md").read_text(encoding="utf-8"))
    first_page = (here / "docs/index.html").read_text(encoding="utf-8")
    found = problems([file.name for file in files], list(described), first_page)
    if not found:
        new = page(
            [
                Patch(
                    file.name[:4],
                    title(file.read_text(encoding="utf-8")),
                    file.name,
                    *described[file.name[:4]],
                )
                for file in files
            ]
        )
        target = here / "docs/patches.html"
        if not args.check:
            target.write_text(new, encoding="utf-8")
        elif not target.exists() or target.read_text(encoding="utf-8") != new:
            found.append("docs/patches.html is old: run ./patches_page.py")
    for problem in found:
        print(f"error: {problem}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
