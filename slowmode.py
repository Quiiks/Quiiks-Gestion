import discord
from discord.ext import commands
from discord import app_commands

from i18n import t

class SlowMode(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # command to set a channel slowmode cooldown
    @app_commands.command(name="slowmode", description="Enable or disable slowmode for a channel.")
    @app_commands.describe(
        time="Cooldown duration for the channel (in seconds)"
    )
    async def slowmode(self, interaction: discord.Interaction, time: int):
        # on check si le user a la perm Manage Channels
        if not interaction.user.guild_permissions.manage_channels:
            return await interaction.response.send_message(
                t(interaction, "slowmode.003"), ephemeral=False)

        # apply slowmode to the current channel
        await interaction.channel.edit(slowmode_delay=time)

        # log l'action
        try:
            await self.bot.log_bot_action(
                interaction.guild,
                interaction.user,
                "slowmode",
                interaction.channel,
                t(interaction, "slowmode.004", v0=time, v1=interaction.channel.name)
            )
        except:
            pass  # do not break command if logging fails

        await interaction.response.send_message(t(interaction, "slowmode.001", v0=time, v1=interaction.channel.mention))

    # commande pour enlever le slowmode du salon
    @app_commands.command(name="removeslowdown", description="Remove slowmode from a channel.")
    async def removecooldown(self, interaction: discord.Interaction):
        # check if the user has Manage Channels permission
        if not interaction.user.guild_permissions.manage_channels:
            return await interaction.response.send_message(
                t(interaction, "slowmode.003"), ephemeral=False)

        # enleve le cooldown du salon actuel
        await interaction.channel.edit(slowmode_delay=0)

        # log action
        try:
            await self.bot.log_bot_action(
                interaction.guild,
                interaction.user,
                "remove_slowmode",
                interaction.channel,
                t(interaction, "slowmode.005", v0=interaction.channel.name)
            )
        except:
            pass  # on fait pas planter si le log rate

        await interaction.response.send_message(t(interaction, "slowmode.002", v0=interaction.channel.mention))

async def setup(bot):
    await bot.add_cog(SlowMode(bot))
