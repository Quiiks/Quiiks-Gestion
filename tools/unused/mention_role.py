# =================================================================
# COMMANDE MENTION ROLE
# =================================================================
# permet de mentionner les roles qui sont pas mentionnables
# =================================================================

import discord
from discord.ext import commands
from discord import app_commands

from i18n import tr

class MentionRole(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="mentionrole", description="🎯 Mention a role")
    @app_commands.describe(
        role="Role to mention",
        message="Message to send with the mention (optional)",
        channel="Channel to send the mention in (optional)"
    )
    async def mention_role(
        self,
        interaction: discord.Interaction,
        role: discord.Role,
        message: str = None,
        channel: discord.TextChannel = None
    ):
        """Mention a role, even if it is not mentionable"""

        # permission check
        if not interaction.user.guild_permissions.mention_everyone:
            await interaction.response.send_message(
                tr(interaction,
                   en="❌ You must have the Mention @everyone permission to use this command.",
                   fr="❌ Vous devez avoir la permission Mentionner @everyone pour utiliser cette commande."),
                ephemeral=True
            )
            return

        target_channel = channel or interaction.channel

        # check les perms du salon cible
        if not target_channel.permissions_for(interaction.guild.me).send_messages:
            await interaction.response.send_message(
                tr(interaction,
                   en=f"❌ I don't have permission to send messages in {target_channel.mention}.",
                   fr=f"❌ Je n'ai pas la permission d'envoyer des messages dans {target_channel.mention}."),
                ephemeral=True
            )
            return

        # check whether the user can write in the target channel
        if not target_channel.permissions_for(interaction.user).send_messages:
            await interaction.response.send_message(
                tr(interaction,
                   en=f"❌ You don't have permission to send messages in {target_channel.mention}.",
                   fr=f"❌ Vous n'avez pas la permission d'envoyer des messages dans {target_channel.mention}."),
                ephemeral=True
            )
            return

        try:
            # sauvegarde l'etat original du role
            was_mentionable = role.mentionable

            # make the role mentionable temporarily if it isn't
            if not was_mentionable:
                await role.edit(mentionable=True, reason=f"Temporary mention by {interaction.user}")

            # construit le message
            content_parts = []

            if message:
                content_parts.append(message)

            content_parts.append(role.mention)

            final_message = "\n".join(content_parts)

            # send the message in the target channel
            sent_message = await target_channel.send(final_message)

            # remet le role dans son etat original
            if not was_mentionable:
                await role.edit(mentionable=False, reason=f"End of temporary mention by {interaction.user}")

            # confirmation embed
            embed = discord.Embed(
                title=tr(interaction, en="✅ Role mentioned", fr="✅ Rôle mentionné"),
                description=tr(interaction,
                               en=f"The role {role.mention} has been mentioned in {target_channel.mention}",
                               fr=f"Le rôle {role.mention} a été mentionné dans {target_channel.mention}"),
                color=role.color if role.color != discord.Color.default() else 0x00ff00
            )

            embed.add_field(name=tr(interaction, en="🎭 Role", fr="🎭 Rôle"), value=role.mention, inline=True)
            embed.add_field(name=tr(interaction, en="📝 Channel", fr="📝 Canal"), value=target_channel.mention, inline=True)
            embed.add_field(name=tr(interaction, en="👤 Author", fr="👤 Auteur"), value=interaction.user.mention, inline=True)

            if message:
                embed.add_field(name=tr(interaction, en="💬 Message", fr="💬 Message"), value=message, inline=False)

            embed.add_field(
                name=tr(interaction, en="🔗 Link to the message", fr="🔗 Lien vers le message"),
                value=tr(interaction,
                         en=f"[Click here]({sent_message.jump_url})",
                         fr=f"[Cliquez ici]({sent_message.jump_url})"),
                inline=False
            )

            await interaction.response.send_message(embed=embed, ephemeral=True)

            # log l'action
            if hasattr(self.bot, 'log_bot_action'):
                await self.bot.log_bot_action(
                    interaction.guild,
                    interaction.user,
                    "Role Mention",
                    role,
                    tr(interaction,
                       en=f"Mentioned in {target_channel.name}" + (f" with message: {message}" if message else ""),
                       fr=f"Mentionné dans {target_channel.name}" + (f" avec message : {message}" if message else ""))
                )

        except discord.Forbidden:
            await interaction.response.send_message(
                tr(interaction,
                   en="❌ I don't have the required permissions to edit this role or send the message.",
                   fr="❌ Je n'ai pas les permissions nécessaires pour modifier ce rôle ou envoyer le message."),
                ephemeral=True
            )
        except Exception as e:
            # make sure the role is restored to its original state in case of an error
            if not was_mentionable and role.mentionable:
                try:
                    await role.edit(mentionable=False, reason="Error during temporary mention")
                except:
                    pass

            await interaction.response.send_message(
                tr(interaction,
                   en=f"❌ An error occurred: {str(e)}",
                   fr=f"❌ Une erreur s'est produite : {str(e)}"),
                ephemeral=True
            )

async def setup(bot):
    await bot.add_cog(MentionRole(bot))
