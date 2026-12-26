"""Build constants. The Astra review build tool rewrites this file before compiling a verified bot.

Source checkouts and test bots always have VERIFIED = False: they accept test tickets signed by the key the host
sends in `hello`. A verified build has VERIFIED = True and accepts only tickets signed by the Astra licence server.
"""

VERIFIED = False

# Ed25519 public keys (hex) of the Astra licence server that may sign `bot:<id>` tickets.
SERVER_TICKET_KEYS: tuple[str, ...] = (
    "198f988b6a95025bef6245d18e2698b8aa8e7a759fdd71436a17d57614068f82",
)

# Bot id the verified build was made for (empty in source checkouts).
BOT_ID = ""
