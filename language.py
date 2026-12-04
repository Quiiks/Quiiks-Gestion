import json
import os
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from i18n import LANGUAGE_NAMES, get_language, set_language, t

from config import MAIN_OWNER_ID

OWNERS_FILE = os.path.join("data", "bot_owners.json")


def is_bot_owner(user_id: int) -> bool:
    """True for the main owner and for owners listed in data/bot_owners.json."""
    if user_id == MAIN_OWNER_ID:
        return True
    try:
        with open(OWNERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return False
    return user_id in data.get("principal_owners", []) or user_id in data.get("owners", [])


class LanguageCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(
        name="language",
        description="🌐 Set the bot language for this server (English / Français)",
    )
    @app_commands.describe(language="Language used by the bot on this server")
    @app_commands.choices(
        language=[
            app_commands.Choice(name="English 🇬🇧", value="en"),
            app_commands.Choice(name="Français 🇫🇷", value="fr"),
        ]
    )
    @app_commands.guild_only()
    async def language(
        self,
        interaction: discord.Interaction,
        language: Optional[app_commands.Choice[str]] = None,
    ):
        if not is_bot_owner(interaction.user.id):
            await interaction.response.send_message(
                t(interaction.guild, "language.004"),
                ephemeral=True,
            )
            return

        if language is not None:
            set_language(interaction.guild, language.value)

        current = get_language(interaction.guild)
        embed = discord.Embed(
            title=t(interaction.guild, "language.002"),
            color=0x3498db,
        )
        embed.add_field(
            name=t(interaction.guild, "language.003"),
            value=LANGUAGE_NAMES[current],
            inline=False,
        )
        if language is not None:
            embed.description = t(interaction.guild, "language.001")
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(LanguageCog(bot))
