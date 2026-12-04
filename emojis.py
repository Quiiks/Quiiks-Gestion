import discord
from discord import app_commands
from discord.ext import commands
import aiohttp
import json

from i18n import t

class EmojiCommand(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def load_limited_roles(self):
        """Load the limited roles configuration."""
        try:
            with open('data/limited_roles.json', 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {"guilds": {}}

    def has_limited_role(self, member: discord.Member):
        """Check whether a member has a limited role."""
        limited_config = self.load_limited_roles()
        guild_config = limited_config.get("guilds", {}).get(str(member.guild.id), {})
        
        if not guild_config.get("enabled", False):
            return False
        
        limited_role_ids = guild_config.get("roles", [])
        
        for role in member.roles:
            if role.id in limited_role_ids:
                return True
        
        return False

    @app_commands.command(name="clone", description="Clone an emoji from another server")
    async def clone(self, interaction: discord.Interaction, emoji: str, nouveau_nom: str = None):
        """Clone an emoji from another server using the emoji or its ID"""
        # check whether the user has a limited role, ONLY limited roles can use this command
        if not self.has_limited_role(interaction.user):
            await interaction.response.send_message(t(interaction, "emojis.001"), ephemeral=True)
            return
            
        guild = interaction.guild
        
        # on defer la reponse parce que le download peut prendre du temps
        await interaction.response.defer()
        
        try:
            # extract the emoji ID from the <:name:id> or <a:name:id> format
            emoji_id = None
            emoji_animated = False
            
            if emoji.startswith('<') and emoji.endswith('>'):
                # format standard des emojis custom discord
                if emoji.startswith('<a:'):
                    emoji_animated = True
                    emoji_id = emoji.split(':')[2][:-1]  # extract the ID
                elif emoji.startswith('<:'):
                    emoji_id = emoji.split(':')[2][:-1]  # on extrait l'ID
                else:
                    return await interaction.followup.send(t(interaction, "emojis.008"), ephemeral=True)
            else:
                # maybe just an ID
                if emoji.isdigit():
                    emoji_id = emoji
                else:
                    return await interaction.followup.send(t(interaction, "emojis.005"), ephemeral=True)
            
            # construit l'url de l'emoji
            extension = "gif" if emoji_animated else "png"
            emoji_url = f"https://cdn.discordapp.com/emojis/{emoji_id}.{extension}"
            
            # download the emoji image
            async with aiohttp.ClientSession() as session:
                async with session.get(emoji_url) as resp:
                    if resp.status != 200:
                        return await interaction.followup.send(t(interaction, "emojis.009"), ephemeral=True)
                    
                    emoji_data = await resp.read()
            
            # utilise le nouveau nom ou garde le nom original
            if nouveau_nom is None:
                if emoji.startswith('<'):
                    nouveau_nom = emoji.split(':')[1]  # extract the name
                else:
                    nouveau_nom = f"emoji_{emoji_id}"
            
            # cree l'emoji sur le serveur
            new_emoji = await guild.create_custom_emoji(name=nouveau_nom, image=emoji_data)
            
            await interaction.followup.send(t(interaction, "emojis.002", v0=new_emoji, v1=nouveau_nom), ephemeral=False)

        except discord.Forbidden:
            await interaction.followup.send(t(interaction, "emojis.003"), ephemeral=True)
        except discord.HTTPException as e:
            if "Maximum number of emojis reached" in str(e):
                await interaction.followup.send(t(interaction, "emojis.006"), ephemeral=True)
            else:
                await interaction.followup.send(t(interaction, "emojis.007", v0=e), ephemeral=True)
        except Exception as e:
            await interaction.followup.send(t(interaction, "emojis.004", v0=e), ephemeral=True)

async def setup(bot):
    await bot.add_cog(EmojiCommand(bot))