# Quiiks-Gestion

[![Python](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org)
[![discord.py](https://img.shields.io/badge/discord.py-2.3.2-5865F2)](https://discordpy.readthedocs.io)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

> A Discord bot to run a community server, from moderation to XP levels and tickets.

**English** · [Français](readmeFR.md)

## Highlights

- Moderation with warnings, timeouts, bans, channel locking and a full sanction history
- XP levels from messages and voice, with a leaderboard and reward roles
- Ticket panels with claims, transfers and transcripts
- Logs for each event type, and server protection that restores dangerous changes
- Multi-server: each server keeps its own settings
- Available in English and French

## Overview

Quiiks-Gestion is a Discord bot written in Python with [discord.py](https://discordpy.readthedocs.io). It uses slash commands, and stores each server's configuration as JSON in the `data/` folder. The bot is made of one extension per feature, loaded at startup.

The full command list is in the [command reference](docs/commands.md).

### Author

Made by [Quiiks](https://github.com/Quiiks).

## Usage

Once the bot is on your server, the first commands to run are:

```text
/language              set the server language
/logs                  choose where each type of log is sent
/ticket-manage-setup   create a ticket panel
/levels-enable         turn on XP levels
```

Run `/help` in Discord for the full list.

## Installation

You need Python 3.8 or newer and a Discord application with a bot token. The pinned dependencies do not install on Python 3.13 yet.

```bash
git clone https://github.com/Quiiks/Quiiks-Gestion.git
cd Quiiks-Gestion
pip install -r requirements.txt
cp .env.example .env
python cay.py
```

On Windows, use `Copy-Item .env.example .env` instead of `cp`.

Fill in `.env` before starting the bot:

```env
DISCORD_TOKEN=your_bot_token
MAIN_OWNER_ID=your_discord_user_id
```

Your Discord application needs the **Presence**, **Server Members** and **Message Content** privileged intents, enabled in the Bot tab of the developer portal.

Before using the bot on another server, replace the default voice channel IDs in `tempvc.py` (lines 32 to 39), or configure them with `/tempvc-config`.

## Documentation

- [Command reference](docs/commands.md)
- [Français](readmeFR.md)

## Feedback and Contributing

Found a bug or want a feature? Open an issue on this repository.

Pull requests are welcome. Keep changes focused, and test the affected extension before opening one.

## License

Released under the [MIT License](LICENSE).
