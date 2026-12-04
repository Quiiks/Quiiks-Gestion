import discord
from discord import app_commands
from discord.ext import commands

class MentionRole(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.role_message_id = None  # ID du message utilise pour les reactions
        self.emoji_to_role = {}  # stockage des mappings emoji -> ID de role

    @app_commands.command(name="setmentionmessage", description="Set the target message for reaction roles")
    async def set_reaction_message(self, interaction: discord.Interaction, message_id: str):
        """Set the target message for reactions and roles."""
        self.role_message_id = int(message_id)  # convert to int for comparison
        await interaction.response.send_message(f"The reaction message has been set to: {message_id}", ephemeral=True)

    @app_commands.command(name="addmentionrole", description="Assign a role to an emoji reaction")
    async def add_reaction_role(self, interaction: discord.Interaction, emoji: str, role: discord.Role):
        """Add a role that will be assigned with a reaction and add the emoji to the message."""
        
        # check si le bot a la perm d'ajouter ce role
        bot_member = interaction.guild.get_member(self.bot.user.id)
        bot_top_role = bot_member.top_role  # bot's highest role

        if role >= bot_top_role:
            await interaction.response.send_message(
                f"❌ Error: I cannot assign the role `{role.name}` because it is equal to or higher than my highest role `{bot_top_role.name}`.",
                ephemeral=True
            )
            return

        self.emoji_to_role[emoji] = role.id

        # check si un message de reaction est set
        if self.role_message_id:
            channel = interaction.channel
            try:
                message = await channel.fetch_message(self.role_message_id)  # fetch the target message
                await message.add_reaction(emoji)  # ajoute la reaction au message
            except discord.NotFound:
                await interaction.response.send_message("❌ Error: Message not found.", ephemeral=True)
                return
            except discord.Forbidden:
                await interaction.response.send_message("❌ Error: The bot doesn't have permission to add reactions.", ephemeral=True)
                return
            except discord.HTTPException:
                await interaction.response.send_message("❌ Error: Failed to add the reaction.", ephemeral=True)
                return

        await interaction.response.send_message(f"✅ Added: {emoji} -> {role.name}", ephemeral=True)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        """Assign a role when a user adds a reaction."""
        if payload.message_id != self.role_message_id:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return

        role_id = self.emoji_to_role.get(str(payload.emoji))
        if not role_id:
            return

        role = guild.get_role(role_id)
        if not role:
            return

        member = guild.get_member(payload.user_id)

        if member:
            bot_member = guild.get_member(self.bot.user.id)
            bot_top_role = bot_member.top_role  # check the bot's highest role

            if role >= bot_top_role:
                await member.send(f"❌ Error: I cannot assign the role `{role.name}` because it is equal to or higher than my highest role `{bot_top_role.name}`.")
                return

            await member.add_roles(role)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload):
        """Remove a role when a user removes their reaction."""
        if payload.message_id != self.role_message_id:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return

        role_id = self.emoji_to_role.get(str(payload.emoji))
        if not role_id:
            return

        role = guild.get_role(role_id)
        if not role:
            return

        member = guild.get_member(payload.user_id)
        if member:
            await member.remove_roles(role)

async def setup(bot):
    await bot.add_cog(MentionRole(bot))
