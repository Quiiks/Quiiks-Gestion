import discord
from discord.ext import commands
from discord import app_commands

class RolePerso(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

# function that adds the cog to the bot
async def setup(bot):
    await bot.add_cog(RolePerso(bot))