import pytest

from patches_page import Patch, inline, page, problems, rows, title


def test_rows_reads_only_the_table_of_the_patches() -> None:
    readme = "| Patch | Error |\n| --- | --- |\n| `0001` | A `move` | `a.ll` |\n| Path | x | y |\n"
    assert rows(readme) == {"0001": ("A `move`", "`a.ll`")}
    assert rows("") == {}


def test_title_joins_the_lines_that_git_folds() -> None:
    assert title("Subject: [PATCH] [M68k] Use SUBQ\n when only Z\n\nBody") == "Use SUBQ when only Z"
    assert title("Subject: [PATCH 1/4] [M68k] Keep CCR") == "Keep CCR"
    with pytest.raises(ValueError):
        title("no subject")


def test_inline_escapes_what_is_not_code() -> None:
    assert inline("a < b `x<<1`") == "a &lt; b <code>x&lt;&lt;1</code>"


def test_page_marks_the_corrections() -> None:
    fix = Patch("0001", "One", "0001-one.patch", "wrong", "`a.ll`")
    other = Patch("0002", "Two", "0002-two.patch", "Not an error: slow", "`b.ll`")
    text = page([fix, other])
    assert text.count('class="fix"') == 1
    assert "<p>Slow.</p>" in text


def test_problems_finds_what_is_missing() -> None:
    good = 'The 1 patches <a href="patches.html#0001">'
    assert problems(["0001-a.patch"], ["0001"], good) == []
    assert len(problems(["0001-a.patch", "0002-b.patch"], ["0001", "0003"], good)) == 4
