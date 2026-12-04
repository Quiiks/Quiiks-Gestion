import discord
from discord.ext import commands
from discord import app_commands
import json
import os
from datetime import datetime, timedelta
import re

from i18n import get_language, t

class Timeout(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def parse_duration(self, duration_str: str):
        """Parse a duration with suffixes (s, m, h, d) and return minutes"""
        # clean the string (trim and lowercase)
        duration_str = duration_str.strip().lower()

        # regex pour matcher les durees avec suffixes
        pattern = r'^(\d+)([smhd])$'
        match = re.match(pattern, duration_str)

        if not match:
            # if no suffix, consider it minutes (legacy behavior)
            try:
                return int(duration_str)
            except ValueError:
                return None

        number = int(match.group(1))
        unit = match.group(2)

        # convertit en minutes
        if unit == 's':  # en secondes
            return number / 60  # convertit en minutes (peut etre a virgule)
        elif unit == 'm':  # en minutes
            return number
        elif unit == 'h':  # heures
            return number * 60
        elif unit == 'd':  # en jours
            return number * 1440  # 24 * 60

        return None

    def format_duration(self, minutes, lang="en"):
        """Format a duration in minutes to a readable text"""
        if minutes < 1:
            seconds = int(minutes * 60)
            if lang == "fr":
                return f"{seconds} seconde{'s' if seconds > 1 else ''}"
            return f"{seconds} second{'s' if seconds > 1 else ''}"
        elif minutes < 60:
            minutes_int = int(minutes)
            return f"{minutes_int} minute{'s' if minutes_int > 1 else ''}"
        elif minutes < 1440:  # moins de 24h
            hours = int(minutes // 60)
            remaining_minutes = int(minutes % 60)
            duration_text = f"{hours}h"
            if remaining_minutes > 0:
                duration_text += f" {remaining_minutes}min"
            return duration_text
        else:  # 24h ou plus
            days = int(minutes // 1440)
            hours = int((minutes % 1440) // 60)
            remaining_minutes = int(minutes % 60)
            if lang == "fr":
                duration_text = f"{days} jour{'s' if days > 1 else ''}"
            else:
                duration_text = f"{days} day{'s' if days > 1 else ''}"
            if hours > 0:
                duration_text += f" {hours}h"
            if remaining_minutes > 0:
                duration_text += f" {remaining_minutes}min"
            return duration_text

    def add_sanction_to_history(self, guild_id: str, user_id: str, sanction_type: str, reason: str, moderator_name: str = None):
        """Add a sanction to the history"""
        sanctions_file = "data/sanctions.json"

        # create the data folder if it doesn't exist
        os.makedirs("data", exist_ok=True)

        # lit ou cree le fichier des sanctions
        try:
            if os.path.exists(sanctions_file):
                with open(sanctions_file, "r", encoding='utf-8') as f:
                    data = json.load(f)
            else:
                data = {}
        except (json.JSONDecodeError, FileNotFoundError):
            data = {}

        # ensure the structure exists
        if not isinstance(data, dict):
            data = {}
        if guild_id not in data:
            data[guild_id] = {}
        if user_id not in data[guild_id]:
            data[guild_id][user_id] = []
        if not isinstance(data[guild_id][user_id], list):
            data[guild_id][user_id] = []

        # cree la nouvelle sanction
        sanction_data = {
            "type": sanction_type,
            "reason": reason,
            "timestamp": datetime.now().isoformat(),
            "moderator_name": moderator_name
        }

        # add the sanction to the list
        data[guild_id][user_id].append(sanction_data)

        # sauvegarde les changements
        try:
            with open(sanctions_file, "w", encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving sanctions: {e}")

    @app_commands.command(name="timeout", description="Put a member in timeout")
    @app_commands.describe(
        member="The member to timeout",
        duration="Duration (ex: 30s, 5m, 2h, 1d or number in minutes)",
        reason="Reason for the timeout"
    )
    async def timeout_member(self, interaction: discord.Interaction, member: discord.Member, duration: str, reason: str = None):
        L = get_language(interaction)
        if reason is None:
            reason = t(L, "moderation_advanced.001")

        # check permissions
        if not interaction.user.guild_permissions.moderate_members:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.001"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # parse la duree
        duration_minutes = self.parse_duration(duration)
        if duration_minutes is None:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.002"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # check duration validity (max 28 days = 40320 minutes)
        if duration_minutes <= 0 or duration_minutes > 40320:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.003"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # check que le user peut timeout ce membre
        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.004"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # check that the bot can timeout this member
        if member.top_role >= interaction.guild.me.top_role:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.005"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # check que le membre est pas le owner du serv
        if member == interaction.guild.owner:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.006"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        try:
            # check that the bot has the permission to moderate members
            if not interaction.guild.me.guild_permissions.moderate_members:
                embed = discord.Embed(
                    title=t(L, "botconfig.030"),
                    description=t(L, "timeout.015"),
                    color=0xff0000
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

            # calcule la duree en secondes
            timeout_duration = duration_minutes * 60

            # apply timeout
            await member.timeout(discord.utils.utcnow() + timedelta(seconds=timeout_duration), reason=reason)

            # ajoute a l'historique des sanctions avec le nom du modo
            self.add_sanction_to_history(
                str(interaction.guild.id),
                str(member.id),
                "Timeout",
                f"{reason} ({t(L, "Giveaway.004")}: {self.format_duration(duration_minutes, L)})",
                interaction.user.display_name
            )

            # log the bot action
            try:
                await interaction.client.log_bot_action(
                    interaction.guild.id,
                    "timeout",
                    interaction.user,
                    member,
                    {
                        "reason": reason,
                        "duration": self.format_duration(duration_minutes, L),
                        "duration_minutes": duration_minutes
                    }
                )
            except:
                pass  # un echec de log fait pas planter la commande

            # format the duration to a readable text
            duration_text = self.format_duration(duration_minutes, L)

            embed = discord.Embed(
                title=t(L, "timeout.007"),
                description=t(L, "timeout.008", v0=member.mention, v1=duration_text),
                color=0xff9500
            )
            embed.add_field(name=t(L, "moderation_advanced.033"), value=f"{member} ({member.id})", inline=True)
            embed.add_field(name=t(L, "massdm.024"), value=f"{interaction.user} ({interaction.user.id})", inline=True)
            embed.add_field(name=t(L, "moderation_advanced.034"), value=reason, inline=False)
            embed.add_field(name=t(L, "timeout.009"), value=duration_text, inline=True)
            embed.set_footer(text=t(L, "timeout.010", v0=member.id))
            embed.timestamp = discord.utils.utcnow()

            await interaction.response.send_message(embed=embed)

        except discord.Forbidden:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.016"),
                color=0xff0000
            )
            # si l'interaction a pas encore ete repondue
            if not interaction.response.is_done():
                await interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await interaction.followup.send(embed=embed, ephemeral=True)
        except discord.HTTPException as e:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "moderation_advanced.047", v0=e),
                color=0xff0000
            )
            # if the interaction has not been responded to yet
            if not interaction.response.is_done():
                await interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="untimeout", description="Remove timeout from a member")
    @app_commands.describe(member="The member to untimeout", reason="Reason for untimeout")
    async def untimeout_member(self, interaction: discord.Interaction, member: discord.Member, reason: str = None):
        L = get_language(interaction)
        if reason is None:
            reason = t(L, "moderation_advanced.001")

        # check les perms
        if not interaction.user.guild_permissions.moderate_members:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.011"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # check if the member is timed out
        if member.timed_out_until is None:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.012"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        try:
            # enleve le timeout - checks preliminaires
            if not interaction.guild.me.guild_permissions.moderate_members:
                embed = discord.Embed(
                    title=t(L, "botconfig.030"),
                    description=t(L, "timeout.017"),
                    color=0xff0000
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

            # remove timeout
            await member.timeout(None, reason=reason)

            embed = discord.Embed(
                title=t(L, "timeout.013"),
                description=t(L, "timeout.014", v0=member.mention),
                color=0x00ff00
            )
            embed.add_field(name=t(L, "moderation_advanced.033"), value=f"{member} ({member.id})", inline=True)
            embed.add_field(name=t(L, "massdm.024"), value=f"{interaction.user} ({interaction.user.id})", inline=True)
            embed.add_field(name=t(L, "moderation_advanced.034"), value=reason, inline=False)
            embed.set_footer(text=t(L, "timeout.010", v0=member.id))
            embed.timestamp = discord.utils.utcnow()

            await interaction.response.send_message(embed=embed)

        except discord.Forbidden:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "timeout.018"),
                color=0xff0000
            )
            # si l'interaction a pas encore ete repondue
            if not interaction.response.is_done():
                await interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await interaction.followup.send(embed=embed, ephemeral=True)
        except discord.HTTPException as e:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "moderation_advanced.047", v0=e),
                color=0xff0000
            )
            # if the interaction hasn't been responded to yet
            if not interaction.response.is_done():
                await interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await interaction.followup.send(embed=embed, ephemeral=True)

async def setup(bot):
    await bot.add_cog(Timeout(bot))
