""".astrabot packages: what an author submits and what Astra Qt installs.

A package is a zip with the bot folder plus `ASTRA-PACKAGE.json` (id, version, SHA-256 of every file).
Astra adds `ASTRA-SIGNATURE.json` after review: an Ed25519 signature of the exact ASTRA-PACKAGE.json bytes made with
the publisher key that only the owner has. Astra Qt installs and runs only packages whose signature and hashes match.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
from pathlib import Path
import time
import zipfile

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from .bot import SDK_VERSION
from .licence import b64u, unb64u
from .manifest import MANIFEST_NAME, Manifest, _numbers, changelog_gap, load as load_manifest

CARD_FILE = "card/card.json"
PACKAGE_FILE = "ASTRA-PACKAGE.json"
SIGNATURE_FILE = "ASTRA-SIGNATURE.json"
EXTENSION = ".astrabot"
MAX_PACKAGE_BYTES = 200 * 1024 * 1024
MAX_FILES = 5000
MAX_CLOSED_BYTES = 800 * 1024 * 1024  # a closed build carries Python and OpenCV; the server and Astra Qt have the same limit
MAX_CLOSED_FILES = 6000
EXCLUDE = [".git", ".git/*", "*/.git/*", "__pycache__", "*/__pycache__/*", "*.pyc", ".venv", ".venv/*", "venv",
           "venv/*", ".data", ".data/*", "dist", "dist/*", "recordings", "recordings/*", ".idea", ".idea/*",
           ".vscode", ".vscode/*", ".astra-history", ".astra-history/*", "*.astrabot", ".env", "*.pem", "*.key",
           ".DS_Store", "Thumbs.db", PACKAGE_FILE, SIGNATURE_FILE,
           # то же, что closed_files() не пускает в закрытую сборку: журналы, базы, мусор сборки и снимки
           "logs", "logs/*", "*.log", "*.sqlite", "*.sqlite3", "*.db", "node_modules", "node_modules/*",
           "screenshots", "screenshots/*"]


def _excluded(rel: str, extra: list[str]) -> bool:
    parts = rel.split("/")
    for pattern in EXCLUDE + extra:
        if fnmatch.fnmatch(rel, pattern) or any(fnmatch.fnmatch(p, pattern) for p in parts):
            return True
    return False


def _ignore_patterns(folder: Path) -> list[str]:
    path = folder / ".astraignore"
    if not path.exists():
        return []
    return [line.strip().rstrip("/") for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]


def collect(folder: str | Path) -> list[tuple[str, Path]]:
    """Files that go into the package: (relative posix path, absolute path)."""
    folder = Path(folder).resolve()
    extra = _ignore_patterns(folder)
    files = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(folder).as_posix()
        if not _excluded(rel, extra):
            files.append((rel, path))
    return files


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def referenced_files(manifest: Manifest) -> list[str]:
    """Files the manifest and the workspace point at: icon, cover, mode and option pictures, demo scene."""
    names = [manifest.icon, manifest.cover, manifest.layout, *(m.image for m in manifest.modes)]
    for s in manifest.settings:
        names += [str(o.get("image") or "") for o in s.options]
    space = manifest.workspace
    if space is not None:
        names += [space.demo, *(slot.file for slot in space.images), *(p.image for p in space.profiles)]
        for c in space.collections:
            names += [i.image for i in c.items]
            for f in c.fields:
                names += [str(o.get("image") or "") for o in f.options]
    return sorted({str(n).replace("\\", "/").strip("/") for n in names if n})


def closed_files(folder: str | Path) -> list[tuple[str, Path]]:
    """Every file of a closed build, nothing is left out silently: a program without its cacert.pem does not work.
    What has no place in it (sources, logs, private keys) is an error."""
    folder = Path(folder).resolve()
    files = [(p.relative_to(folder).as_posix(), p) for p in sorted(folder.rglob("*")) if p.is_file()]
    wrong = [rel for rel, path in files if rel in (PACKAGE_FILE, SIGNATURE_FILE) or rel.split("/")[0] in ("logs", ".data", ".git", ".venv")
             or "__pycache__" in rel or rel.endswith((".log", ".env", ".key"))
             or rel.endswith(".pem") and b"PRIVATE KEY" in path.read_bytes() or "/" not in rel and rel.endswith(".py")]
    if wrong:
        raise ValueError(f"these files do not belong into a closed build: {', '.join(wrong[:5])}")
    return files


def card_with_changes(folder: Path, manifest: Manifest) -> bytes | None:
    """The bytes of `card/card.json` for the package: the same card plus what changed (None without a card).

    `changes` is the text of the packed version, `history` every version up to it, newest first. The file on disk
    is never touched: the version history lives in `astra-bot.json`, the card of the catalog only carries a copy.
    """
    path = folder / CARD_FILE
    if not path.is_file():
        return None
    try:
        card = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{CARD_FILE}: {exc}") from exc
    if not isinstance(card, dict):
        raise ValueError(f"{CARD_FILE} must be a JSON object with the fields of the card "
                         '({"title": ..., "summary": ..., "description": {...}})')
    top = _numbers(manifest.version)
    history = [c for c in manifest.changelog if _numbers(c.version) <= top]
    current = next((c for c in history if c.version == manifest.version), None)
    if current is not None:
        card["changes"] = {language: "\n".join(lines) for language, lines in current.texts.items()}
    card["history"] = [{"version": c.version, "date": c.date,
                        "changes": {language: list(lines) for language, lines in c.texts.items()}} for c in history]
    return json.dumps(card, ensure_ascii=False, indent=1).encode("utf-8")


def pack(folder: str | Path, out_dir: str | Path | None = None, closed: bool = False) -> Path:
    """Build `<out_dir>/<id>-<version>.astrabot` from a checked bot folder. `closed`: our own build for the catalog."""
    folder = Path(folder).resolve()
    manifest = load_manifest(folder)
    gap = changelog_gap(manifest.version, manifest.changelog)
    if gap:
        raise ValueError(gap)
    files = closed_files(folder) if closed else collect(folder)
    most_files, most_bytes = (MAX_CLOSED_FILES, MAX_CLOSED_BYTES) if closed else (MAX_FILES, MAX_PACKAGE_BYTES)
    if closed and manifest.entry_kind != "exe":
        raise ValueError("a closed build starts with an exe")
    inside = {rel for rel, _ in files}
    if MANIFEST_NAME not in inside:
        raise ValueError(f"{MANIFEST_NAME} is excluded from the package")
    # A picture or a data file the manifest points at must never disappear from the package without a word.
    dropped = [rel for rel in referenced_files(manifest) if rel not in inside and (folder / rel).is_file()]
    if dropped:
        raise ValueError(f"the manifest points at files the package leaves out: {', '.join(dropped[:5])}; "
                         "move them out of excluded folders (logs, screenshots, node_modules, dist, ...) "
                         "or fix .astraignore")
    if len(files) > most_files:
        raise ValueError(f"more than {most_files} files; exclude data with .astraignore")
    total = sum(p.stat().st_size for _, p in files)
    if total > most_bytes:
        raise ValueError(f"package is {total / 1e6:.0f} MB, the limit is {most_bytes / 1e6:.0f} MB")
    # The card of the catalog goes in with the version history added; the index must describe the written bytes.
    card = card_with_changes(folder, manifest) if any(rel == CARD_FILE for rel, _ in files) else None
    index = {
        "format": "astra-bot-package", "format_version": 1, "bot": manifest.id, "bot_version": manifest.version,
        "name": manifest.name, "entry": {manifest.entry_kind: manifest.entry}, "sdk_version": SDK_VERSION,
        "created_at": int(time.time()),
        "files": [{"path": rel, "size": len(card), "sha256": hashlib.sha256(card).hexdigest()}
                  if rel == CARD_FILE and card is not None
                  else {"path": rel, "size": p.stat().st_size, "sha256": sha256_file(p)} for rel, p in files],
    }
    out = Path(out_dir) if out_dir else folder / "dist"
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{manifest.id}-{manifest.version}{EXTENSION}"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr(PACKAGE_FILE, json.dumps(index, ensure_ascii=False, indent=1))
        for rel, path in files:
            if rel == CARD_FILE and card is not None:
                z.writestr(rel, card)
            else:
                z.write(path, rel)
    return target


def read_index(package: str | Path) -> dict:
    with zipfile.ZipFile(package) as z:
        return json.loads(z.read(PACKAGE_FILE))


def sign(package: str | Path, private_key: Ed25519PrivateKey, key_id: str = "astra-publisher-1") -> None:
    """Astra side, after review: add ASTRA-SIGNATURE.json to the package (never run this on author machines)."""
    with zipfile.ZipFile(package) as z:
        raw = z.read(PACKAGE_FILE)
        if SIGNATURE_FILE in z.namelist():
            raise ValueError("package is already signed")
    signature = {"key_id": key_id, "signature": b64u(private_key.sign(raw)), "signed_at": int(time.time())}
    with zipfile.ZipFile(package, "a") as z:
        z.writestr(SIGNATURE_FILE, json.dumps(signature))


def verify(package: str | Path, public_keys: dict[str, str]) -> tuple[bool, list[str]]:
    """Check signature and every file hash. `public_keys` maps key_id -> Ed25519 public key (hex)."""
    problems: list[str] = []
    with zipfile.ZipFile(package) as z:
        names = set(z.namelist())
        if PACKAGE_FILE not in names:
            return False, [f"no {PACKAGE_FILE}"]
        raw = z.read(PACKAGE_FILE)
        if SIGNATURE_FILE not in names:
            problems.append("package is not signed by Astra")
        else:
            sig = json.loads(z.read(SIGNATURE_FILE))
            key_hex = public_keys.get(str(sig.get("key_id")))
            if not key_hex:
                problems.append(f"unknown signing key {sig.get('key_id')!r}")
            else:
                try:
                    Ed25519PublicKey.from_public_bytes(bytes.fromhex(key_hex)).verify(unb64u(sig["signature"]), raw)
                except (InvalidSignature, KeyError, ValueError):
                    problems.append("signature does not match")
        index = json.loads(raw)
        listed = {f["path"] for f in index.get("files", [])}
        extra = names - listed - {PACKAGE_FILE, SIGNATURE_FILE}
        if extra:
            problems.append(f"files not covered by the signature: {sorted(extra)[:5]}")
        for f in index.get("files", []):
            if f["path"] not in names:
                problems.append(f"missing {f['path']}")
                continue
            h = hashlib.sha256()
            with z.open(f["path"]) as data:
                for chunk in iter(lambda: data.read(1 << 20), b""):
                    h.update(chunk)
            if h.hexdigest() != f["sha256"]:
                problems.append(f"{f['path']} was changed after signing")
    return not problems, problems
