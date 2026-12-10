"""Find report lines that state a number without saying where it came from.

Project rule (README): "Every figure cites the notebook or script that produced it." In the LaTeX
report we keep that rule by ending any line that states a result with a comment such as
``% src: reports/results_final.csv (notebooks/05_final.ipynb)``. This module lists the
lines that state a number but have no such comment, so the editor can fix them before
submission. It is a reminder, not a proof: it cannot tell whether the cited file really
holds the number.
"""
from __future__ import annotations

import re
from pathlib import Path

SOURCE_MARK = "% src:"

# A number in running text: 0.60, 35, 1,227, 74%, 2.3x. Not part of a word (e.g. PM2.5, M6,
# E3, 01_eda) because those are names, not results.
_NUMBER = re.compile(r"(?<![\w.\\{])\d+(?:[.,]\d+)*(?![\w])")

# LaTeX pieces whose digits are not results: commands with arguments that hold labels, refs,
# citations, sizes or file names.
_IGNORED_COMMANDS = re.compile(
    r"\\(?:label|ref|eqref|cite|input|include|includegraphics|url|href|section|subsection|"
    r"subsubsection|caption|textsubscript|si|SI|YOURWORDS|vspace|hspace)\*?(?:\[[^\]]*\])?\{[^}]*\}"
)
_LENGTH = re.compile(r"\d*\.?\d+\s*(?:pt|cm|mm|in|em|ex)\b|\d*\.?\d+\\(?:columnwidth|linewidth|textwidth)")


# Commands whose whole argument (even across lines) is not a result: placeholders for
# student text, the title block and author block.
_BLANKED_COMMANDS = ("YOURWORDS", "title", "author", "IEEEauthorblockN", "IEEEauthorblockA",
                     "IEEEkeywords")


def _blank_arguments(tex: str) -> str:
    """Replace the braced argument of each command in ``_BLANKED_COMMANDS`` with spaces.

    Newlines are kept so line numbers stay the same. Braces are matched, so an argument may
    span several lines and hold nested commands.
    """
    chars = list(tex)
    pattern = re.compile(r"\\(?:%s)\*?\s*\{" % "|".join(_BLANKED_COMMANDS))
    for match in pattern.finditer(tex):
        depth, j = 1, match.end()
        while j < len(tex) and depth:
            if tex[j] == "{" and tex[j - 1] != "\\":
                depth += 1
            elif tex[j] == "}" and tex[j - 1] != "\\":
                depth -= 1
            if depth and chars[j] != "\n":
                chars[j] = " "
            j += 1
    return "".join(chars)


def _text_part(line: str) -> tuple[str, str]:
    """Split a LaTeX line into its text and its comment (an unescaped ``%`` starts a comment)."""
    match = re.search(r"(?<!\\)%", line)
    if match is None:
        return line, ""
    return line[: match.start()], line[match.start():]


def unsourced_number_lines(tex: str) -> list[tuple[int, str]]:
    """Return ``(line_number, line)`` for each line stating a number with no ``% src:`` comment.

    Ignored: comment-only lines, ``\\YOURWORDS{...}`` placeholders and the title block, lines inside the preamble (before ``\\begin{document}`` when
    there is one), years in citations, numbers inside labels/refs/sizes, and years such as
    2023 on their own (dates are not results). Line numbers start at 1.
    """
    original = tex.splitlines()
    lines = _blank_arguments(tex).splitlines()
    start = 0
    for i, line in enumerate(lines):
        if line.strip().startswith(r"\begin{document}"):
            start = i + 1
            break

    found = []
    for i in range(start, len(lines)):
        line = lines[i]
        text, comment = _text_part(line)
        if not text.strip() or SOURCE_MARK in comment:
            continue
        cleaned = _LENGTH.sub(" ", _IGNORED_COMMANDS.sub(" ", text))
        numbers = [n for n in _NUMBER.findall(cleaned) if not _is_year(n)]
        if numbers:
            found.append((i + 1, original[i]))
    return found


def _is_year(token: str) -> bool:
    return token.isdigit() and len(token) == 4 and 1900 <= int(token) <= 2100


def check_report(report_dir: Path) -> dict[Path, list[tuple[int, str]]]:
    """Run :func:`unsourced_number_lines` on every ``.tex`` file under ``report_dir``."""
    results = {}
    for path in sorted(Path(report_dir).rglob("*.tex")):
        hits = unsourced_number_lines(path.read_text(encoding="utf-8"))
        if hits:
            results[path] = hits
    return results
