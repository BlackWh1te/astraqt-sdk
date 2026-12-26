"""Translations of the guide must keep up with the English original: `docs/en/dev/*.md` -> `docs/<language>/dev/*.md`.

    python tools/check_i18n.py            every language that has a folder
    python tools/check_i18n.py es fr      only these

Compared per chapter: headings, table rows, list items and code blocks one by one, and where the links lead. Comments
and strings inside code may be translated, everything else in a code line may not. Exit code 1 if something differs.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys

REPO = Path(__file__).resolve().parents[1]
LANGUAGES = ("es", "pt-BR", "fr", "de", "zh-CN", "ar", "hi", "id")
FENCE = re.compile(r"^\s*```")


def shape(text: str) -> tuple[list[str], list[list[str]], list[str]]:
    """(kinds of lines outside code, code blocks, link targets without anchors)."""
    kinds, blocks, block = [], [], None
    prose = []
    for line in text.splitlines():
        if FENCE.match(line):
            if block is None:
                block = [line.strip()]
            else:
                blocks.append(block)
                block = None
            continue
        if block is not None:
            block.append(line)
            continue
        prose.append(line)
        head = re.match(r"(#+) ", line)
        kinds += ([head[1]] if head else ["|"] if line.startswith("|") else ["-"] if re.match(r"\s*[-*] ", line)
                  else ["1."] if re.match(r"\s*\d+\. ", line) else [])
    links = [m.split("#")[0] for m in re.findall(r"\]\(([^)\s]+)\)", "\n".join(prose))]
    return kinds, blocks, links


def code_only(line: str) -> str:
    """A code line without comments and the text of strings: those may be translated."""
    line = re.sub(r"\"[^\"]*\"|'[^']*'", '""', line)
    return re.sub(r"\s+", " ", re.sub(r"(#|//|—|←|→).*$", "", line)).strip()


def compare(source: Path, target: Path, language: str) -> list[str]:
    raw = target.read_bytes()
    problems = [text for bad, text in ((raw.startswith(b"\xef\xbb\xbf"), "BOM"), (b"\r" in raw, "CRLF")) if bad]
    (k1, b1, l1), (k2, b2, l2) = shape(source.read_text("utf-8")), shape(raw.decode("utf-8"))
    if k1 != k2:
        at = next((i for i, (a, b) in enumerate(zip(k1, k2)) if a != b), min(len(k1), len(k2)))
        problems.append(f"structure differs at element {at + 1}: {len(k1)} in the original, {len(k2)} here")
    if len(b1) != len(b2):
        problems.append(f"code blocks: {len(b1)} in the original, {len(b2)} here")
    for i, (a, b) in enumerate(zip(b1, b2), 1):
        if len(a) != len(b):
            problems.append(f"code block {i}: {len(a)} lines in the original, {len(b)} here")
            continue
        if a[0] in ("```python", "```powershell", "```json", "```bash"):
            problems += [f"code block {i}, line {n}: {y.strip()[:80]!r}" for n, (x, y) in enumerate(zip(a, b)) if code_only(x) != code_only(y)]
    if language != "en":                                  # the root documents and the way back are the English ones
        l1 = [re.sub(r"^\.\./(\w+\.md)$", r"../../en/\1", link).replace("../../dev/README.md", "../../en/dev/README.md") for link in l1]
    if sorted(l1) != sorted(l2):
        problems.append(f"links: missing {sorted(set(l1) - set(l2))}, extra {sorted(set(l2) - set(l1))}")
    problems += [f"broken link {link}" for link in l2 if not link.startswith(("http", "#", "mailto:")) and link
                 and not (target.parent / link).exists()]
    return problems


def main(names: list[str]) -> int:
    source = REPO / "docs/en/dev"
    failed = 0
    for language in names or [n for n in LANGUAGES if (REPO / "docs" / n).is_dir()]:
        folder = REPO / "docs" / language / "dev"
        for chapter in sorted(source.glob("*.md")):
            target = folder / chapter.name
            problems = compare(chapter, target, language) if target.is_file() else ["not translated"]
            failed += bool(problems)
            for problem in problems:
                print(f"{language}/{chapter.name}: {problem}")
        extra = {p.name for p in folder.glob("*.md")} - {p.name for p in source.glob("*.md")}
        if extra:
            failed += 1
            print(f"{language}: chapters that the original does not have: {sorted(extra)}")
    print("ok" if not failed else f"{failed} chapter(s) to fix")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
