"""`--screen WxH`: свой телефон на время показывает экран другого размера (`wm size` и `wm density`).

Так разработчик с одним телефоном видит, как игра раскладывает кнопки на чужих экранах. Прежние значения лежат в файле,
пока не вернутся: после обрыва их вернёт следующий запуск с `--screen` или `astra-bot screen reset`.
Меняется только телефон разработчика и только по его команде: Astra Qt и боты игроков этим не пользуются.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Callable

from .backends import HostError

#: частые экраны, на которых стоит проверить бота (портретные размеры), и их обычная плотность
COMMON = {"1440x3120": 600, "1080x2400": 450, "1080x2340": 450, "720x1600": 320, "1080x1920": 480, "720x1280": 320,
          "1600x2560": 320, "1200x1920": 240}
TABLET_DPI = 320
FORBIDDEN = ("Телефон не разрешил изменить размер экрана. В «Параметрах разработчика» включите «Отключить мониторинг разрешений» "
             "(realme, OPPO, OnePlus) или «Отладка по USB (настройки безопасности)» (Xiaomi, Redmi, POCO) и переподключите телефон.")


def parse_screen(text: str) -> tuple[int, int, int]:
    """«1080x2400» или «1080x2400/420» -> (ширина, высота, dpi). Без dpi — как у настоящих устройств такого размера."""
    m = re.fullmatch(r"(\d{3,4})x(\d{3,4})(?:/(\d{2,3}))?", text.strip().lower())
    if not m:
        raise ValueError(f"--screen {text!r}: нужно ШИРИНАxВЫСОТА или ШИРИНАxВЫСОТА/dpi, например {', '.join(list(COMMON)[:3])}")
    w, h = int(m[1]), int(m[2])
    if min(w, h) < 320 or max(w, h) / min(w, h) > 3:
        raise ValueError(f"--screen {text!r}: стороны от 320 пикселей, длинная не больше трёх коротких")
    if m[3]:
        return w, h, int(m[3])
    short, long = sorted((w, h))
    known = COMMON.get(f"{short}x{long}")
    # Планшет — широкий и крупный: с телефонной плотностью Android показал бы на нём телефонную раскладку.
    return w, h, known or (TABLET_DPI if long / short < 1.7 and short >= 1200 else round(short * 160 / 384))


class ScreenOverride:
    """with ScreenOverride(backend.shell_out, serial, folder): внутри телефон показывает другой размер."""

    def __init__(self, shell: Callable[[str], str], serial: str, folder: Path) -> None:
        self.shell, self.serial = shell, serial
        self.file = Path(folder) / f"screen-{re.sub(r'[^A-Za-z0-9._-]', '_', serial)}.json"

    def _wm(self, command: str) -> str:
        try:
            text = self.shell(f"wm {command}")
        except HostError as exc:
            if "SecurityException" in exc.message or "WRITE_SECURE_SETTINGS" in exc.message:
                raise HostError("unsupported", FORBIDDEN) from exc
            raise
        if "SecurityException" in text or "WRITE_SECURE_SETTINGS" in text:
            raise HostError("unsupported", FORBIDDEN)
        return text

    def now(self) -> dict[str, Any]:
        """Что телефон показывает сейчас; own_* — размер, который уже был изменён до нас (или None)."""
        size = dict(re.findall(r"(Physical|Override) size: (\d+x\d+)", self._wm("size")))
        density = dict(re.findall(r"(Physical|Override) density: (\d+)", self._wm("density")))
        if "Physical" not in size:
            raise HostError("unsupported", "телефон не сообщил размер экрана")
        return {"size": size.get("Override", size["Physical"]), "own_size": size.get("Override"),
                "own_density": density.get("Override")}

    def set(self, w: int, h: int, dpi: int) -> None:
        self.restore()                                       # осталось от запуска, который оборвали
        before = self.now()
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps({"serial": self.serial, "size": before["own_size"], "density": before["own_density"]}),
                             encoding="utf-8")
        try:
            self._wm(f"size {w}x{h}")
            self._wm(f"density {dpi}")
            if self.now()["size"] != f"{w}x{h}":
                raise HostError("unsupported", FORBIDDEN)    # некоторые телефоны отказывают молча
        except BaseException:
            self.restore()
            raise

    def restore(self) -> bool:
        """Вернуть прежний экран. True, если было что возвращать."""
        try:
            old = json.loads(self.file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return False
        except (OSError, ValueError):
            old = {}
        problem: Exception | None = None
        for what in ("size", "density"):                     # второе — даже если первое не вышло
            try:
                self._wm(f"{what} {old.get(what) or 'reset'}")
            except Exception as exc:  # noqa: BLE001
                problem = exc
        if problem is not None:
            raise problem                                    # файл остаётся: вернём в следующий раз
        self.file.unlink(missing_ok=True)
        return True
