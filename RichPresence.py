import discord
from discord.ext import commands, tasks

from i18n import t

class RichPresence(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.custom_activity = None
        self.custom_status = None
        self.auto_update = True
        self.update_status.start()  # start the continuous rich presence update task

    def cog_unload(self):
        self.update_status.cancel()  # stop la task quand le cog est unload

    @tasks.loop(seconds=15)  # update every 15 seconds
    async def update_status(self):
        try:
            if self.auto_update and not self.custom_activity:
                status_message = "guns.lol/Quiiks"
                activity = discord.Game(name=status_message)
                status = self.custom_status if self.custom_status else discord.Status.online
                await self.bot.change_presence(activity=activity, status=status)
        except Exception as e:
            print(f"Error while starting the RPC: {e}")

    @update_status.before_loop
    async def before_update_status(self):
        await self.bot.wait_until_ready()  # attend que le bot soit ready avant de lancer la task

    @discord.app_commands.command(name="rpc", description="Edit the bot's Rich Presence")
    @discord.app_commands.describe(
        activity_type="Activity type",
        text="Text to display",
        presence="Presence status",
        url="URL for streaming (optional)"
    )
    async def rpc_command(
        self,
        interaction: discord.Interaction,
        activity_type: str,
        text: str,
        presence: str = None,
        url: str = None
    ):
        # check permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(t(interaction, "RichPresence.006"), ephemeral=True)
            return

        try:
            # set l'activite
            activity = None
            if activity_type == "playing":
                activity = discord.Game(name=text)
            elif activity_type == "watching":
                activity = discord.Activity(type=discord.ActivityType.watching, name=text)
            elif activity_type == "listening":
                activity = discord.Activity(type=discord.ActivityType.listening, name=text)
            elif activity_type == "streaming":
                stream_url = url if url else "https://twitch.tv/quiiks2iq"
                activity = discord.Streaming(name=text, url=stream_url)
            elif activity_type == "competing":
                activity = discord.Activity(type=discord.ActivityType.competing, name=text)

            # set the presence status
            status = discord.Status.online
            if presence:
                if presence == "online":
                    status = discord.Status.online
                elif presence == "idle":
                    status = discord.Status.idle
                elif presence == "dnd":
                    status = discord.Status.dnd
                elif presence == "invisible":
                    status = discord.Status.invisible

            # applique les changements
            await self.bot.change_presence(activity=activity, status=status)

            # save the custom settings
            self.custom_activity = activity
            self.custom_status = status
            self.auto_update = False

            # message de confirmation
            embed = discord.Embed(
                title=t(interaction, "RichPresence.007"),
                color=discord.Color.green()
            )

            # find the display name of the activity
            activity_names = {
                "playing": t(interaction, "RichPresence.001"),
                "watching": t(interaction, "RichPresence.002"),
                "listening": t(interaction, "RichPresence.003"),
                "streaming": t(interaction, "RichPresence.004"),
                "competing": t(interaction, "RichPresence.005")
            }

            embed.add_field(name=t(interaction, "RichPresence.008"),
                            value=f"{activity_names.get(activity_type, activity_type)}: {text}", inline=False)
            if presence:
                presence_names = {
                    "online": t(interaction, "RichPresence.009"),
                    "idle": t(interaction, "RichPresence.010"),
                    "dnd": t(interaction, "RichPresence.011"),
                    "invisible": t(interaction, "RichPresence.012")
                }
                embed.add_field(name=t(interaction, "RichPresence.014"),
                                value=presence_names.get(presence, presence), inline=False)
            if activity_type == "streaming" and url:
                embed.add_field(name="URL", value=url, inline=False)

            await interaction.response.send_message(embed=embed, ephemeral=True)

        except Exception as e:
            await interaction.response.send_message(t(interaction, "RichPresence.015", v0=e), ephemeral=True)

    @rpc_command.autocomplete('activity_type')
    async def activity_autocomplete(self, interaction: discord.Interaction, current: str):
        choices = [
            discord.app_commands.Choice(name=t(interaction, "RichPresence.001"), value="playing"),
            discord.app_commands.Choice(name=t(interaction, "RichPresence.002"), value="watching"),
            discord.app_commands.Choice(name=t(interaction, "RichPresence.003"), value="listening"),
            discord.app_commands.Choice(name=t(interaction, "RichPresence.004"), value="streaming"),
            discord.app_commands.Choice(name=t(interaction, "RichPresence.005"), value="competing")
        ]
        return [choice for choice in choices if current.lower() in choice.name.lower()]

    @rpc_command.autocomplete('presence')
    async def presence_autocomplete(self, interaction: discord.Interaction, current: str):
        choices = [
            discord.app_commands.Choice(name=t(interaction, "RichPresence.009"), value="online"),
            discord.app_commands.Choice(name=t(interaction, "RichPresence.010"), value="idle"),
            discord.app_commands.Choice(name=t(interaction, "RichPresence.011"), value="dnd"),
            discord.app_commands.Choice(name=t(interaction, "RichPresence.012"), value="invisible")
        ]
        return [choice for choice in choices if current.lower() in choice.name.lower()]

    @discord.app_commands.command(name="rpc-reset", description="Reset the Rich Presence to default")
    async def rpc_reset_command(self, interaction: discord.Interaction):
        # check les perms
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(t(interaction, "RichPresence.006"), ephemeral=True)
            return

        try:
            # restore the default settings
            self.custom_activity = None
            self.custom_status = None
            self.auto_update = True

            # applique le statut par defaut
            status_message = "Owned By Quiiks2iq"
            activity = discord.Game(name=status_message)
            await self.bot.change_presence(activity=activity, status=discord.Status.online)

            await interaction.response.send_message(t(interaction, "RichPresence.013"), ephemeral=True)

        except Exception as e:
            await interaction.response.send_message(t(interaction, "RichPresence.016", v0=e), ephemeral=True)

async def setup(bot):
    await bot.add_cog(RichPresence(bot))
