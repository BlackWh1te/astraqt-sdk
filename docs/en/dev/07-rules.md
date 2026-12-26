# Rules

These rules are checked when you publish. A test bot is your own code on your own PC, but it is better to
follow the rules from the very beginning: otherwise the bot will not be accepted into the catalogue.

## Not allowed

- Reading or changing the memory of processes, injecting into games and apps (injection, hooks), getting around
  anti-cheats and game protection.
- Giving an unfair advantage over other players in a competitive mode: aimbots, highlighting opponents,
  anti-recoil and the like. A bot that plays the whole game for the user against other people (cards, board games) is
  accepted: its card says that the game may ban the account.
- Making purchases with real money, confirming payments, spending premium currency without the user turning
  that on explicitly.
- Writing to other players on behalf of the user, sending spam.
- Reading passwords, cookies or the user's files outside the bot folder; sending the user's data anywhere
  without them knowing.
- Downloading and running code from the internet, hiding code (obfuscation, encrypted chunks).
- Intercepting the PC keyboard and mouse (the bot has a phone — work with that).

## Required

- Doing only what the description and the README say.
- Taking only the permissions you need; explaining `adb` and `network` in the application.
- Stopping properly: `self.sleep` instead of `time.sleep`, no endless loops without pauses.
- Remembering that automation may break the rules of a particular game. The responsibility for using a bot is
  on the person who uses it, but we do not publish bots that hurt other players.
