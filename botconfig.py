import discord
from discord.ext import commands
from discord import app_commands
import json
import aiohttp
from discord.ui import View, Button, Modal, TextInput

from i18n import get_language, t
from config import MAIN_OWNER_ID

class BotConfigView(View):
    def __init__(self, cog):
        super().__init__(timeout=300)
        self.cog = cog

    @discord.ui.button(label="📝 Change Name", style=discord.ButtonStyle.primary, emoji="📝")
    async def change_name(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = ChangeNameModal(self.cog, get_language(interaction))
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🖼️ Change Avatar", style=discord.ButtonStyle.secondary, emoji="🖼️")
    async def change_avatar(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = ChangeAvatarModal(self.cog, get_language(interaction))
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="ℹ️ Information", style=discord.ButtonStyle.success, emoji="ℹ️")
    async def bot_info(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = get_language(interaction)
        embed = discord.Embed(
            title=t(L, "botconfig.002"),
            color=0x3498db,
            timestamp=discord.utils.utcnow()
        )

        bot = self.cog.bot

        embed.add_field(
            name=t(L, "botconfig.003"),
            value=bot.user.name,
            inline=True
        )

        embed.add_field(
            name=t(L, "botconfig.004"),
            value=bot.user.id,
            inline=True
        )

        embed.add_field(
            name=t(L, "botconfig.005"),
            value=f"<t:{int(bot.user.created_at.timestamp())}:F>",
            inline=True
        )

        embed.add_field(
            name=t(L, "botconfig.006"),
            value=len(bot.guilds),
            inline=True
        )

        embed.add_field(
            name=t(L, "botconfig.007"),
            value=len(bot.users),
            inline=True
        )

        embed.add_field(
            name=t(L, "botconfig.008"),
            value=f"{round(bot.latency * 1000, 2)}ms",
            inline=True
        )

        if bot.user.avatar:
            embed.set_thumbnail(url=bot.user.avatar.url)

        embed.set_footer(text=t(L, "botconfig.009"))

        await interaction.response.send_message(embed=embed, ephemeral=True)

class ChangeNameModal(Modal):
    def __init__(self, cog, lang="en"):
        super().__init__(title=t(lang, "botconfig.010"))
        self.cog = cog
        self.lang = lang

        self.name = TextInput(
            label=t(lang, "botconfig.011"),
            placeholder=t(lang, "botconfig.012"),
            required=True,
            max_length=32
        )
        self.add_item(self.name)

    async def on_submit(self, interaction: discord.Interaction):
        if not await self.cog.owner_check(interaction):
            return

        await interaction.response.defer(ephemeral=True)

        try:
            await self.cog.bot.user.edit(username=self.name.value)
            embed = discord.Embed(
                title=t(self.lang, "botconfig.024"),
                description=t(self.lang, "botconfig.025", v0=self.name.value),
                color=discord.Color.green()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
        except discord.HTTPException as e:
            embed = discord.Embed(
                title=t(self.lang, "botconfig.030"),
                description=t(self.lang, "botconfig.032", v0=str(e)),
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

class ChangeAvatarModal(Modal):
    def __init__(self, cog, lang="en"):
        super().__init__(title=t(lang, "botconfig.013"))
        self.cog = cog
        self.lang = lang

        self.image_url = TextInput(
            label=t(lang, "botconfig.014"),
            placeholder="https://example.com/image.png",
            required=True,
            max_length=500
        )
        self.add_item(self.image_url)

    async def on_submit(self, interaction: discord.Interaction):
        if not await self.cog.owner_check(interaction):
            return

        await interaction.response.defer(ephemeral=True)

        try:
            progress_embed = discord.Embed(
                title=t(self.lang, "botconfig.026"),
                description=t(self.lang, "botconfig.027"),
                color=discord.Color.orange()
            )
            await interaction.followup.send(embed=progress_embed, ephemeral=True)

            async with aiohttp.ClientSession() as session:
                async with session.get(self.image_url.value) as resp:
                    if resp.status != 200:
                        raise discord.HTTPException(resp, 'Image not found')
                    image_data = await resp.read()

            progress_embed.description = t(self.lang, "botconfig.001")
            await interaction.edit_original_response(embed=progress_embed)

            await self.cog.bot.user.edit(avatar=image_data)

            embed = discord.Embed(
                title=t(self.lang, "botconfig.028"),
                description=t(self.lang, "botconfig.029"),
                color=discord.Color.green()
            )
            embed.set_thumbnail(url=self.image_url.value)
            await interaction.edit_original_response(embed=embed)

        except Exception as e:
            embed = discord.Embed(
                title=t(self.lang, "botconfig.030"),
                description=t(self.lang, "botconfig.033", v0=str(e)),
                color=discord.Color.red()
            )
            await interaction.edit_original_response(embed=embed)

class BotConfig(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = 'data/bot_owners.json'

    async def is_owner(self, user_id: int) -> bool:
        """Check whether the user is a bot owner."""
        if user_id == MAIN_OWNER_ID:
            return True

        try:
            with open(self.config_file, 'r') as f:
                data = json.load(f)
                principal_owners = data.get('principal_owners', [])
                owners = data.get('owners', [])
                return user_id in principal_owners or user_id in owners
        except:
            return False

    async def owner_check(self, interaction: discord.Interaction) -> bool:
        """Check whether the user is an owner and send an error if not."""
        if not await self.is_owner(interaction.user.id):
            embed = discord.Embed(
                title=t(interaction, "botconfig.030"),
                description=t(interaction, "botconfig.031"),
                color=discord.Color.red()
            )
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)
            return False
        return True

    @app_commands.command(name="botconfig", description="🔧 Bot configuration (Name, Avatar, Info)")
    async def botconfig(self, interaction: discord.Interaction):
        """Bot configuration panel"""
        if not await self.owner_check(interaction):
            return

        embed = discord.Embed(
            title=t(interaction, "botconfig.015"),
            description=t(interaction, "botconfig.016"),
            color=0x3498db,
            timestamp=discord.utils.utcnow()
        )

        embed.add_field(
            name=t(interaction, "botconfig.017"),
            value=t(interaction, "botconfig.018", v0=self.bot.user.name),
            inline=True
        )

        embed.add_field(
            name=t(interaction, "botconfig.019"),
            value=t(interaction, "botconfig.020"),
            inline=True
        )

        embed.add_field(
            name=t(interaction, "botconfig.021"),
            value=t(interaction, "botconfig.022"),
            inline=True
        )

        if self.bot.user.avatar:
            embed.set_thumbnail(url=self.bot.user.avatar.url)

        embed.set_footer(text=t(interaction, "botconfig.023"))

        view = BotConfigView(self)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

async def setup(bot):
    await bot.add_cog(BotConfig(bot))
