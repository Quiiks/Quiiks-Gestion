import discord
from discord.ext import commands
import discord.app_commands

from i18n import t

# create a slash command
@discord.app_commands.command(name="say", description="Make the bot send a message (admins only)")
async def say(interaction: discord.Interaction, message: str):
    # on check si le user a la permission admin
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(
            t(interaction, "say.001"),
            ephemeral=True)
        return

    # check if message is over the 2000 character limit
    if len(message) > 2000:
        await interaction.response.send_message(
            t(interaction, "say.002"),
            ephemeral=True)
        return

    # si le message existe, on l'envoie
    if message:
        # log action
        try:
            await interaction.client.log_bot_action(
                interaction.guild,
                interaction.user,
                "say",
                interaction.channel,
                t(interaction, "say.004", v0=message[:100], v1='...' if len(message) > 100 else '')
            )
        except:
            pass  # on fait pas planter la commande si le log rate

        await interaction.response.send_message(message)
    else:
        await interaction.response.send_message(
            t(interaction, "say.003"))

# register slash command in the app
async def setup(bot):
    # ajoute la slash command dans l'interface discord
    bot.tree.add_command(say)
