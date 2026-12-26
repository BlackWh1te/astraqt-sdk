"""Play-time tickets: TicketSigner signs, TicketGuard accepts or refuses (docs/PROTOCOL.md, `licence`)."""
from __future__ import annotations

from pathlib import Path
import time

import pytest

from astra_bot.licence import CLOCK_GRACE_SEC, MAX_WINDOW_SEC, TicketGuard, TicketSigner, digest, product_for

BOT = "test.bot"
RUN = "r-abc123"


@pytest.fixture
def signer() -> TicketSigner:
    return TicketSigner.generate()


def make_guard(signer: TicketSigner, *, bot_id: str = BOT, run_id: str = RUN, kind: str = "test") -> TicketGuard:
    return TicketGuard(bot_id=bot_id, run_id=run_id, kind=kind, keys=[signer.public_hex])


def feed(guard: TicketGuard, ticket: dict[str, str]) -> str | None:
    return guard.update(ticket["payload"], ticket["signature"])


def good_ticket(signer: TicketSigner, **over) -> dict[str, str]:
    args = dict(bot_id=BOT, run_id=RUN, kind="test", account=digest("acc"), hwid=digest("pc"), devices=1)
    args.update(over)
    return signer.ticket(**args)


# ------------------------------------------------------------- accepted
def test_valid_ticket_is_accepted(signer: TicketSigner) -> None:
    guard = make_guard(signer)
    assert feed(guard, good_ticket(signer)) is None
    assert guard.valid() is True
    assert guard.devices == 1
    assert guard.valid_until > time.time()


def test_wait_returns_after_a_ticket(signer: TicketSigner) -> None:
    guard = make_guard(signer)
    assert feed(guard, good_ticket(signer)) is None
    assert guard.wait(0.1) is True


def test_product_for() -> None:
    assert product_for(BOT, "test") == f"devbot:{BOT}"
    assert product_for(BOT, "verified") == f"bot:{BOT}"


# ------------------------------------------------------------- refused
def test_ticket_signed_by_another_key(signer: TicketSigner) -> None:
    other = TicketSigner.generate()
    guard = make_guard(signer)
    problem = feed(guard, good_ticket(other))
    assert problem is not None and "signature" in problem
    assert guard.valid() is False


def test_ticket_for_another_bot(signer: TicketSigner) -> None:
    guard = make_guard(signer)
    problem = feed(guard, good_ticket(signer, bot_id="other.bot"))
    assert problem == "ticket is for another bot"


def test_ticket_with_another_product(signer: TicketSigner) -> None:
    guard = make_guard(signer)
    payload = {"v": 1, "kind": "test", "product": f"bot:{BOT}", "bot": BOT, "run_id": RUN,
               "account": digest("acc"), "hwid": digest("pc"), "devices": 1,
               "issued_at": int(time.time()), "valid_until": int(time.time()) + 300}
    problem = feed(guard, signer.sign(payload))
    assert problem == "ticket is for another bot"


def test_ticket_for_another_run(signer: TicketSigner) -> None:
    guard = make_guard(signer)
    problem = feed(guard, good_ticket(signer, run_id="r-somewhere-else"))
    assert problem == "ticket is for another run"


def test_test_ticket_is_refused_by_a_verified_guard(signer: TicketSigner) -> None:
    guard = make_guard(signer, kind="verified")
    problem = feed(guard, good_ticket(signer))
    assert problem is not None and "'test'" in problem and "'verified'" in problem
    assert guard.valid() is False


def test_window_longer_than_the_maximum(signer: TicketSigner) -> None:
    guard = make_guard(signer)
    problem = feed(guard, good_ticket(signer, window=MAX_WINDOW_SEC + 1))
    assert problem == "ticket window or device count is invalid"


def test_test_ticket_with_two_devices(signer: TicketSigner) -> None:
    guard = make_guard(signer)
    problem = feed(guard, good_ticket(signer, devices=2))
    assert problem == "a test ticket allows exactly one device"


def test_expired_ticket(signer: TicketSigner) -> None:
    guard = make_guard(signer)
    assert feed(guard, good_ticket(signer, now=time.time() - 1000, window=100)) == "ticket has expired"
    assert guard.valid() is False


