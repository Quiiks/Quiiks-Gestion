# =================================================================
# COMMANDES DE MODO AVANCEES
# =================================================================
# ban, lock, unlock et autres commandes de modo
# =================================================================

import discord
from discord.ext import commands
from discord import app_commands
import json
import os
from datetime import datetime

from i18n import get_language, t

# import of the sanctions system
SANCTIONS_FILE = os.path.join("data", "sanctions.json")

def load_sanctions():
    """Load the sanctions from the JSON file"""
    try:
        if os.path.exists(SANCTIONS_FILE):
            with open(SANCTIONS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_sanctions(sanctions_data):
    """Save the sanctions to the JSON file"""
    os.makedirs("data", exist_ok=True)
    with open(SANCTIONS_FILE, 'w', encoding='utf-8') as f:
        json.dump(sanctions_data, f, indent=4, ensure_ascii=False)

def add_sanction(guild_id, user_id, sanction_type, reason, moderator_id, moderator_name):
    """Add a sanction to the history"""
    sanctions = load_sanctions()

    guild_str = str(guild_id)
    user_str = str(user_id)

    if guild_str not in sanctions:
        sanctions[guild_str] = {}
    if user_str not in sanctions[guild_str]:
        sanctions[guild_str][user_str] = []

    sanction_data = {
        "type": sanction_type,
        "reason": reason,
        "moderator_id": str(moderator_id),
        "moderator_name": moderator_name,
        "timestamp": datetime.now().isoformat()
    }

    sanctions[guild_str][user_str].append(sanction_data)
    save_sanctions(sanctions)

def _default_reason(L):
    return t(L, "moderation_advanced.001")

class ModerationAdvanced(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="ban", description="🔨 Ban a user from the server")
    @app_commands.describe(
        user="User to ban",
        reason="Reason for the ban",
        delete_messages="Delete messages (0-7 days)"
    )
    async def ban_user(
        self,
        interaction: discord.Interaction,
        user: discord.User,
        reason: str = None,
        delete_messages: int = 0
    ):
        """Ban a user from the server"""
        L = get_language(interaction)
        reason = reason or _default_reason(L)

        # check les perms
        if not interaction.user.guild_permissions.ban_members:
            await interaction.response.send_message(
                t(L, "moderation_advanced.006"),
                ephemeral=True
            )
            return

        # parameter check
        if delete_messages < 0 or delete_messages > 7:
            await interaction.response.send_message(
                t(L, "moderation_advanced.007"),
                ephemeral=True
            )
            return

        # check si le user est deja ban
        try:
            await interaction.guild.fetch_ban(user)
            await interaction.response.send_message(
                t(L, "moderation_advanced.008", v0=user.mention),
                ephemeral=True
            )
            return
        except discord.NotFound:
            pass  # the user is not banned, we can continue

        # si c'est un membre du serv, checks en plus
        if isinstance(user, discord.Member):
            # check the role hierarchy
            if user.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
                await interaction.response.send_message(
                    t(L, "moderation_advanced.027"),
                    ephemeral=True
                )
                return

            if user.top_role >= interaction.guild.me.top_role:
                await interaction.response.send_message(
                    t(L, "moderation_advanced.028"),
                    ephemeral=True
                )
                return

            # on peut pas ban le owner
            if user == interaction.guild.owner:
                await interaction.response.send_message(
                    t(L, "moderation_advanced.029"),
                    ephemeral=True
                )
                return

        # confirmation embed
        embed = discord.Embed(
            title=t(L, "moderation_advanced.002"),
            description=t(L, "moderation_advanced.003", v0=user.mention, v1=user.id, v2=reason, v3=delete_messages),
            color=0xff0000
        )

        embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=t(L, "moderation_advanced.004"))

        # boutons de confirmation
        view = discord.ui.View(timeout=30)

        confirm_button = discord.ui.Button(
            label=t(L, "moderation_advanced.005"),
            style=discord.ButtonStyle.danger
        )

        cancel_button = discord.ui.Button(
            label=t(L, "annonce.054"),
            style=discord.ButtonStyle.secondary
        )

        async def confirm_callback(button_interaction):
            if button_interaction.user != interaction.user:
                await button_interaction.response.send_message(
                    t(L, "moderation_advanced.030"),
                    ephemeral=True
                )
                return

            await button_interaction.response.defer()

            try:
                # attempt to send a dm to the user before the ban
                if isinstance(user, discord.Member):
                    try:
                        dm_embed = discord.Embed(
                            title=t(L, "moderation_advanced.048"),
                            description=t(L, "moderation_advanced.037", v0=interaction.guild.name, v1=reason, v2=interaction.user),
                            color=0xff0000
                        )
                        await user.send(embed=dm_embed)
                    except:
                        pass  # impossible d'envoyer le DM

                # ban
                await interaction.guild.ban(
                    user,
                    reason=f"Ban by {interaction.user} - {reason}",
                    delete_message_days=delete_messages
                )

                # embed de succes - style rouge avec les bonnes infos
                success_embed = discord.Embed(
                    title=t(L, "moderation_advanced.031"),
                    description=t(L, "moderation_advanced.032", v0=user.id),
                    color=0xff0000
                )

                # member and moderator information
                success_embed.add_field(
                    name=t(L, "moderation_advanced.033"),
                    value=f"{user} ({user.id})",
                    inline=True
                )
                success_embed.add_field(
                    name=t(L, "massdm.024"),
                    value=f"{interaction.user} ({interaction.user.id})",
                    inline=True
                )
                success_embed.add_field(name="​", value="​", inline=True)  # ligne vide

                # reason
                success_embed.add_field(
                    name=t(L, "moderation_advanced.034"),
                    value=reason,
                    inline=False
                )

                # footer avec ID et date
                if L == "fr":
                    success_embed.set_footer(text=f"ID du membre : {user.id} • {datetime.now().strftime('%d/%m/%y, %H:%M')}")
                else:
                    success_embed.set_footer(text=t(button_interaction, "moderation_advanced.049", v0=user.id, v1=datetime.now().strftime('%d/%m/%y, %I:%M %p')))

                await interaction.edit_original_response(embed=success_embed, view=None)

                # add to the sanctions history
                add_sanction(
                    interaction.guild.id,
                    user.id,
                    "Ban",
                    reason,
                    interaction.user.id,
                    str(interaction.user)
                )

                # log l'action
                if hasattr(self.bot, 'log_bot_action'):
                    await self.bot.log_bot_action(
                        interaction.guild,
                        interaction.user,
                        "Ban",
                        user,
                        reason
                    )

            except discord.Forbidden:
                error_embed = discord.Embed(
                    title=t(L, "botconfig.030"),
                    description=t(L, "moderation_advanced.046"),
                    color=0xff0000
                )
                await interaction.edit_original_response(embed=error_embed, view=None)
            except Exception as e:
                error_embed = discord.Embed(
                    title=t(L, "botconfig.030"),
                    description=t(L, "moderation_advanced.047", v0=str(e)),
                    color=0xff0000
                )
                await interaction.edit_original_response(embed=error_embed, view=None)

        async def cancel_callback(button_interaction):
            if button_interaction.user != interaction.user:
                await button_interaction.response.send_message(
                    t(L, "moderation_advanced.035"),
                    ephemeral=True
                )
                return

            cancel_embed = discord.Embed(
                title=t(L, "moderation_advanced.009"),
                description=t(L, "moderation_advanced.010"),
                color=0xff0000
            )

            await button_interaction.response.edit_message(embed=cancel_embed, view=None)

        confirm_button.callback = confirm_callback
        cancel_button.callback = cancel_callback

        view.add_item(confirm_button)
        view.add_item(cancel_button)

        await interaction.response.send_message(embed=embed, view=view)

    @app_commands.command(name="kick", description="👢 Kick a member from the server")
    @app_commands.describe(
        member="Member to kick",
        reason="Reason for the kick"
    )
    async def kick_member(
        self,
        interaction: discord.Interaction,
        member: discord.Member,
        reason: str = None
    ):
        """Kick a member from the server"""
        L = get_language(interaction)
        reason = reason or _default_reason(L)

        # permission check
        if not interaction.user.guild_permissions.kick_members:
            await interaction.response.send_message(
                t(L, "moderation_advanced.011"),
                ephemeral=True
            )
            return

        # checks de securite
        if member == interaction.user:
            await interaction.response.send_message(
                t(L, "moderation_advanced.012"), ephemeral=True)
            return

        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                t(L, "moderation_advanced.013"), ephemeral=True)
            return

        if member.top_role >= interaction.guild.me.top_role:
            await interaction.response.send_message(
                t(L, "moderation_advanced.014"), ephemeral=True)
            return

        if member == interaction.guild.owner:
            await interaction.response.send_message(
                t(L, "moderation_advanced.015"),
                ephemeral=True)
            return

        try:
            # send a direct message before the kick
            try:
                dm_embed = discord.Embed(
                    title=t(L, "moderation_advanced.036"),
                    description=t(L, "moderation_advanced.037", v0=interaction.guild.name, v1=reason, v2=interaction.user),
                    color=0xffa500
                )
                await member.send(embed=dm_embed)
            except:
                pass  # ignore si on peut pas envoyer le DM

            # kick the member
            await member.kick(reason=f"Kick by {interaction.user} - {reason}")

            # ajoute a l'historique des sanctions
            add_sanction(
                interaction.guild.id,
                member.id,
                "Kick",
                reason,
                interaction.user.id,
                str(interaction.user)
            )

            # success embed
            embed = discord.Embed(
                title=t(L, "moderation_advanced.016"),
                description=t(L, "moderation_advanced.017", v0=member),
                color=0x00ff00
            )

            embed.add_field(name=t(L, "message_cleanup.009"), value=interaction.user.mention, inline=True)
            embed.add_field(name=t(L, "message_cleanup.010"), value=reason, inline=True)
            embed.set_thumbnail(url=member.display_avatar.url)

            await interaction.response.send_message(embed=embed)

            # log l'action
            if hasattr(self.bot, 'log_bot_action'):
                await self.bot.log_bot_action(
                    interaction.guild,
                    interaction.user,
                    "Kick",
                    member,
                    reason
                )

        except discord.Forbidden:
            await interaction.response.send_message(
                t(L, "moderation_advanced.038"), ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=str(e)), ephemeral=True)

    @app_commands.command(name="unban", description="🔓 Unban a user")
    @app_commands.describe(
        user_id="ID of the user to unban",
        reason="Reason for the unban"
    )
    async def unban_user(
        self,
        interaction: discord.Interaction,
        user_id: str,
        reason: str = None
    ):
        """Unban a user from the server"""
        L = get_language(interaction)
        reason = reason or _default_reason(L)

        # permission check
        if not interaction.user.guild_permissions.ban_members:
            await interaction.response.send_message(
                t(L, "moderation_advanced.006"),
                ephemeral=True
            )
            return

        try:
            user_id_int = int(user_id)
        except ValueError:
            await interaction.response.send_message(
                t(L, "moderation_advanced.039"),
                ephemeral=True
            )
            return

        try:
            # check si le user est ban
            ban_entry = await interaction.guild.fetch_ban(discord.Object(id=user_id_int))
            user = ban_entry.user

            # unban the user
            await interaction.guild.unban(user, reason=f"Unban by {interaction.user} - {reason}")

            # embed de succes
            embed = discord.Embed(
                title=t(L, "moderation_advanced.018"),
                description=t(L, "moderation_advanced.019", v0=user),
                color=0x00ff00
            )

            embed.add_field(name=t(L, "message_cleanup.009"), value=interaction.user.mention, inline=True)
            embed.add_field(name=t(L, "message_cleanup.010"), value=reason, inline=True)
            embed.set_thumbnail(url=user.display_avatar.url)

            await interaction.response.send_message(embed=embed)

            # add to the sanctions history
            add_sanction(
                interaction.guild.id,
                user.id,
                "Unban",
                reason,
                interaction.user.id,
                str(interaction.user)
            )

            # log l'action
            if hasattr(self.bot, 'log_bot_action'):
                await self.bot.log_bot_action(
                    interaction.guild,
                    interaction.user,
                    "Unban",
                    user,
                    reason
                )

        except discord.NotFound:
            await interaction.response.send_message(
                t(L, "moderation_advanced.040"),
                ephemeral=True
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                t(L, "moderation_advanced.041"),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=str(e)),
                ephemeral=True
            )

    @app_commands.command(name="lock", description="🔒 Lock a channel")
    @app_commands.describe(
        channel="Channel to lock (optional)",
        reason="Reason for the lock"
    )
    async def lock_channel(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel = None,
        reason: str = None
    ):
        """Lock a channel to prevent sending messages"""
        L = get_language(interaction)
        reason = reason or _default_reason(L)

        # permission check
        if not interaction.user.guild_permissions.manage_channels:
            await interaction.response.send_message(
                t(L, "moderation_advanced.020"),
                ephemeral=True
            )
            return

        target_channel = channel or interaction.channel

        # check si le salon est deja lock
        overwrites = target_channel.overwrites_for(interaction.guild.default_role)
        if overwrites.send_messages is False:
            await interaction.response.send_message(
                t(L, "moderation_advanced.021", v0=target_channel.mention),
                ephemeral=True
            )
            return

        try:
            # lock the channel
            await target_channel.set_permissions(
                interaction.guild.default_role,
                send_messages=False,
                reason=t(L, "moderation_advanced.050", v0=interaction.user, v1=reason)
            )

            # embed de succes
            embed = discord.Embed(
                title=t(L, "moderation_advanced.022"),
                description=t(L, "moderation_advanced.023", v0=target_channel.mention),
                color=0xff0000
            )

            embed.add_field(name=t(L, "message_cleanup.009"), value=interaction.user.mention, inline=True)
            embed.add_field(name=t(L, "message_cleanup.010"), value=reason, inline=True)

            await interaction.response.send_message(embed=embed)

            # message in the locked channel (if different)
            if target_channel != interaction.channel:
                lock_embed = discord.Embed(
                    title=t(L, "moderation_advanced.022"),
                    description=t(L, "moderation_advanced.042", v0=interaction.user.mention, v1=reason),
                    color=0xff0000
                )
                await target_channel.send(embed=lock_embed)

            # log l'action
            if hasattr(self.bot, 'log_bot_action'):
                await self.bot.log_bot_action(
                    interaction.guild,
                    interaction.user,
                    "Lock Channel",
                    target_channel,
                    reason
                )

        except discord.Forbidden:
            await interaction.response.send_message(
                t(L, "moderation_advanced.043"),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=str(e)),
                ephemeral=True
            )

    @app_commands.command(name="unlock", description="🔓 Unlock a channel")
    @app_commands.describe(
        channel="Channel to unlock (optional)",
        reason="Reason for the unlock"
    )
    async def unlock_channel(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel = None,
        reason: str = None
    ):
        """Unlock a channel to allow sending messages"""
        L = get_language(interaction)
        reason = reason or _default_reason(L)

        # permission check
        if not interaction.user.guild_permissions.manage_channels:
            await interaction.response.send_message(
                t(L, "moderation_advanced.020"),
                ephemeral=True
            )
            return

        target_channel = channel or interaction.channel

        # check si le salon est lock
        overwrites = target_channel.overwrites_for(interaction.guild.default_role)
        if overwrites.send_messages is not False:
            await interaction.response.send_message(
                t(L, "moderation_advanced.024", v0=target_channel.mention),
                ephemeral=True
            )
            return

        try:
            # unlock the channel
            await target_channel.set_permissions(
                interaction.guild.default_role,
                send_messages=None,  # remet la perm par defaut
                reason=t(L, "moderation_advanced.051", v0=interaction.user, v1=reason)
            )

            # success embed
            embed = discord.Embed(
                title=t(L, "moderation_advanced.025"),
                description=t(L, "moderation_advanced.026", v0=target_channel.mention),
                color=0x00ff00
            )

            embed.add_field(name=t(L, "message_cleanup.009"), value=interaction.user.mention, inline=True)
            embed.add_field(name=t(L, "message_cleanup.010"), value=reason, inline=True)

            await interaction.response.send_message(embed=embed)

            # message dans le salon unlock (si different)
            if target_channel != interaction.channel:
                unlock_embed = discord.Embed(
                    title=t(L, "moderation_advanced.025"),
                    description=t(L, "moderation_advanced.044", v0=interaction.user.mention, v1=reason),
                    color=0x00ff00
                )
                await target_channel.send(embed=unlock_embed)

            # log the action
            if hasattr(self.bot, 'log_bot_action'):
                await self.bot.log_bot_action(
                    interaction.guild,
                    interaction.user,
                    "Unlock Channel",
                    target_channel,
                    reason
                )

        except discord.Forbidden:
            await interaction.response.send_message(
                t(L, "moderation_advanced.045"),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=str(e)),
                ephemeral=True
            )

async def setup(bot):
    await bot.add_cog(ModerationAdvanced(bot))
