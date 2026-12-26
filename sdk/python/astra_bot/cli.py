"""`astra-bot` command line: create, check, run and pack bots, plus developer tools.

    astra-bot new nick.coin-farm            новый бот из шаблона
    astra-bot check [папка] [--strict]      проверить манифест (и код, как на проверке для каталога)
    astra-bot run [папка] [--device S]      запустить бота на телефоне через ADB, как в Astra Qt
    astra-bot run [папка] --demo            запустить на демо-экране: телефон не нужен
    astra-bot devices                       подключённые устройства
    astra-bot shot [-o file.png]            снимок экрана для шаблонов
    astra-bot crop shot.png X Y W H -o templates/btn.png   вырезать шаблон
    astra-bot screens <снимки> [папка]      найти шаблоны бота на снимках с разных телефонов
    astra-bot run --screen 1080x2400        проверить чужой экран на своём телефоне
    astra-bot screen reset                  вернуть экран, если запуск с --screen оборвался
    astra-bot record --seconds 30           записать кадры для прогонов без телефона
    astra-bot replay recordings/<папка>     прогнать бота по записи (нажатия — в файл)
    astra-bot bench                         скорость снимков экрана
    astra-bot pack [папка]                  собрать .astrabot для заявки на сайте
    astra-bot mcp [--bot папка]             MCP-сервер для нейросетей (Claude Code, Codex, ...)
    astra-bot info                          версия, adb, тестовый ключ
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
from typing import Any

from .bot import SDK_VERSION
from .checks import check as run_checks
from .errors import ManifestError
from .project import TEMPLATES


def _out(text: str = "") -> None:
    print(text, flush=True)


def _parse_sets(pairs: list[str] | None) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for pair in pairs or []:
        if "=" not in pair:
            raise SystemExit(f"--set ждёт ключ=значение, получено {pair!r}")
        key, value = pair.split("=", 1)
        try:
            values[key.strip()] = json.loads(value)
        except ValueError:
            values[key.strip()] = value
    return values


def _adb_backend(args: argparse.Namespace):
    from .devhost.adb import AdbBackend, find_adb, pick_device
    from .devhost.backends import HostError
    adb = find_adb(getattr(args, "adb", None))
    if not adb:
        raise SystemExit("adb не найден: установите Android platform-tools или укажите --adb путь\\к\\adb.exe")
    try:
        serial = pick_device(adb, getattr(args, "device", None))
    except HostError as exc:
        raise SystemExit(exc.message)
    return AdbBackend(adb, serial), adb, serial


def _screen_override(args: argparse.Namespace, backend, serial: str):
    """`--screen WxH`: с согласия разработчика его телефон на время показывает другой размер."""
    from .devhost.host import astra_home
    from .devhost.resize import ScreenOverride, parse_screen
    try:
        w, h, dpi = parse_screen(args.screen)
    except ValueError as exc:
        raise SystemExit(str(exc))
    if not args.yes:
        _out(f"Телефон {serial} на время покажет экран {w}x{h} ({dpi} dpi): у всех программ сменится раскладка, игра может "
             "загрузиться заново. В конце прежний экран вернётся.")
        if input("Продолжить? [y/N] ").strip().lower() not in ("y", "yes", "д", "да"):
            raise SystemExit("Экран не менялся.")
    override = ScreenOverride(backend.shell_out, serial, astra_home())
    override.set(w, h, dpi)
    _out(f"Экран телефона: {w}x{h}, {dpi} dpi.")
    return override


def _screen_back(override) -> None:
    try:
        override.restore()
        _out("Прежний экран телефона возвращён.")
    except Exception as exc:  # noqa: BLE001 - размер экрана важнее вида ошибки
        _out(f"ERROR экран не вернулся: {exc}. Подключите телефон и выполните: astra-bot screen reset")


# ---------------------------------------------------------------------- new
def cmd_new(args: argparse.Namespace) -> int:
    from .project import create as create_bot
    from .mcp_errors import ToolError
    try:
        info = create_bot(name=args.name, bot_id=args.id, author=args.author, game=args.game,
                          template=args.template, folder=args.dir or Path(args.id.lower().split(".")[-1]))
    except ToolError as exc:
        raise SystemExit(f"{exc.message} {exc.hint}".strip())
    target = Path(info["folder"])
    _out(f"Бот создан: {target}")
    _out("Дальше:")
    _out(f"  1. astra-bot shot                      — снимок экрана игры")
    _out(f"  2. astra-bot crop <снимок> X Y W H -o \"{target.name}/templates/button.png\"")
    _out(f"  3. правьте {target.name}/main.py")
    _out(f"  4. astra-bot run \"{target.name}\"")
    return 0


# -------------------------------------------------------------------- check
def cmd_check(args: argparse.Namespace) -> int:
    manifest, findings = run_checks(args.folder, strict=args.strict)
    for f in findings:
        _out(str(f))
    errors = sum(f.severity == "error" for f in findings)
    warns = sum(f.severity == "warn" for f in findings)
    if manifest is not None:
        _out(f"{manifest.id} {manifest.version} «{manifest.name}»: ошибок {errors}, предупреждений {warns}"
             + ("" if args.strict else " (код не проверялся, добавьте --strict)"))
        if manifest.workspace is not None:
            _out(_workspace_line(manifest.workspace))
    return 1 if errors else 0


def _workspace_line(space: Any) -> str:
    """Строка про рабочее место для `astra-bot check`: коллекции, элементы, профили, цели."""
    collections = ", ".join(f"{c.id} ({len(c.items)})" for c in space.collections) or "нет"
    goals = ", ".join(space.series.goals) if space.series is not None else "очереди нет"
    parts = [f"рабочее место {space.version}: коллекции — {collections}",
             f"профили — {', '.join(p.id for p in space.profiles) or 'нет'}",
             f"цели — {goals}"]
    if space.actions:
        parts.append(f"действия — {', '.join(a.id for a in space.actions)}")
    if space.demo:
        parts.append(f"демо-экран — {space.demo}")
    return "; ".join(parts)


# ---------------------------------------------------------------------- run
def _console_host(folder: str, backend, args: argparse.Namespace, adb: tuple[str, str] | None = None):
    from .devhost.host import DevHost
    last_status: list[str] = [""]

    def on_log(level: str, text: str) -> None:
        if level == "debug" and not args.verbose:
            return
        stamp = time.strftime("%H:%M:%S")
        for i, line in enumerate(text.splitlines() or [""]):
            _out(f"{stamp} {level.upper():5} {line}" if i == 0 else f"               {line}")

    def on_status(status: dict[str, Any]) -> None:
        fields = "  ".join(f"{k}={v}" for k, v in (status.get("fields") or {}).items())
        line = f"{status.get('state', '')}  {fields}".strip()
        if line != last_status[0]:
            last_status[0] = line
            _out(f"{time.strftime('%H:%M:%S')} ──── {line}")

    def on_event(event: dict[str, Any]) -> None:
        _out(f"{time.strftime('%H:%M:%S')} EVENT {event.get('kind')}: {event.get('text', '')}")

    try:
        host = DevHost(folder, backend, settings=_parse_sets(args.set), mode=args.mode, on_log=on_log,
                       on_status=on_status, on_event=on_event, issue_tickets=not args.no_ticket, adb=adb,
                       preview_fps=0.0, plan=args.plan, left_min=args.left,
                       goal=getattr(args, "goal", None), series_queue=getattr(args, "queue", None),
                       new_series=bool(getattr(args, "new_series", False)))
    except ManifestError as exc:
        for p in exc.problems:
            _out(f"ERROR astra-bot.json: {p}")
        raise SystemExit(1)
    except ValueError as exc:
        raise SystemExit(str(exc))
    m = host.manifest
    _out(f"Бот {m.id} {m.version} «{m.name}» · устройство: {backend.info().get('model')} ({backend.name})"
         f" · режим: {host.mode or '—'}")
    if m.permissions:
        _out("Разрешения: " + ", ".join(m.permissions) + "  (в Astra Qt пользователь подтвердит их перед запуском)")
    if host.series is not None and m.workspace.series is not None:
        goal = host.series.goal
        _out(f"Рабочее место: серия {host.series.id}"
             f" · цель: {goal['type'] + ':' + str(goal['count']) if goal else 'без цели'}"
             f" · очередь: {', '.join(r['hero'] or '—' for r in host.series.queue) or 'пусто'}")
    _out("Тестовый запуск: лицензия локальная, без сервера Astra. Ctrl+C — остановить.")
    return host


def _series_summary(host) -> None:
    """Чем кончилась серия: эти же числа показывает вкладка «Очередь» в Astra Qt."""
    series = getattr(host, "series", None)
    if series is None or host.manifest.workspace.series is None:   # рабочее место есть, а очереди матчей бот не объявил
        return
    p = series.progress()
    _out(f"Серия {series.id}: матчей {p['matches']} (побед {p['wins']}, поражений {p['losses']}, "
         f"ничьих {p['draws']}, без исхода {p['unknown']}) · трофеи {p['trophies']:+d} · "
         f"{'цель достигнута' if series.state == 'done' else 'серия не закончена'}"
         + (f" · пауза: {series.hold_now()}" if series.hold_now() else ""))


def _run_host(host) -> int:
    host.start()
    try:
        while not host.exited.wait(0.5):
            pass
    except KeyboardInterrupt:
        _out("Останавливаю бота…")
        host.stop("user")
    code = host.exit_code if host.exit_code is not None else 1
    _out(f"Бот завершился: код {code}, причина «{host.stopped_reason}»")
    _series_summary(host)
    return 0 if code == 0 else code


def _demo_backend(folder: str, args: argparse.Namespace):
    """Демо-экран: сценарий берётся из `workspace.demo` манифеста, без него — сетка и касания."""
    from .devhost.demo import DemoBackend, SIZES
    from .manifest import read as read_manifest
    size = tuple(int(v) for v in str(getattr(args, "size", "") or "1600x900").lower().split("x", 1))
    if len(size) != 2 or size not in SIZES:
        raise SystemExit("--size: " + ", ".join(f"{w}x{h}" for w, h in SIZES))
    manifest, _, _ = read_manifest(folder)
    scene = None
    if manifest is not None and manifest.workspace is not None and manifest.workspace.demo:
        scene = Path(folder) / manifest.workspace.demo
    game = manifest.game_packages[0] if manifest is not None and manifest.game_packages else ""
    return DemoBackend(scene, size=size, package=game)


def cmd_run(args: argparse.Namespace) -> int:
    if getattr(args, "screen", None) and (getattr(args, "demo", False) or args.replay):
        raise SystemExit("--screen меняет экран настоящего телефона: с --demo и --replay он не работает"
                         + (", размер демо-экрана — --size" if getattr(args, "demo", False) else ""))
    if getattr(args, "demo", False):
        backend = _demo_backend(args.folder, args)
        return _run_host(_console_host(args.folder, backend, args))
    if args.replay:
        from .devhost.backends import ReplayBackend
        backend = ReplayBackend(args.replay, loop=args.loop)
        host = _console_host(args.folder, backend, args)
        code = _run_host(host)
        _out(f"Действия бота записаны в {backend.actions_file} ({len(backend.actions)} шт.)")
        return code
    backend, adb, serial = _adb_backend(args)
    override = None
    try:
        if getattr(args, "screen", None):
            override = _screen_override(args, backend, serial)
        host = _console_host(args.folder, backend, args, adb=(adb, serial))
        return _run_host(host)
    finally:
        if override is not None:
            _screen_back(override)
        backend.close()


def cmd_replay(args: argparse.Namespace) -> int:
    args.replay = args.recording
    return cmd_run(args)


# ------------------------------------------------------------------- tools
def cmd_devices(args: argparse.Namespace) -> int:
    from .devhost.adb import find_adb, list_devices
    adb = find_adb(args.adb)
    if not adb:
        raise SystemExit("adb не найден: установите Android platform-tools или укажите --adb")
    devices = list_devices(adb)
    if not devices:
        _out("Устройств нет. Включите отладку по USB на телефоне или запустите эмулятор.")
    for d in devices:
        _out(f"{d['serial']:24} {d['state']:12} {d.get('model', '')}")
    _out(f"adb: {adb}")
    return 0


def cmd_shot(args: argparse.Namespace) -> int:
    from .frame import Frame
    backend, _, serial = _adb_backend(args)
    override = None
    try:
        if args.screen:
            override = _screen_override(args, backend, serial)
            input("Откройте нужную страницу игры и нажмите Enter: ")
        t = time.perf_counter()
        frame = Frame(backend.frame())
        ms = (time.perf_counter() - t) * 1000
    finally:
        if override is not None:
            _screen_back(override)
        backend.close()
    out = Path(args.output or f"shots/shot-{time.strftime('%Y%m%d-%H%M%S')}.png")
    frame.save(out)
    _out(f"{out}  {frame.width}x{frame.height}  ({serial}, {ms:.0f} мс)")
    _out("Подсказка: откройте снимок в Paint, наведите мышь на углы кнопки, координаты внизу окна → astra-bot crop")
    return 0


def cmd_crop(args: argparse.Namespace) -> int:
    from . import vision
    from .frame import Frame
    from .screen import parse_anchor, remember_place
    frame = Frame.load(args.image)
    try:
        parse_anchor(args.anchor)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    region = tuple(float(v) if "." in v else int(v) for v in (args.x, args.y, args.w, args.h))
    try:
        piece = frame.crop(region)  # type: ignore[arg-type]
    except ValueError as exc:                # доли и пиксели в одной области (frame.is_norm_region)
        raise SystemExit(str(exc)) from exc
    if piece.width == 0 or piece.height == 0:
        raise SystemExit("пустая область: проверьте X Y W H")
    if all(isinstance(v, int) for v in region) and (piece.width, piece.height) != region[2:]:
        _out(f"Внимание: область выходит за край снимка {frame.width}x{frame.height}, вырезано {piece.width}x{piece.height} "
             f"вместо {region[2]}x{region[3]}. Проверьте X Y W H.")
    out = Path(args.output or f"templates/{Path(args.image).stem}-{piece.width}x{piece.height}.png")
    piece.save(out)
    remember_place(out, frame.size, frame.rect(region), args.anchor)     # type: ignore[arg-type]
    hits = vision.find_all(frame, piece, 0.9, max_results=5)
    _out(f"{out}  {piece.width}x{piece.height}")
    if len(hits) > 1:
        _out(f"Внимание: шаблон похож ещё на {len(hits) - 1} мест(а) на снимке — возьмите область побольше "
             "или ищите в region=(...).")
    _out(f"Базовый размер снимка: {frame.width}x{frame.height} — впишите его в манифест: "
         f"\"screen\": {{\"base_width\": {frame.width}, \"base_height\": {frame.height}}}")
    return 0


def cmd_screens(args: argparse.Namespace) -> int:
    """Все шаблоны бота на снимках с разных телефонов: что найдётся через `self.screen.find`, а что нет."""
    from types import SimpleNamespace
    from . import vision
    from .frame import Frame
    from .manifest import read as read_manifest
    from .screen import Screen, aspect_problem
    folder = Path(args.folder)
    manifest, problems, _ = read_manifest(folder)
    if manifest is None:
        raise SystemExit("astra-bot.json: " + "; ".join(problems))
    kinds = (".png", ".jpg", ".jpeg")
    shots = Path(args.shots)
    images = [shots] if shots.is_file() else sorted(p for p in shots.rglob("*") if p.suffix.lower() in kinds)
    templates = sorted(p for p in (folder / args.templates).rglob("*") if p.suffix.lower() in kinds)
    if not images or not templates:
        raise SystemExit(f"снимков: {len(images)}, шаблонов: {len(templates)} — нужен хотя бы один снимок и один шаблон")
    vision.configure(base_size=(manifest.base_width, manifest.base_height), root=folder)
    missed = 0
    for image in images:
        shot = Frame.load(image)
        device = SimpleNamespace(size=shot.size, frame=lambda shot=shot: shot)
        screen = Screen(device, (manifest.base_width, manifest.base_height), manifest.screen_scale)
        unfit = aspect_problem(shot.size, manifest.aspect)
        _out(f"{image.name}  {shot.width}x{shot.height}" + (f"  — {unfit}" if unfit else ""))
        for path in templates:
            hit = screen.find(path.resolve(), args.threshold, frame=shot)
            if hit is None:
                near = screen.find(path.resolve(), 0.01, frame=shot)
                missed += 1
                _out(f"  нет     {path.stem:24} лучший счёт {near.score if near else 0:.2f}")
            else:
                x, y = screen.to_device(hit)
                _out(f"  найден  {path.stem:24} счёт {hit.score:.2f}  место {x:.3f}, {y:.3f}")
    _out(f"Снимков {len(images)}, шаблонов {len(templates)}, не найдено {missed}. "
         "Шаблон с другой страницы игры и не должен находиться: смотрите на свои.")
    return 0


def cmd_screen(args: argparse.Namespace) -> int:
    from .devhost.host import astra_home
    from .devhost.resize import ScreenOverride
    backend, _, serial = _adb_backend(args)
    try:
        done = ScreenOverride(backend.shell_out, serial, astra_home()).restore()
    finally:
        backend.close()
    _out("Прежний экран телефона возвращён." if done else "Экран этого телефона astra-bot не менял.")
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    from .frame import Frame
    backend, _, serial = _adb_backend(args)
    out = Path(args.output or f"recordings/{time.strftime('%Y%m%d-%H%M%S')}")
    out.mkdir(parents=True, exist_ok=True)
    interval = 1.0 / max(0.1, args.fps)
    deadline = time.monotonic() + args.seconds
    rows = []
    try:
        info = backend.info()
        info["foreground"] = backend.foreground()
        (out / "device.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
        _out(f"Запись {args.seconds} с с {serial} в {out} … Ctrl+C — закончить раньше")
        while time.monotonic() < deadline:
            t = time.monotonic()
            frame = Frame(backend.frame())
            name = f"{len(rows):06d}.png"
            frame.save(out / name)
            rows.append({"file": name, "seq": len(rows), "ts": time.time(), "width": frame.width,
                         "height": frame.height})
            time.sleep(max(0.0, interval - (time.monotonic() - t)))
    except KeyboardInterrupt:
        pass
    finally:
        backend.close()
        with (out / "frames.jsonl").open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    _out(f"Кадров: {len(rows)}. Прогон бота по записи: astra-bot replay \"{out}\" <папка бота>")
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    from .devhost.adb import bench
    backend, _, serial = _adb_backend(args)
    try:
        r = bench(backend, args.count)
    finally:
        backend.close()
    _out(f"{serial}: снимок экрана через ADB — медиана {r['median_ms']:.0f} мс "
         f"(мин {r['min_ms']:.0f}, макс {r['max_ms']:.0f}, кадров {r['frames']})")
    _out("В Astra Qt кадры идут из потока scrcpy: около 1–10 мс на кадр.")
    return 0


def cmd_pack(args: argparse.Namespace) -> int:
    from .package import pack, sha256_file
    manifest, findings = run_checks(args.folder, strict=False)
    errors = [f for f in findings if f.severity == "error"]
    for f in errors:
        _out(str(f))
    if manifest is None or errors:
        return 1
    target = pack(args.folder, args.output)
    _out(f"{target}  {target.stat().st_size / 1024:.0f} КБ  sha256 {sha256_file(target)[:16]}…")
    _out("Перед заявкой: astra-bot check --strict. Заявка: сайт Astra → Разработчикам → Новый бот.")
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    from .mcp import serve
    return serve(adb=args.adb, device=args.device, bot=args.bot)


def cmd_info(args: argparse.Namespace) -> int:
    """Окружение: то же, что инструмент MCP `astra_status`, только в консоли."""
    from .devhost.adb import find_adb
    from .devhost.host import astra_home
    from .licence import TicketSigner
    from .project import scan, workspace
    from .qtlink import discovery_path, read_discovery
    home = astra_home()
    signer = TicketSigner.load_or_create(home / "dev-key.pem")
    _out(f"astra-bot SDK {SDK_VERSION} · Python {sys.version.split()[0]} ({sys.executable})")
    versions = []
    for module in ("numpy", "cv2", "cryptography"):
        try:
            versions.append(f"{module} {getattr(__import__(module), '__version__', 'есть')}")
        except Exception:  # noqa: BLE001 - «нет» тоже ответ
            versions.append(f"{module} нет")
    _out("библиотеки: " + ", ".join(versions))
    _out(f"adb: {find_adb(getattr(args, 'adb', None)) or 'не найден'}")
    qt = read_discovery()
    if qt:
        _out(f"Astra Qt: порт {qt.get('port')}, версия {qt.get('version') or '?'} ({qt.get('file')})")
    else:
        _out(f"Astra Qt: не запущена (файла {discovery_path()} нет) — инструменты работают через ADB")
    space = workspace()
    bots = [b for b in scan([space]) if b["id"]]
    _out(f"папка ботов: {space} — ботов {len(bots)}" + (": " + ", ".join(b["id"] for b in bots) if bots else ""))
    _out(f"папка SDK: {home}")
    _out(f"тестовый ключ (только этот ПК): {signer.public_hex[:16]}…")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="astra-bot", description="Astra Bot Engine SDK",
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument("--version", action="version", version=f"astra-bot {SDK_VERSION}")
    sub = p.add_subparsers(dest="command", required=True)

    def device_args(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--device", "-d", help="serial устройства (astra-bot devices)")
        sp.add_argument("--adb", help="путь к adb.exe")

    sp = sub.add_parser("new", help="новый бот из шаблона")
    sp.add_argument("id")
    sp.add_argument("--dir")
    sp.add_argument("--name")
    sp.add_argument("--author")
    sp.add_argument("--game", help="пакет игры, например com.example.game")
    sp.add_argument("--template", default="basic", choices=sorted(d.name for d in TEMPLATES.iterdir() if d.is_dir())
                    if TEMPLATES.exists() else ["basic"])
    sp.set_defaults(func=cmd_new)

    sp = sub.add_parser("check", help="проверить бота")
    sp.add_argument("folder", nargs="?", default=".")
    sp.add_argument("--strict", action="store_true", help="проверки кода как для каталога")
    sp.set_defaults(func=cmd_check)

    def run_args(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--mode", "-m")
        sp.add_argument("--set", "-s", action="append", metavar="KEY=VALUE", help="настройка (можно несколько)")
        sp.add_argument("--verbose", "-v", action="store_true", help="показывать print() и stderr бота")
        sp.add_argument("--no-ticket", action="store_true", help="не выдавать лицензию (проверить, что бот встанет)")
        sp.add_argument("--plan", choices=("basic", "plus", "pro", "max"), help="проверить бота как на этом тарифе игрока")
        sp.add_argument("--left", type=float, metavar="МИНУТ", help="сколько минут партий осталось (проверить, что бот встанет)")
        sp.add_argument("--loop", action="store_true", help="replay: крутить запись по кругу")
        sp.add_argument("--goal", metavar="ТИП:ЧИСЛО", help="цель серии: matches:10, wins:3, trophies:50, time:30")
        sp.add_argument("--queue", metavar="ГЕРОЙ[:РЕЖИМ],…", help="очередь матчей, например ember:duel,frost")
        sp.add_argument("--new-series", action="store_true", help="начать серию заново (история остаётся)")

    def screen_args(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--screen", metavar="WxH[/dpi]", help="на время показать на телефоне экран другого размера, например 1080x2400")
        sp.add_argument("--yes", "-y", action="store_true", help="не спрашивать согласия на --screen")

    sp = sub.add_parser("run", help="запустить бота")
    sp.add_argument("folder", nargs="?", default=".")
    device_args(sp)
    screen_args(sp)
    run_args(sp)
    sp.add_argument("--replay", help="папка записи вместо телефона")
    sp.add_argument("--demo", action="store_true", help="демо-экран вместо телефона (сценарий из workspace.demo)")
    sp.add_argument("--size", default="1600x900", help="размер демо-экрана: 1600x900, 1600x896 или 1920x1080")
    sp.set_defaults(func=cmd_run)

    sp = sub.add_parser("replay", help="прогнать бота по записи кадров")
    sp.add_argument("recording")
    sp.add_argument("folder", nargs="?", default=".")
    run_args(sp)
    sp.set_defaults(func=cmd_replay, device=None, adb=None)

    sp = sub.add_parser("devices", help="подключённые устройства")
    sp.add_argument("--adb")
    sp.set_defaults(func=cmd_devices)

    sp = sub.add_parser("shot", help="снимок экрана")
    device_args(sp)
    screen_args(sp)
    sp.add_argument("--output", "-o")
    sp.set_defaults(func=cmd_shot)

    sp = sub.add_parser("crop", help="вырезать шаблон из снимка")
    sp.add_argument("image")
    for name in ("x", "y", "w", "h"):
        sp.add_argument(name)
    sp.add_argument("--output", "-o")
    sp.add_argument("--anchor", default="", help="край, за который держится кнопка, для self.screen: \"bottom right\"")
    sp.set_defaults(func=cmd_crop)

    sp = sub.add_parser("screens", help="найти шаблоны бота на снимках с разных телефонов")
    sp.add_argument("shots", help="снимок или папка снимков")
    sp.add_argument("folder", nargs="?", default=".")
    sp.add_argument("--templates", default="templates", help="папка шаблонов внутри бота")
    sp.add_argument("--threshold", type=float, default=0.85)
    sp.set_defaults(func=cmd_screens)

    sp = sub.add_parser("screen", help="вернуть экран телефона после --screen")
    sp.add_argument("action", choices=("reset",))
    device_args(sp)
    sp.set_defaults(func=cmd_screen)

    sp = sub.add_parser("record", help="записать кадры")
    device_args(sp)
    sp.add_argument("--seconds", type=float, default=20)
    sp.add_argument("--fps", type=float, default=2)
    sp.add_argument("--output", "-o")
    sp.set_defaults(func=cmd_record)

    sp = sub.add_parser("bench", help="скорость снимков экрана")
    device_args(sp)
    sp.add_argument("--count", type=int, default=5)
    sp.set_defaults(func=cmd_bench)

    sp = sub.add_parser("pack", help="собрать .astrabot")
    sp.add_argument("folder", nargs="?", default=".")
    sp.add_argument("--output", "-o")
    sp.set_defaults(func=cmd_pack)

    sp = sub.add_parser("mcp", help="MCP-сервер для нейросетей")
    device_args(sp)
    sp.add_argument("--bot", help="папка бота по умолчанию")
    sp.set_defaults(func=cmd_mcp)

    sp = sub.add_parser("info", help="версия и окружение")
    sp.set_defaults(func=cmd_info)
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