def test_another_account_or_pc_after_the_first_ticket(signer: TicketSigner) -> None:
    guard = make_guard(signer)
    assert feed(guard, good_ticket(signer, account=digest("acc"), hwid=digest("pc"))) is None
    assert feed(guard, good_ticket(signer, account=digest("other"), hwid=digest("pc"))) \
        == "ticket belongs to another account or PC"
    assert feed(guard, good_ticket(signer, account=digest("acc"), hwid=digest("other-pc"))) \
        == "ticket belongs to another account or PC"


def test_guard_without_keys_refuses_everything(signer: TicketSigner) -> None:
    guard = TicketGuard(bot_id=BOT, run_id=RUN, kind="test", keys=[])
    assert feed(guard, good_ticket(signer)) == "no licence key"


def test_unknown_run_kind() -> None:
    with pytest.raises(ValueError):
        TicketGuard(bot_id=BOT, run_id=RUN, kind="demo", keys=[])


# --------------------------------------------------------------- grace
class Clock:
    def __init__(self) -> None:
        self.t = 5000.0

    def __call__(self) -> float:
        return self.t


def server_guard(signer: TicketSigner, clock: Clock) -> TicketGuard:
    return TicketGuard(bot_id=BOT, run_id=RUN, kind="verified", keys=[signer.public_hex], nonce="mine", clock=clock)


def server_ticket(signer: TicketSigner, at: float, **over) -> dict[str, str]:
    return good_ticket(signer, kind="verified", now=at, **{"nonce": "mine", **over})


def test_a_late_renewal_is_forgiven_for_two_minutes(signer: TicketSigner) -> None:
    clock = Clock()
    guard = server_guard(signer, clock)
    assert guard.valid() is False
    assert feed(guard, server_ticket(signer, 1000, window=300)) is None
    assert CLOCK_GRACE_SEC == 120
    clock.t += 300 + 100
    assert guard.valid() is True
    clock.t += 30
    assert guard.valid() is False


# ----------------------------------------------- tickets cannot be used again
def test_the_clock_of_the_pc_does_not_matter(signer: TicketSigner) -> None:
    """A buyer's PC was two hours ahead and the bot refused a good ticket: the time comes from the server."""
    clock = Clock()
    guard = server_guard(signer, clock)
    assert feed(guard, server_ticket(signer, time.time() - 7200)) is None and guard.valid()
    clock.t += 60
    assert abs(guard.now() - (time.time() - 7200 + 60)) < 5


def test_a_ticket_of_another_start_is_refused(signer: TicketSigner) -> None:
    guard = server_guard(signer, Clock())
    for ticket in (server_ticket(signer, 1000, nonce="yesterday"), server_ticket(signer, 1000, nonce="")):
        assert feed(guard, ticket) == "ticket was not made for this start of the bot"
    assert guard.valid() is False


def test_tickets_kept_for_later_do_not_help(signer: TicketSigner) -> None:
    clock = Clock()
    guard = server_guard(signer, clock)
    kept = [server_ticket(signer, 1000 + n) for n in range(4)]      # four tickets asked for in four seconds
    assert feed(guard, kept[0]) is None
    clock.t += 800
    assert feed(guard, kept[1]) is None                             # still inside the same fifteen minutes
    clock.t += 300
    assert guard.valid() is False
    assert feed(guard, kept[2]) == "ticket has expired" and guard.valid() is False
    fresh = server_guard(signer, clock)
    assert feed(fresh, kept[3]) is None
    assert feed(fresh, kept[0]) == "ticket is older than the last one"


def test_the_ticket_carries_the_plan(signer: TicketSigner) -> None:
    guard = server_guard(signer, Clock())
    assert guard.data == {}
    assert feed(guard, server_ticket(signer, 1000, plan={"id": "pro", "left": 60})) is None
    assert guard.data["plan"] == {"id": "pro", "left": 60}


# -------------------------------------------------------- load_or_create
def test_load_or_create_keeps_the_key(tmp_path: Path) -> None:
    path = tmp_path / "keys" / "dev-key.pem"
    first = TicketSigner.load_or_create(path)
    assert path.is_file()
    second = TicketSigner.load_or_create(path)
    assert first.public_hex == second.public_hex
    assert len(bytes.fromhex(first.public_hex)) == 32
