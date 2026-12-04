# =================================================================
# COMMANDES UTILITAIRES EN PLUS
# =================================================================
# Kick, mute et autres commandes utiles
# =================================================================

import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime, timedelta
import json
import os

# sanctions system import
SANCTIONS_FILE = os.path.join("data", "sanctions.json")

def load_sanctions():
    """Load sanctions from the JSON file"""
    try:
        if os.path.exists(SANCTIONS_FILE):
            with open(SANCTIONS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_sanctions(sanctions_data):
    """Save sanctions to the JSON file"""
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

class UtilityCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="kick", description="👢 Kick a member from the server")
    @app_commands.describe(
        member="Member to kick",
        reason="Kick reason"
    )
    async def kick_member(
        self,
        interaction: discord.Interaction,
        member: discord.Member,
        reason: str = "No reason specified"
    ):
        """Kick a member from the server"""
        
        # check les perms
        if not interaction.user.guild_permissions.kick_members:
            await interaction.response.send_message(
                "❌ You need the Kick Members permission to use this command.",
                ephemeral=True
            )
            return
        
        # safety checks
        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                "❌ You cannot kick this member because their role is higher than or equal to yours.",
                ephemeral=True
            )
            return
        
        if member.top_role >= interaction.guild.me.top_role:
            await interaction.response.send_message(
                "❌ I cannot kick this member because their role is higher than or equal to mine.",
                ephemeral=True
            )
            return
        
        if member == interaction.guild.owner:
            await interaction.response.send_message(
                "❌ You cannot kick the server owner.",
                ephemeral=True
            )
            return
        
        try:
            # essaie d'envoyer un DM
            try:
                dm_embed = discord.Embed(
                    title="👢 You have been kicked",
                    description=f"**Server:** {interaction.guild.name}\n"
                               f"**Reason:** {reason}\n"
                               f"**Moderator:** {interaction.user}",
                    color=0xffa500
                )
                await member.send(embed=dm_embed)
            except:
                pass  # unable to send the DM
            
            # kick
            await member.kick(reason=f"Kick par {interaction.user} - {reason}")
            
            # success embed
            embed = discord.Embed(
                title="✅ Member kicked",
                description=f"**{member}** has been kicked from the server.",
                color=0x00ff00
            )
            
            embed.add_field(name="Moderator", value=interaction.user.mention, inline=True)
            embed.add_field(name="Reason", value=reason, inline=True)
            embed.set_thumbnail(url=member.display_avatar.url)
            
            await interaction.response.send_message(embed=embed)
            
            # ajoute a l'historique des sanctions
            add_sanction(
                interaction.guild.id,
                member.id,
                "Kick",
                reason,
                interaction.user.id,
                str(interaction.user)
            )
            
            # log the action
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
                "❌ I do not have the required permissions to kick this member.",
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"❌ An error occurred: {str(e)}",
                ephemeral=True
            )

    @app_commands.command(name="nick", description="✏️ Change a member's nickname")
    @app_commands.describe(
        member="Member whose nickname to change",
        nickname="New nickname (empty to reset)"
    )
    async def change_nickname(
        self,
        interaction: discord.Interaction,
        member: discord.Member,
        nickname: str = None
    ):
        """Change a member's nickname"""
        
        # check les perms
        if not interaction.user.guild_permissions.manage_nicknames:
            await interaction.response.send_message(
                "❌ You need the Manage Nicknames permission to use this command.",
                ephemeral=True
            )
            return
        
        # safety checks
        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                "❌ You cannot change this member's nickname because their role is higher than or equal to yours.",
                ephemeral=True
            )
            return
        
        if member.top_role >= interaction.guild.me.top_role:
            await interaction.response.send_message(
                "❌ I cannot change this member's nickname because their role is higher than or equal to mine.",
                ephemeral=True
            )
            return
        
        try:
            old_nick = member.display_name
            await member.edit(nickname=nickname)
            
            # embed de succes
            embed = discord.Embed(
                title="✅ Nickname changed",
                color=0x00ff00
            )
            
            embed.add_field(name="Member", value=member.mention, inline=True)
            embed.add_field(name="Old nickname", value=old_nick, inline=True)
            embed.add_field(name="New nickname", value=nickname or member.name, inline=True)
            embed.add_field(name="Moderator", value=interaction.user.mention, inline=True)
            
            await interaction.response.send_message(embed=embed)
            
            # log the action
            if hasattr(self.bot, 'log_bot_action'):
                await self.bot.log_bot_action(
                    interaction.guild,
                    interaction.user,
                    "Nickname Change",
                    member,
                    f"{old_nick} → {nickname or member.name}"
                )
                
        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ I do not have the required permissions to change this nickname.",
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"❌ An error occurred: {str(e)}",
                ephemeral=True
            )

    @app_commands.command(name="userinfo", description="👤 Detailed member information")
    @app_commands.describe(user="Member to display information for")
    async def user_info(
        self,
        interaction: discord.Interaction,
        user: discord.Member = None
    ):
        """Display detailed member information"""
        
        target_user = user or interaction.user
        
        embed = discord.Embed(
            title=f"👤 Information for {target_user.display_name}",
            color=target_user.color if target_user.color != discord.Color.default() else 0x3498db
        )
        
        embed.set_thumbnail(url=target_user.display_avatar.url)
        
        # infos de base
        embed.add_field(
            name="🆔 ID",
            value=target_user.id,
            inline=True
        )
        
        embed.add_field(
            name="📅 Account created on",
            value=f"<t:{int(target_user.created_at.timestamp())}:F>\n<t:{int(target_user.created_at.timestamp())}:R>",
            inline=True
        )
        
        embed.add_field(
            name="📥 Joined the server on",
            value=f"<t:{int(target_user.joined_at.timestamp())}:F>\n<t:{int(target_user.joined_at.timestamp())}:R>",
            inline=True
        )
        
        # status and activity
        status_emoji = {
            discord.Status.online: "🟢",
            discord.Status.idle: "🟡", 
            discord.Status.dnd: "🔴",
            discord.Status.offline: "⚫"
        }
        
        embed.add_field(
            name="📶 Status",
            value=f"{status_emoji.get(target_user.status, '❓')} {target_user.status.name.title()}",
            inline=True
        )
        
        # activite
        if target_user.activities:
            activity = target_user.activities[0]
            activity_text = f"{activity.type.name.title()}: {activity.name}"
            embed.add_field(
                name="🎮 Activity",
                value=activity_text,
                inline=True
            )
        else:
            embed.add_field(
                name="🎮 Activity",
                value="None",
                inline=True
            )
        
        # nickname
        embed.add_field(
            name="✏️ Nickname",
            value=target_user.nick or "None",
            inline=True
        )
        
        # roles (limite aux 10 premiers pour eviter le spam)
        roles = [role.mention for role in target_user.roles[1:]]  # exclude @everyone
        if roles:
            roles_text = ", ".join(roles[:10])
            if len(roles) > 10:
                roles_text += f"... and {len(roles) - 10} more"
        else:
            roles_text = "No roles"
        
        embed.add_field(
            name=f"🎭 Roles ({len(roles)})",
            value=roles_text,
            inline=False
        )
        
        # permissions importantes
        perms = []
        if target_user.guild_permissions.administrator:
            perms.append("👑 Administrator")
        elif target_user.guild_permissions.manage_guild:
            perms.append("🛠️ Manage server")
        if target_user.guild_permissions.manage_channels:
            perms.append("📝 Manage channels")
        if target_user.guild_permissions.manage_roles:
            perms.append("🎭 Manage roles")
        if target_user.guild_permissions.manage_messages:
            perms.append("🗑️ Manage messages")
        if target_user.guild_permissions.kick_members:
            perms.append("👢 Kick members")
        if target_user.guild_permissions.ban_members:
            perms.append("🔨 Ban members")
        
        if perms:
            embed.add_field(
                name="🔑 Important permissions",
                value="\n".join(perms),
                inline=True
            )
        
        # server boost
        if target_user.premium_since:
            embed.add_field(
                name="💎 Server boost",
                value=f"Since <t:{int(target_user.premium_since.timestamp())}:F>",
                inline=True
            )
        
        embed.set_footer(text=f"Information requested by {interaction.user}")
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="banner", description="🖼️ Show a user's banner")
    @app_commands.describe(user="User whose banner to display")
    async def show_banner(
        self,
        interaction: discord.Interaction,
        user: discord.User = None
    ):
        """Display a user's banner"""
        
        target_user = user or interaction.user
        
        # fetch le user complet pour avoir la banniere
        try:
            full_user = await self.bot.fetch_user(target_user.id)
        except:
            full_user = target_user
        
        embed = discord.Embed(
            title=f"🖼️ Banner for {target_user.display_name}",
            color=0x3498db
        )
        
        if full_user.banner:
            embed.set_image(url=full_user.banner.url)
            embed.add_field(
                name="🔗 Links",
                value=f"[PNG]({full_user.banner.replace(format='png').url}) | "
                      f"[JPG]({full_user.banner.replace(format='jpg').url}) | "
                      f"[WEBP]({full_user.banner.replace(format='webp').url})" +
                      (f" | [GIF]({full_user.banner.replace(format='gif').url})" if full_user.banner.is_animated() else ""),
                inline=False
            )
        else:
            embed.description = "❌ This user does not have a custom banner."
            embed.set_thumbnail(url=target_user.display_avatar.url)
        
        embed.set_footer(text=f"ID: {target_user.id}")
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="membercount", description="👥 Server member count")
    async def member_count(self, interaction: discord.Interaction):
        """Display server member statistics"""
        
        guild = interaction.guild
        
        # calculate statistics
        total_members = guild.member_count
        humans = len([m for m in guild.members if not m.bot])
        bots = len([m for m in guild.members if m.bot])
        
        # statuts en ligne
        online = len([m for m in guild.members if m.status == discord.Status.online and not m.bot])
        idle = len([m for m in guild.members if m.status == discord.Status.idle and not m.bot])
        dnd = len([m for m in guild.members if m.status == discord.Status.dnd and not m.bot])
        offline = len([m for m in guild.members if m.status == discord.Status.offline and not m.bot])
        
        embed = discord.Embed(
            title=f"👥 Members of {guild.name}",
            color=0x3498db,
            timestamp=datetime.utcnow()
        )
        
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)
        
        embed.add_field(
            name="📊 Total",
            value=f"**{total_members}** members",
            inline=True
        )
        
        embed.add_field(
            name="👤 Humans",
            value=f"**{humans}** members",
            inline=True
        )
        
        embed.add_field(
            name="🤖 Bots",
            value=f"**{bots}** bots",
            inline=True
        )
        
        embed.add_field(
            name="🟢 Online",
            value=f"**{online}** members",
            inline=True
        )
        
        embed.add_field(
            name="🟡 Idle",
            value=f"**{idle}** members",
            inline=True
        )
        
        embed.add_field(
            name="🔴 Do not disturb",
            value=f"**{dnd}** members",
            inline=True
        )
        
        embed.add_field(
            name="⚫ Offline",
            value=f"**{offline}** members",
            inline=True
        )
        
        # percentage online
        if humans > 0:
            online_percentage = round((online + idle + dnd) / humans * 100, 1)
            embed.add_field(
                name="📈 Activity",
                value=f"**{online_percentage}%** online",
                inline=True
            )
        
        embed.set_footer(text="Member statistics")
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="avatar", description="🖼️ Show a user's avatar")
    @app_commands.describe(user="User whose avatar to display")
    async def show_avatar(
        self,
        interaction: discord.Interaction,
        user: discord.User = None
    ):
        """Display a user's avatar"""
        
        target_user = user or interaction.user
        
        embed = discord.Embed(
            title=f"🖼️ Avatar for {target_user.display_name}",
            color=0x3498db
        )
        
        # avatar principal
        if target_user.avatar:
            embed.set_image(url=target_user.avatar.url)
            embed.add_field(
                name="🔗 Links",
                value=f"[PNG]({target_user.avatar.replace(format='png').url}) | "
                      f"[JPG]({target_user.avatar.replace(format='jpg').url}) | "
                      f"[WEBP]({target_user.avatar.replace(format='webp').url})" +
                      (f" | [GIF]({target_user.avatar.replace(format='gif').url})" if target_user.avatar.is_animated() else ""),
                inline=False
            )
        else:
            # default avatar
            embed.set_image(url=target_user.default_avatar.url)
            embed.add_field(
                name="ℹ️ Information",
                value="This user is using Discord's default avatar.",
                inline=False
            )
        
        # avatar du serveur (si c'est un membre et qu'il en a un)
        if hasattr(target_user, 'guild_avatar') and target_user.guild_avatar:
            embed.set_thumbnail(url=target_user.guild_avatar.url)
            embed.add_field(
                name="🏠 Server avatar",
                value=f"[View full size]({target_user.guild_avatar.url})",
                inline=True
            )
        
        embed.set_footer(text=f"ID: {target_user.id}")
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="serverinfo", description="ℹ️ Server information")
    async def server_info(self, interaction: discord.Interaction):
        """Display server information"""
        
        guild = interaction.guild
        
        embed = discord.Embed(
            title=f"ℹ️ Information about {guild.name}",
            color=0x3498db,
            timestamp=datetime.utcnow()
        )
        
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)
        
        # basic information
        embed.add_field(
            name="🆔 Server ID",
            value=guild.id,
            inline=True
        )
        
        embed.add_field(
            name="👑 Owner",
            value=guild.owner.mention if guild.owner else "Unknown",
            inline=True
        )
        
        embed.add_field(
            name="📅 Created on",
            value=f"<t:{int(guild.created_at.timestamp())}:F>",
            inline=True
        )
        
        # stats des membres
        total_members = guild.member_count
        humans = len([m for m in guild.members if not m.bot])
        bots = len([m for m in guild.members if m.bot])
        online = len([m for m in guild.members if m.status != discord.Status.offline])
        
        embed.add_field(
            name="👥 Members",
            value=f"**Total:** {total_members}\n**Humans:** {humans}\n**Bots:** {bots}\n**Online:** {online}",
            inline=True
        )
        
        # channels
        text_channels = len(guild.text_channels)
        voice_channels = len(guild.voice_channels)
        categories = len(guild.categories)
        
        embed.add_field(
            name="📝 Channels",
            value=f"**Text:** {text_channels}\n**Voice:** {voice_channels}\n**Categories:** {categories}",
            inline=True
        )
        
        # roles et emojis
        embed.add_field(
            name="🎭 Other",
            value=f"**Roles:** {len(guild.roles)}\n**Emojis:** {len(guild.emojis)}\n**Boosts:** {guild.premium_subscription_count}",
            inline=True
        )
        
        # boost level
        boost_level = guild.premium_tier
        embed.add_field(
            name="💎 Boost level",
            value=f"Level {boost_level} ({guild.premium_subscription_count} boosts)",
            inline=True
        )
        
        # features
        features = []
        if "COMMUNITY" in guild.features:
            features.append("🏘️ Community server")
        if "PARTNERED" in guild.features:
            features.append("🤝 Discord partnered")
        if "VERIFIED" in guild.features:
            features.append("✅ Verified")
        if "VANITY_URL" in guild.features:
            features.append("🔗 Custom URL")
        if "INVITE_SPLASH" in guild.features:
            features.append("🖼️ Invite splash")
        
        if features:
            embed.add_field(
                name="⭐ Features",
                value="\n".join(features),
                inline=False
            )
        
        embed.set_footer(text="Server information")
        
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(UtilityCommands(bot))
