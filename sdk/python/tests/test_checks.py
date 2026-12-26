"""astra_bot.checks.check(): the static review filter Astra runs on submitted bots (`astra-bot check --strict`)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from astra_bot.checks import Finding, check
from astra_bot.package import collect
from conftest import write_bot

LOOP = """
from astra_bot import Bot, run

{extra}

class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


def make(tmp_path: Path, source: str, *, name: str = "bot", **manifest: Any) -> Path:
    folder = write_bot(tmp_path / name, source, bot_id="test.checked", **manifest)
    (folder / "README.md").write_text("# bot\n", encoding="utf-8")
    return folder


def messages(findings: list[Finding], severity: str) -> list[str]:
    return [f.message for f in findings if f.severity == severity]


def errors(findings: list[Finding]) -> list[str]:
    return messages(findings, "error")


def warnings(findings: list[Finding]) -> list[str]:
    return messages(findings, "warn")


# -------------------------------------------------------------- forbidden
def test_import_frida_is_an_error(tmp_path: Path) -> None:
    manifest, findings = check(make(tmp_path, LOOP.format(extra="import frida")), strict=True)
    assert manifest is not None
    assert any("import frida" in e for e in errors(findings))


def test_read_process_memory_in_source_is_an_error(tmp_path: Path) -> None:
    source = LOOP.format(extra='CALL = "ReadProcessMemory"')
    manifest, findings = check(make(tmp_path, source), strict=True)
    assert manifest is not None
    found = [f for f in findings if f.severity == "error" and "памят" in f.message]
    assert found, errors(findings)
    assert found[0].path == "main.py"
    assert found[0].line > 0


# ----------------------------------------------------------- permissions
def test_import_socket_without_network_permission(tmp_path: Path) -> None:
    manifest, findings = check(make(tmp_path, LOOP.format(extra="import socket")), strict=True)
    assert manifest is not None
    assert any("import socket" in e and "network" in e for e in errors(findings))


def test_import_socket_with_network_permission(tmp_path: Path) -> None:
    folder = make(tmp_path, LOOP.format(extra="import socket"), name="net", permissions=["network"])
    manifest, findings = check(folder, strict=True)
    assert manifest is not None
    assert manifest.permissions == ["network"]
    assert not any("socket" in e for e in errors(findings))
    assert errors(findings) == []


def test_import_subprocess_without_adb_is_a_warning(tmp_path: Path) -> None:
    manifest, findings = check(make(tmp_path, LOOP.format(extra="import subprocess")), strict=True)
    assert manifest is not None
    assert errors(findings) == []
    assert any("import subprocess" in w for w in warnings(findings))


# ---------------------------------------------------------- hidden code
def test_long_base64_literal_is_a_warning(tmp_path: Path) -> None:
    source = LOOP.format(extra='BLOB = "' + "QUJD" * 1250 + '"')          # 5000 base64 characters
    manifest, findings = check(make(tmp_path, source), strict=True)
    assert manifest is not None
    assert errors(findings) == []
    assert any("длинная закодированная строка" in w for w in warnings(findings))


# ------------------------------------------------------------ non-strict
def test_non_strict_ignores_code(tmp_path: Path) -> None:
    folder = make(tmp_path, LOOP.format(extra="import frida\nimport socket"))
    manifest, findings = check(folder, strict=False)
    assert manifest is not None
    assert findings == []

    manifest, strict_findings = check(folder, strict=True)
    assert len(errors(strict_findings)) >= 2


def test_manifest_problems_are_reported_without_strict(tmp_path: Path) -> None:
    folder = make(tmp_path, LOOP.format(extra=""), version="oops")
    manifest, findings = check(folder, strict=False)
    assert manifest is None
    assert any(f.path == "astra-bot.json" for f in findings)
    assert errors(findings)


