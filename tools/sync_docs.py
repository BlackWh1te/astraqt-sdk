"""Copy the guide and the examples into the SDK package, so `astra-bot mcp` can serve them offline.

    python tools/sync_docs.py            # copy docs/ and examples/ into sdk/python/astra_bot/docs/
    python tools/sync_docs.py --check    # only report what is out of date (exit code 1), for tests and CI

The MCP resources `astra://docs/<topic>`, `astra://docs/en/<topic>` and `astra://examples/<name>/<file>` read
exactly these copies (see astra_bot/mcp_docs.py). A test checks that the copies match the originals.
The English guide (`docs/en/`) goes into `astra_bot/docs/en/` under the same file names as the Russian one.
A root document without a translation yet (WORKSPACE.md) is copied from the Russian original, so the package
always has a file under that name; the real translation replaces it as soon as `docs/en/` gets one.
The JSON schema of the manifest (`docs/astra-bot.schema.json`) goes into the package next to the guide.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys

REPO = Path(__file__).resolve().parents[1]
PACKAGE_DOCS = REPO / "sdk" / "python" / "astra_bot" / "docs"
ROOT_DOCS = ("PROTOCOL.md", "WORKSPACE.md", "GAME_BRIDGE.md")
#: files that are not the guide but still ship with it
EXTRA_FILES = ("astra-bot.schema.json",)


def guide(docs: Path, target: Path, fallback: Path | None = None) -> list[tuple[Path, Path]]:
    """[(file, where it goes)] for one language: the chapters of `<docs>/dev` plus the root documents.

    `fallback` is the folder to take a root document from while this language has no translation of it.
    """
    items: list[tuple[Path, Path]] = []
    for path in sorted((docs / "dev").glob("*.md")):
        items.append((path, target / path.name))
    for name in ROOT_DOCS:
        path = docs / name
        if not path.is_file() and fallback is not None:
            path = fallback / name
        if path.is_file():
            items.append((path, target / name))
    return items


def pairs(repo: Path = REPO, target: Path | None = None) -> list[tuple[Path, Path]]:
    """[(file in the repo, where it goes in the package)] for every document and example file."""
    target = target or PACKAGE_DOCS
    items: list[tuple[Path, Path]] = guide(repo / "docs", target)
    items += guide(repo / "docs" / "en", target / "en", fallback=repo / "docs")
    for name in EXTRA_FILES:
        path = repo / "docs" / name
        if path.is_file():
            items.append((path, target / name))
    examples = repo / "examples"
    if examples.is_dir():
        for path in sorted(examples.rglob("*")):
            if path.is_file():
                items.append((path, target / "examples" / path.relative_to(examples)))
    return items


def stale(repo: Path = REPO, target: Path | None = None) -> list[str]:
    """Copies that are missing or differ from the repo originals (relative to the package docs folder)."""
    target = target or PACKAGE_DOCS
    out: list[str] = []
    for source, destination in pairs(repo, target):
        if not destination.is_file() or destination.read_bytes() != source.read_bytes():
            out.append(destination.relative_to(target).as_posix())
    known = {d.resolve() for _, d in pairs(repo, target)}
    if target.is_dir():
        for path in sorted(target.rglob("*")):
            if path.is_file() and path.resolve() not in known:
                out.append("лишний файл: " + path.relative_to(target).as_posix())
    return out


def sync(repo: Path = REPO, target: Path | None = None) -> list[str]:
    """Copy everything that changed; returns the list of copied files."""
    target = target or PACKAGE_DOCS
    copied: list[str] = []
    for source, destination in pairs(repo, target):
        if destination.is_file() and destination.read_bytes() == source.read_bytes():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        copied.append(destination.relative_to(target).as_posix())
    return copied


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="не копировать, только проверить")
    args = parser.parse_args(argv)
    if args.check:
        problems = stale()
        for name in problems:
            print(f"устарело: {name}")
        print("Копии документов в пакете устарели: python tools/sync_docs.py" if problems
              else "Копии документов в пакете совпадают с docs/ и examples/.")
        return 1 if problems else 0
    copied = sync()
    for name in copied:
        print(f"скопировано: {name}")
    print(f"Готово: {len(copied)} файл(ов) обновлено в {PACKAGE_DOCS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
