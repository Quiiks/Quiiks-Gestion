import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import json
from datetime import datetime

from i18n import get_language, t

class MassDM(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def load_bot_owners(self):
        """Load the list of bot owners"""
        try:
            with open("data/bot_owners.json", "r") as f:
                data = json.load(f)
                return data.get("principal_owners", []) + data.get("owners", [])
        except:
            return []

    def is_bot_owner(self, user_id):
        """Check if the user is a bot owner"""
        owners = self.load_bot_owners()
        return user_id in owners

    @app_commands.command(name="massdm", description="[OWNER ONLY] Send a private message to all members of a role")
    @app_commands.describe(
        role="The role whose members will receive the message",
        message="The message to send privately"
    )
    async def massdm(self, interaction: discord.Interaction, role: discord.Role, message: str):
        """Send a DM to all members with the specified role - OWNER ONLY"""
        L = get_language(interaction)

        # bot owner check
        if not self.is_bot_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "massdm.017"),
                ephemeral=True)
            return

        # check de securite
        if len(message) > 2000:
            await interaction.response.send_message(
                t(L, "massdm.018"),
                ephemeral=True)
            return

        if len(role.members) == 0:
            await interaction.response.send_message(
                t(L, "massdm.019", v0=role.name),
                ephemeral=True)
            return

        # confirmation
        embed_confirm = discord.Embed(
            title=t(L, "massdm.001"),
            description=t(L, "massdm.002", v0=len(role.members), v1=role.name),
            color=0xffa500
        )
        embed_confirm.add_field(name=t(L, "massdm.003"),
                                value=f"```{message[:1000]}{'...' if len(message) > 1000 else ''}```", inline=False)
        embed_confirm.add_field(name=t(L, "clearuser.003"),
                                value=t(L, "massdm.004"), inline=False)

        # boutons de confirmation
        view = ConfirmView(self, role, message, interaction.user, L)

        await interaction.response.send_message(embed=embed_confirm, view=view, ephemeral=True)

    async def send_mass_dm(self, interaction, role, message, user):
        """Function to send the mass DM"""
        L = get_language(interaction)

        # start embed
        embed_start = discord.Embed(
            title=t(L, "massdm.005"),
            description=t(L, "massdm.006", v0=len(role.members), v1=role.name),
            color=0x00ff00
        )

        await interaction.edit_original_response(embed=embed_start, view=None)

        # compteurs
        sent_count = 0
        failed_count = 0
        failed_members = []

        # message embed with server information
        dm_embed = discord.Embed(
            title=t(L, "massdm.007", v0=interaction.guild.name),
            description=message,
            color=0x00aaff,
            timestamp=datetime.utcnow()
        )
        dm_embed.set_thumbnail(url=interaction.guild.icon.url if interaction.guild.icon else None)
        dm_embed.set_footer(
            text=t(L, "massdm.008", v0=user.display_name, v1=interaction.guild.name),
            icon_url=user.display_avatar.url)

        # envoie les DM avec rate limiting
        for member in role.members:
            try:
                if not member.bot:  # avoid sending to bots
                    await member.send(embed=dm_embed)
                    sent_count += 1

                    # delai plus long pour eviter le rate limit et les flags discord
                    await asyncio.sleep(2.5)

            except discord.Forbidden:
                failed_count += 1
                failed_members.append(member.display_name)
            except discord.HTTPException:
                failed_count += 1
                failed_members.append(member.display_name)
            except Exception as e:
                failed_count += 1
                failed_members.append(t(L, "massdm.032", v0=member.display_name))

        # result embed
        if sent_count > 0:
            embed_result = discord.Embed(
                title=t(L, "massdm.020"),
                color=0x00ff00,
                timestamp=datetime.utcnow()
            )
        else:
            embed_result = discord.Embed(
                title=t(L, "massdm.021"),
                color=0xff0000,
                timestamp=datetime.utcnow()
            )

        embed_result.add_field(name=t(L, "massdm.009"),
                               value=t(L, "massdm.010", v0=sent_count), inline=True)
        embed_result.add_field(name=t(L, "massdm.011"),
                               value=t(L, "massdm.012", v0=failed_count), inline=True)
        embed_result.add_field(name=t(L, "massdm.013"), value=role.mention, inline=True)

        if failed_members and len(failed_members) <= 10:
            embed_result.add_field(
                name=t(L, "massdm.022"),
                value="\n".join(failed_members[:10]),
                inline=False
            )
        elif failed_members:
            embed_result.add_field(
                name=t(L, "massdm.022"),
                value=t(L, "massdm.033", v0=len(failed_members)),
                inline=False
            )

        await interaction.edit_original_response(embed=embed_result)

        # log dans les logs du serveur
        await self.log_mass_dm(interaction, role, message, sent_count, failed_count)

    async def log_mass_dm(self, interaction, role, message, sent_count, failed_count):
        """Log the mass DM action"""
        L = get_language(interaction)
        try:
            logs_cog = self.bot.get_cog("LogsSystem")
            if not logs_cog:
                return

            embed = discord.Embed(
                title=t(L, "massdm.023"),
                color=0x00aaff,
                timestamp=datetime.utcnow()
            )
            embed.add_field(name=t(L, "massdm.024"),
                            value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
            embed.add_field(name=t(L, "massdm.025"),
                            value=t(L, "massdm.026", v0=role.mention, v1=len(role.members)), inline=True)
            embed.add_field(name=t(L, "clearuser.015"),
                            value=t(L, "massdm.027", v0=sent_count, v1=failed_count), inline=True)
            embed.add_field(name=t(L, "massdm.003"),
                            value=f"```{message[:1000]}{'...' if len(message) > 1000 else ''}```", inline=False)

            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            embed.set_footer(text=t(L, "massdm.028", v0=interaction.user.id))

            await logs_cog.send_log(interaction.guild, "mod_logs", embed)

        except Exception as e:
            print(f"Error logging mass dm: {e}")

    @massdm.error
    async def massdm_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        L = get_language(interaction)
        if isinstance(error, app_commands.CheckFailure):
            await interaction.response.send_message(
                t(L, "massdm.017"),
                ephemeral=True)
        else:
            await interaction.response.send_message(
                t(L, "massdm.029", v0=str(error)),
                ephemeral=True)


class ConfirmView(discord.ui.View):
    def __init__(self, cog, role, message, user, lang="en"):
        super().__init__(timeout=60.0)
        self.cog = cog
        self.role = role
        self.message = message
        self.user = user
        self.lang = lang
        # button labels are declared with decorators (in English), so translate them here
        labels_fr = {"✅ Confirm": t("fr", "clearuser.007"), "❌ Cancel": t("fr", "annonce.054")}
        if lang == "fr":
            for item in self.children:
                if item.label in labels_fr:
                    item.label = labels_fr[item.label]

    @discord.ui.button(label="✅ Confirm", style=discord.ButtonStyle.green)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.user:
            await interaction.response.send_message(
                t(self.lang, "massdm.030"),
                ephemeral=True)
            return

        # repond direct a l'interaction pour eviter le timeout
        embed_processing = discord.Embed(
            title=t(self.lang, "massdm.005"),
            description=t(self.lang, "massdm.014", v0=len(self.role.members), v1=self.role.name),
            color=0xffa500
        )

        # disable all buttons
        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=embed_processing, view=self)

        # lance le mass DM en background
        await self.cog.send_mass_dm(interaction, self.role, self.message, self.user)

    @discord.ui.button(label="❌ Cancel", style=discord.ButtonStyle.red)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.user:
            await interaction.response.send_message(
                t(self.lang, "massdm.031"),
                ephemeral=True)
            return

        embed = discord.Embed(
            title=t(self.lang, "massdm.015"),
            description=t(self.lang, "massdm.016"),
            color=0xff0000
        )
        await interaction.response.edit_message(embed=embed, view=None)

    async def on_timeout(self):
        # disable all buttons after timeout
        for item in self.children:
            item.disabled = True


async def setup(bot):
    await bot.add_cog(MassDM(bot))
