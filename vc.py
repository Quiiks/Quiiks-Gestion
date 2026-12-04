import discord
from discord.ext import commands
from discord import app_commands

from i18n import t

class VC(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # command to move a member between two voice channels
    @app_commands.command(name="move", description="Move a member from one voice channel to another.")
    @app_commands.describe(
        user="The user to move",
        channel="Destination voice channel"
    )
    async def move(self, interaction: discord.Interaction, user: discord.Member, channel: discord.VoiceChannel):
        # check si le user a la perm de move les membres
        if not interaction.user.guild_permissions.move_members:
            return await interaction.response.send_message(
                t(interaction, "vc.001"), ephemeral=True)

        # check whether the user to move is already in a voice channel
        if user.voice:
            # deplace le user dans le salon vocal voulu
            await user.move_to(channel)

            # log the bot action
            try:
                await interaction.client.log_bot_action(
                    interaction.guild.id,
                    "move",
                    interaction.user,
                    user,
                    {
                        "from_channel": user.voice.channel.name if user.voice and user.voice.channel else t(interaction, "remove_sanctions.040"),
                        "to_channel": channel.name
                    }
                )
            except:
                pass  # on fait pas planter la commande si le log rate

            await interaction.response.send_message(t(interaction, "vc.002", v0=user.mention, v1=channel.mention), ephemeral=True)
        else:
            await interaction.response.send_message(t(interaction, "vc.003", v0=user.mention), ephemeral=True)

    # command to mute/unmute a member
    @app_commands.command(name="vmute", description="Mute or unmute a member (mute/deafen).")
    @app_commands.describe(
        user="The user to mute/unmute",
        action="Action to perform: mute or deafen"
    )
    @app_commands.choices(
        action=[
            app_commands.Choice(name="mute", value="mute"),
            app_commands.Choice(name="deafen", value="deafen")
        ]
    )
    async def vmute(self, interaction: discord.Interaction, user: discord.Member, action: app_commands.Choice[str]):
        # check si le user a la perm de mute les membres
        if not interaction.user.guild_permissions.mute_members:
            return await interaction.response.send_message(
                t(interaction, "vc.004"), ephemeral=True)

        # check whether the member is already muted or deafened
        if action.value == "mute":
            if user.voice.mute:
                await user.edit(mute=False)  # unmute si deja mute
                await interaction.response.send_message(t(interaction, "vc.009", v0=user.mention), ephemeral=True)
            else:
                await user.edit(mute=True)  # mute the member
                await interaction.response.send_message(t(interaction, "vc.010", v0=user.mention), ephemeral=True)
        elif action.value == "deafen":
            if user.voice.deaf:
                await user.edit(deafen=False)  # undeafen si deja deafen
                await interaction.response.send_message(t(interaction, "vc.011", v0=user.mention), ephemeral=True)
            else:
                await user.edit(deafen=True)  # deafen the member
                await interaction.response.send_message(t(interaction, "vc.012", v0=user.mention), ephemeral=True)

    # commande pour move tous les membres dans un salon vocal precis
    @app_commands.command(name="moveall", description="Move all members currently in voice to a specified channel.")
    @app_commands.describe(
        channel="Destination voice channel"
    )
    async def moveall(self, interaction: discord.Interaction, channel: discord.VoiceChannel):
        # check whether the user has permission to move members
        if not interaction.user.guild_permissions.move_members:
            return await interaction.response.send_message(
                t(interaction, "vc.001"), ephemeral=True)

        # recupere tous les membres actuellement dans un salon vocal
        moved_members = []
        for member in interaction.guild.members:
            if member.voice:
                # move the member to the specified voice channel
                await member.move_to(channel)
                moved_members.append(member)

        if moved_members:
            # log l'action du bot
            try:
                await interaction.client.log_bot_action(
                    interaction.guild.id,
                    "moveall",
                    interaction.user,
                    None,  # no specific target
                    {
                        "to_channel": channel.name,
                        "moved_count": len(moved_members),
                        "moved_members": [f"{m.name}#{m.discriminator}" for m in moved_members[:10]]  # limite a 10 noms
                    }
                )
            except:
                pass  # do not break the command if logging fails

            names = ", ".join([user.mention for user in moved_members])
            await interaction.response.send_message(t(interaction, "vc.005", v0=names, v1=channel.mention), ephemeral=True)
        else:
            await interaction.response.send_message(t(interaction, "vc.006"), ephemeral=True)

    # commande pour kick un membre d'un salon vocal
    @app_commands.command(name="vkick", description="Kick a member from a voice channel.")
    @app_commands.describe(
        user="The user to kick from the voice channel"
    )
    async def vkick(self, interaction: discord.Interaction, user: discord.Member):
        # check whether the user has permission to kick members
        if not interaction.user.guild_permissions.kick_members:
            return await interaction.response.send_message(
                t(interaction, "vc.007"), ephemeral=True)

        # check si le user est dans un salon vocal
        if user.voice:
            # remove the member from the voice channel
            await user.move_to(None)  # sort le user du salon vocal (kick)
            await interaction.response.send_message(t(interaction, "vc.008", v0=user.mention), ephemeral=True)
        else:
            await interaction.response.send_message(t(interaction, "vc.003", v0=user.mention), ephemeral=True)

async def setup(bot):
    await bot.add_cog(VC(bot))
