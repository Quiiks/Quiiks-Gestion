import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime

from i18n import tr

class Role(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="addrole", description="Add a role to a member")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def addrole(self, interaction: discord.Interaction, member: discord.Member, role: discord.Role):
        """Add a role to a member."""
        try:
            if role >= interaction.guild.me.top_role:
                await interaction.response.send_message(tr(interaction,
                    en="❌ I cannot add this role because it is higher than my highest role!",
                    fr="❌ Je ne peux pas ajouter ce rôle car il est plus haut que mon rôle le plus élevé !"), ephemeral=True)
                return

            if role >= interaction.user.top_role and interaction.user.id != interaction.guild.owner_id:
                await interaction.response.send_message(tr(interaction,
                    en="❌ You cannot add a role higher than your highest role!",
                    fr="❌ Vous ne pouvez pas ajouter un rôle plus haut que votre rôle le plus élevé !"), ephemeral=True)
                return

            await member.add_roles(role)

            # log the action to member_logs
            await self.log_role_change(interaction, member, role, "added")

            await interaction.response.send_message(tr(interaction,
                en=f"✅ **{role.name}** has been added to **{member.display_name}** by **{interaction.user}**!",
                fr=f"✅ **{role.name}** a été ajouté à **{member.display_name}** par **{interaction.user}** !"), ephemeral=False)
        except discord.Forbidden:
            await interaction.response.send_message(tr(interaction,
                en="❌ I don't have permission to add this role!",
                fr="❌ Je n'ai pas la permission d'ajouter ce rôle !"), ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(tr(interaction,
                en=f"❌ Error: {e}", fr=f"❌ Erreur : {e}"), ephemeral=True)

    @app_commands.command(name="delrole", description="Remove a role from a member")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def delrole(self, interaction: discord.Interaction, member: discord.Member, role: discord.Role):
        """Remove a role from a member."""
        try:
            if role >= interaction.guild.me.top_role:
                await interaction.response.send_message(tr(interaction,
                    en="❌ I cannot remove this role because it is higher than my highest role!",
                    fr="❌ Je ne peux pas retirer ce rôle car il est plus haut que mon rôle le plus élevé !"), ephemeral=True)
                return

            if role >= interaction.user.top_role and interaction.user.id != interaction.guild.owner_id:
                await interaction.response.send_message(tr(interaction,
                    en="❌ You cannot remove a role higher than your highest role!",
                    fr="❌ Vous ne pouvez pas retirer un rôle plus haut que votre rôle le plus élevé !"), ephemeral=True)
                return

            await member.remove_roles(role)

            # on log l'action dans member_logs
            await self.log_role_change(interaction, member, role, "removed")

            await interaction.response.send_message(tr(interaction,
                en=f"✅ **{role.name}** has been removed from **{member.display_name}** by **{interaction.user}**!",
                fr=f"✅ **{role.name}** a été retiré de **{member.display_name}** par **{interaction.user}** !"), ephemeral=False)
        except discord.Forbidden:
            await interaction.response.send_message(tr(interaction,
                en="❌ I don't have permission to remove this role!",
                fr="❌ Je n'ai pas la permission de supprimer ce rôle !"), ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(tr(interaction,
                en=f"❌ Error: {e}", fr=f"❌ Erreur : {e}"), ephemeral=True)

    @addrole.error
    @delrole.error
    async def role_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message(tr(interaction,
                en="❌ You don't have permission to manage roles!",
                fr="❌ Vous n'avez pas la permission de gérer les rôles !"), ephemeral=True)
        else:
            await interaction.response.send_message(tr(interaction,
                en=f"❌ An error occurred: {str(error)}",
                fr=f"❌ Une erreur est survenue : {str(error)}"), ephemeral=True)

    async def log_role_change(self, interaction, member, role, action):
        """Send a log for manual role changes"""
        try:
            logs_cog = self.bot.get_cog("LogsSystem")
            if not logs_cog:
                return

            if action == "added":
                embed = discord.Embed(
                    title=tr(interaction, en="🎭 Role added", fr="🎭 Rôle ajouté"),
                    color=0x00ff00,
                    timestamp=datetime.utcnow()
                )
                embed.add_field(name=tr(interaction, en="👤 Member", fr="👤 Membre"), value=f"{member.mention} ({member.id})", inline=True)
                embed.add_field(name=tr(interaction, en="🎭 Role", fr="🎭 Rôle"), value=role.mention, inline=True)
                embed.add_field(name=tr(interaction, en="👮 Moderator", fr="👮 Modérateur"), value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
                embed.add_field(name=tr(interaction, en="⚡ Action", fr="⚡ Action"),
                                value=tr(interaction, en="Manual role assignment", fr="Attribution manuelle du rôle"), inline=False)

            else:  # role retire
                embed = discord.Embed(
                    title=tr(interaction, en="🎭 Role removed", fr="🎭 Rôle retiré"),
                    color=0xff0000,
                    timestamp=datetime.utcnow()
                )
                embed.add_field(name=tr(interaction, en="👤 Member", fr="👤 Membre"), value=f"{member.mention} ({member.id})", inline=True)
                embed.add_field(name=tr(interaction, en="🎭 Role", fr="🎭 Rôle"), value=role.mention, inline=True)
                embed.add_field(name=tr(interaction, en="👮 Moderator", fr="👮 Modérateur"), value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
                embed.add_field(name=tr(interaction, en="⚡ Action", fr="⚡ Action"),
                                value=tr(interaction, en="Manual role removal", fr="Retrait manuel du rôle"), inline=False)

            embed.set_thumbnail(url=member.display_avatar.url)
            embed.set_footer(text=tr(interaction,
                en=f"Member ID: {member.id} | Role ID: {role.id}",
                fr=f"ID du membre : {member.id} | ID du rôle : {role.id}"))

            await logs_cog.send_log(interaction.guild, "member_logs", embed)

        except Exception as e:
            print(f"Error logging role change: {e}")

async def setup(bot):
    await bot.add_cog(Role(bot))