def test_missing_readme_is_a_warning(tmp_path: Path) -> None:
    folder = write_bot(tmp_path / "noreadme", LOOP.format(extra=""), bot_id="test.checked")
    manifest, findings = check(folder, strict=True)
    assert manifest is not None
    assert any("README" in w or "нет README" in w for w in warnings(findings))


# ------------------------------------------------------------- changelog
def test_a_missing_changelog_entry_is_a_warning_and_a_strict_error(tmp_path: Path) -> None:
    folder = make(tmp_path, LOOP.format(extra=""), name="nochanges", changelog=None)
    manifest, findings = check(folder, strict=False)
    assert manifest is not None and errors(findings) == []
    assert any("нет записи для версии 1.0.0" in w for w in warnings(findings)), warnings(findings)

    _, strict_findings = check(folder, strict=True)
    gap = [f for f in strict_findings if "нет записи для версии" in f.message]
    assert [f.severity for f in gap] == ["error"], "одна находка, а не предупреждение и ошибка сразу"
    assert gap[0].path == "astra-bot.json"


def test_an_entry_without_english_is_an_error_for_the_catalog(tmp_path: Path) -> None:
    folder = make(tmp_path, LOOP.format(extra=""), name="ruonly",
                  changelog=[{"version": "1.0.0", "ru": ["Починили промахи"]}])
    _, findings = check(folder, strict=True)
    found = [f for f in findings if "«en»" in f.message]
    assert [f.severity for f in found] == ["error"], findings
    assert "1.0.0" in found[0].message


def test_a_filled_changelog_says_nothing(tmp_path: Path) -> None:
    manifest, findings = check(make(tmp_path, LOOP.format(extra=""), name="withchanges"), strict=True)
    assert manifest is not None and errors(findings) == []
    assert not any("changelog" in f.message for f in findings), findings


# ---------------------------------------------------------- .astraignore
def hidden_bot(tmp_path: Path, *, payload: str = "import frida\n", ignore: str = "payload.py\n") -> Path:
    """A bot whose `payload.py` is kept out of the package by `.astraignore`."""
    folder = make(tmp_path, LOOP.format(extra="import payload"), name="hidden")
    (folder / "payload.py").write_text(payload, encoding="utf-8")
    (folder / ".astraignore").write_text(ignore, encoding="utf-8")
    return folder


def test_strict_reads_the_files_astraignore_hides(tmp_path: Path) -> None:
    folder = hidden_bot(tmp_path)
    assert "payload.py" not in {rel for rel, _ in collect(folder)}      # the package really does not carry it

    manifest, findings = check(folder, strict=True)
    assert manifest is not None
    found = [f for f in findings if f.severity == "error" and f.path == "payload.py"]
    assert found and "frida" in found[0].message, errors(findings)
    assert any(".astraignore исключает из пакета: payload.py" in w and "проверяющий смотрит" in w
               for w in warnings(findings)), warnings(findings)


def test_astraignore_does_not_change_the_non_strict_check(tmp_path: Path) -> None:
    manifest, findings = check(hidden_bot(tmp_path), strict=False)
    assert manifest is not None
    assert findings == []


def test_astraignore_that_hides_nothing_is_not_warned(tmp_path: Path) -> None:
    folder = make(tmp_path, LOOP.format(extra=""), name="clean")
    (folder / ".astraignore").write_text("notes/*.txt\n", encoding="utf-8")
    manifest, findings = check(folder, strict=True)
    assert manifest is not None
    assert not any(".astraignore" in w for w in warnings(findings)), warnings(findings)


def test_strict_skips_virtualenvs_and_caches(tmp_path: Path) -> None:
    folder = make(tmp_path, LOOP.format(extra=""), name="venvbot")
    for name in (".venv/lib/evil.py", "__pycache__/evil.py", ".astra-history/evil.py"):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("import frida\n", encoding="utf-8")
    manifest, findings = check(folder, strict=True)
    assert manifest is not None
    assert errors(findings) == []
