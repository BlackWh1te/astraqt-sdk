# Test and verified bots

| | Test | Verified |
|---|---|---|
| How it appears | "Bots → My bots → + Add bot" | from the Astra catalogue, after the review |
| Who can run it | only the person who added it, on this PC | everyone who has access to the bot in the catalogue |
| Licence | a test one, made on your PC, without the Astra server | from the Astra server |
| Devices at the same time | 1 | as many as the bot's terms allow |
| In the app | a "TEST" badge, a warning before the first run | the "Verified by Astra" mark |
| Can be sold | no | yes |

## How many test bots

| Plan | Test bots |
|---|---|
| no subscription | test bots do not run |
| Basic | 1 |
| Plus | 2 |
| Pro | 3 |
| Max | 5 |

A test bot is tied to your account and your PC. On another PC you have to add it again, and it will take up a
place in the limit there. `astra-bot run` does not check the plan: it is a development tool.

## The licence in the code

There is nothing to do: the SDK accepts and checks the licence by itself. Without a valid licence the bot stops
with exit code 2 (`no_licence`). To check that behaviour: `astra-bot run --no-ticket`.

We build the verified build from your sources ourselves. It accepts only the licences of the Astra server, so
it cannot be started as a test bot to get around the terms of the catalogue.
