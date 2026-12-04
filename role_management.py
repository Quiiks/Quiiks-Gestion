# =================================================================
# SYSTEME UNIFIE DE GESTION DES ROLES
# =================================================================
# /role give and /role remove commands, with a more modern interface
# =================================================================

import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime

from i18n import get_language, t

class RoleManagement(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # groupe de commandes role
    role_group = app_commands.Group(name="role", description="🎭 Role management")

    @role_group.command(name="give", description="➕ Give a role to a member")
    @app_commands.describe(
        member="Member to give the role to",
        role="Role to give",
        reason="Reason for the assignment"
    )
    async def give_role(
        self,
        interaction: discord.Interaction,
        member: discord.Member,
        role: discord.Role,
        reason: str = None
    ):
        """Give a role to a member"""
        L = get_language(interaction)
        if reason is None:
            reason = t(L, "moderation_advanced.001")

        # permission check
        if not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message(
                t(L, "role_management.014"),
                ephemeral=True
            )
            return

        # checks de securite
        if role.position >= interaction.guild.me.top_role.position:
            await interaction.response.send_message(
                t(L, "role_management.015", v0=role.mention),
                ephemeral=True
            )
            return

        if role.position >= interaction.user.top_role.position and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                t(L, "role_management.016", v0=role.mention),
                ephemeral=True
            )
            return

        if role.managed:
            await interaction.response.send_message(
                t(L, "role_management.017", v0=role.mention),
                ephemeral=True
            )
            return

        if role in member.roles:
            await interaction.response.send_message(
                t(L, "role_management.018", v0=member.mention, v1=role.mention),
                ephemeral=True
            )
            return

        try:
            await member.add_roles(role, reason=t(L, "role_management.033", v0=interaction.user, v1=reason))

            embed = discord.Embed(
                title=t(L, "role_management.019"),
                description=t(L, "role_management.020", v0=role.mention, v1=member.mention),
                color=role.color if role.color != discord.Color.default() else 0x00ff00
            )

            embed.add_field(name=t(L, "moderation_advanced.033"), value=member.mention, inline=True)
            embed.add_field(name=t(L, "massdm.013"), value=role.mention, inline=True)
            embed.add_field(name=t(L, "massdm.024"), value=interaction.user.mention, inline=True)
            embed.add_field(name=t(L, "moderation_advanced.034"), value=reason, inline=False)

            embed.set_thumbnail(url=member.display_avatar.url)

            await interaction.response.send_message(embed=embed)

            # log the action in member_logs
            await self.log_role_change(interaction, member, role, "added", reason)

        except discord.Forbidden:
            await interaction.response.send_message(
                t(L, "role_management.028"),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=str(e)),
                ephemeral=True
            )

    @role_group.command(name="remove", description="➖ Remove a role from a member")
    @app_commands.describe(
        member="Member to remove the role from",
        role="Role to remove",
        reason="Reason for the removal"
    )
    async def remove_role(
        self,
        interaction: discord.Interaction,
        member: discord.Member,
        role: discord.Role,
        reason: str = None
    ):
        """Remove a role from a member"""
        L = get_language(interaction)
        if reason is None:
            reason = t(L, "moderation_advanced.001")

        # check les perms
        if not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message(
                t(L, "role_management.014"),
                ephemeral=True
            )
            return

        # security checks
        if role.position >= interaction.guild.me.top_role.position:
            await interaction.response.send_message(
                t(L, "role_management.015", v0=role.mention),
                ephemeral=True
            )
            return

        if role.position >= interaction.user.top_role.position and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                t(L, "role_management.016", v0=role.mention),
                ephemeral=True
            )
            return

        if role.managed:
            await interaction.response.send_message(
                t(L, "role_management.017", v0=role.mention),
                ephemeral=True
            )
            return

        if role not in member.roles:
            await interaction.response.send_message(
                t(L, "role_management.021", v0=member.mention, v1=role.mention),
                ephemeral=True
            )
            return

        try:
            await member.remove_roles(role, reason=t(L, "role_management.034", v0=interaction.user, v1=reason))

            embed = discord.Embed(
                title=t(L, "role_management.022"),
                description=t(L, "role_management.023", v0=role.mention, v1=member.mention),
                color=0xff0000
            )

            embed.add_field(name=t(L, "moderation_advanced.033"), value=member.mention, inline=True)
            embed.add_field(name=t(L, "massdm.013"), value=role.mention, inline=True)
            embed.add_field(name=t(L, "massdm.024"), value=interaction.user.mention, inline=True)
            embed.add_field(name=t(L, "moderation_advanced.034"), value=reason, inline=False)

            embed.set_thumbnail(url=member.display_avatar.url)

            await interaction.response.send_message(embed=embed)

            # log l'action dans member_logs
            await self.log_role_change(interaction, member, role, "removed", reason)

        except discord.Forbidden:
            await interaction.response.send_message(
                t(L, "role_management.029"),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=str(e)),
                ephemeral=True
            )

    @role_group.command(name="info", description="ℹ️ Information about a role")
    @app_commands.describe(role="Role to show information about")
    async def role_info(
        self,
        interaction: discord.Interaction,
        role: discord.Role
    ):
        """Display a role's information"""
        L = get_language(interaction)

        embed = discord.Embed(
            title=t(L, "role_management.001", v0=role.name),
            color=role.color if role.color != discord.Color.default() else 0x3498db
        )

        embed.add_field(
            name="🆔 ID",
            value=role.id,
            inline=True
        )

        embed.add_field(
            name=t(L, "botconfig.005"),
            value=f"<t:{int(role.created_at.timestamp())}:F>\n<t:{int(role.created_at.timestamp())}:R>",
            inline=True
        )

        embed.add_field(
            name=t(L, "role_management.002"),
            value=len(role.members),
            inline=True
        )

        embed.add_field(
            name=t(L, "role_management.003"),
            value=f"#{role.color.value:06x}" if role.color != discord.Color.default() else t(L, "role_management.024"),
            inline=True
        )

        embed.add_field(
            name=t(L, "role_management.004"),
            value=f"{role.position}/{len(interaction.guild.roles)}",
            inline=True
        )

        embed.add_field(
            name=t(L, "role_management.005"),
            value=t(L, "role_management.006", v0='✅' if role.hoist else '❌', v1='✅' if role.mentionable else '❌', v2='✅' if role.managed else '❌'),
            inline=True
        )

        # important permissions
        perms = []
        if role.permissions.administrator:
            perms.append(t(L, "role_management.007"))
        elif role.permissions.manage_guild:
            perms.append(t(L, "role_management.025"))
        if role.permissions.manage_channels:
            perms.append(t(L, "role_management.008"))
        if role.permissions.manage_roles:
            perms.append(t(L, "role_management.009"))
        if role.permissions.manage_messages:
            perms.append(t(L, "role_management.010"))
        if role.permissions.kick_members:
            perms.append(t(L, "role_management.011"))
        if role.permissions.ban_members:
            perms.append(t(L, "role_management.012"))

        if perms:
            embed.add_field(
                name=t(L, "role_management.026"),
                value="\n".join(perms),
                inline=False
            )

        # quelques membres avec ce role (max 10)
        if role.members:
            members_list = [member.mention for member in role.members[:10]]
            members_text = ", ".join(members_list)
            if len(role.members) > 10:
                members_text += t(L, "role_management.013", v0=len(role.members) - 10)

            embed.add_field(
                name=t(L, "role_management.027"),
                value=members_text,
                inline=False
            )

        await interaction.response.send_message(embed=embed)

    async def log_role_change(self, interaction, member, role, action, reason):
        """Send a log for manual role changes"""
        L = get_language(interaction)
        try:
            logs_cog = self.bot.get_cog("LogsSystem")
            if not logs_cog:
                return

            if action == "added":
                embed = discord.Embed(
                    title=t(L, "role_management.030"),
                    color=0x00ff00,
                    timestamp=datetime.utcnow()
                )
                embed.add_field(name=t(L, "moderation_advanced.033"), value=f"{member.mention} ({member.id})", inline=True)
                embed.add_field(name=t(L, "massdm.013"), value=role.mention, inline=True)
                embed.add_field(name=t(L, "massdm.024"), value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
                embed.add_field(name=t(L, "moderation_advanced.034"), value=reason, inline=False)
                embed.add_field(name=t(L, "role.013"),
                                value=t(L, "role_management.031"), inline=False)

            else:  # role retire
                embed = discord.Embed(
                    title=t(L, "role.015"),
                    color=0xff0000,
                    timestamp=datetime.utcnow()
                )
                embed.add_field(name=t(L, "moderation_advanced.033"), value=f"{member.mention} ({member.id})", inline=True)
                embed.add_field(name=t(L, "massdm.013"), value=role.mention, inline=True)
                embed.add_field(name=t(L, "massdm.024"), value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
                embed.add_field(name=t(L, "moderation_advanced.034"), value=reason, inline=False)
                embed.add_field(name=t(L, "role.013"),
                                value=t(L, "role_management.032"), inline=False)

            embed.set_thumbnail(url=member.display_avatar.url)
            embed.set_footer(text=t(L, "role.004", v0=member.id, v1=role.id))

            await logs_cog.send_log(interaction.guild, "member_logs", embed)

        except Exception as e:
            print(f"Role change log error: {e}")

async def setup(bot):
    await bot.add_cog(RoleManagement(bot))
