import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Button
import json
import asyncio

from i18n import get_language, t


class CategoryView(View):
    def __init__(self, bot, lang="en"):
        super().__init__(timeout=300)
        self.bot = bot
        self.lang = lang
        self.add_category_buttons()

    def add_category_buttons(self):
        """Add all navigation buttons"""
        buttons = [
            ("🏠", "home", t(self.lang, "help_optimized.001")),
            ("🛠️", "mod", t(self.lang, "help_optimized.002")),
            ("💠", "utils", t(self.lang, "help_optimized.003")),
            ("ℹ️", "info", t(self.lang, "help_optimized.004")),
            ("👑", "roles", t(self.lang, "help_optimized.005")),
            ("🎖️", "ranks", t(self.lang, "help_optimized.006")),
            ("📢", "comm", t(self.lang, "help_optimized.007")),
            ("🎤", "vocal", t(self.lang, "help_optimized.008")),
            ("📈", "levels", t(self.lang, "help_optimized.009")),
            ("😃", "emojis", t(self.lang, "help_optimized.010")),
            ("☀️", "meteo", t(self.lang, "help_optimized.011")),
            ("🌸", "welcome", t(self.lang, "help_optimized.012")),
            ("🎉", "giveaways", t(self.lang, "help_optimized.013")),
            ("🤖", "autorole", t(self.lang, "help_optimized.014")),
            ("💜", "support", t(self.lang, "help_optimized.015")),
            ("🎫", "tickets", t(self.lang, "help_optimized.016")),
            ("👑", "owner", t(self.lang, "help_optimized.017"))
        ]

        for emoji, custom_id, label in buttons:
            button = Button(emoji=emoji, custom_id=custom_id, label=label, style=discord.ButtonStyle.secondary)
            self.add_item(button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        try:
            button_id = interaction.data["custom_id"]

            if button_id == "home":
                await self.show_home_page(interaction)
            elif button_id == "mod":
                await self.show_moderation_page(interaction)
            elif button_id == "utils":
                await self.show_utilities_page(interaction)
            elif button_id == "info":
                await self.show_info_page(interaction)
            elif button_id == "roles":
                await self.show_roles_page(interaction)
            elif button_id == "ranks":
                await self.show_ranks_page(interaction)
            elif button_id == "comm":
                await self.show_communication_page(interaction)
            elif button_id == "vocal":
                await self.show_vocal_page(interaction)
            elif button_id == "levels":
                await self.show_levels_page(interaction)
            elif button_id == "emojis":
                await self.show_emojis_page(interaction)
            elif button_id == "meteo":
                await self.show_meteo_page(interaction)
            elif button_id == "welcome":
                await self.show_welcome_page(interaction)
            elif button_id == "giveaways":
                await self.show_giveaways_page(interaction)
            elif button_id == "autorole":
                await self.show_autorole_page(interaction)
            elif button_id == "support":
                await self.show_support_page(interaction)
            elif button_id == "tickets":
                await self.show_tickets_page(interaction)
            elif button_id == "owner":
                await self.show_owner_page(interaction)

            return True
        except Exception as e:
            print(f"Error in interaction_check: {e}")
            try:
                await interaction.response.send_message(
                    t(self.lang, "help_optimized.229"),
                    ephemeral=True)
            except:
                pass
            return False

    def check_owner(self, user_id):
        """Check if the user is a bot owner"""
        try:
            with open('data/bot_owners.json', 'r', encoding='utf-8') as f:
                owners_data = json.load(f)
                principal_owners = owners_data.get('principal_owners', [])
                owners = owners_data.get('owners', [])
                return user_id in principal_owners or user_id in owners
        except:
            return False

    async def show_home_page(self, interaction):
        """Home page"""
        L = self.lang
        try:
            embed = discord.Embed(
                title=f"🤖 Help Menu - {self.bot.user.name}" if L == "en" else f"🤖 Menu d'aide - {self.bot.user.name}",
                description=t(L, "help_optimized.034"),
                color=0x3498db,
                timestamp=discord.utils.utcnow()
            )

            categories = {
                "🛠️ " + t(L, "help_optimized.002"): t(L, "help_optimized.018"),
                "💠 " + t(L, "help_optimized.003"): t(L, "help_optimized.019"),
                "ℹ️ " + t(L, "help_optimized.004"): t(L, "help_optimized.020"),
                "👑 " + t(L, "help_optimized.005"): t(L, "help_optimized.021"),
                "📢 " + t(L, "help_optimized.007"): t(L, "help_optimized.022"),
                "🎤 " + t(L, "help_optimized.008"): t(L, "help_optimized.023"),
                "📈 " + t(L, "help_optimized.009"): t(L, "help_optimized.024"),
                "😃 " + t(L, "help_optimized.010"): t(L, "help_optimized.025"),
                "☀️ " + t(L, "help_optimized.011"): t(L, "help_optimized.026"),
                "🌸 " + t(L, "help_optimized.012"): t(L, "help_optimized.027"),
                "🎉 " + t(L, "help_optimized.013"): t(L, "help_optimized.028"),
                "🤖 " + t(L, "help_optimized.014"): t(L, "help_optimized.029"),
                "💜 " + t(L, "help_optimized.015"): t(L, "help_optimized.030"),
                "🎫 " + t(L, "help_optimized.016"): t(L, "help_optimized.031"),
                "🎖️ " + t(L, "help_optimized.006"): t(L, "help_optimized.032"),
                "👑 " + t(L, "help_optimized.017"): t(L, "help_optimized.033")
            }

            # force display of all categories
            for category, description in categories.items():
                embed.add_field(name=category, value=description, inline=True)

            embed.set_footer(text=t(L, "help_optimized.035"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_home_page: {e}")

    async def show_moderation_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.036"),
                description=t(L, "help_optimized.037"),
                color=0xe74c3c
            )

            embed.add_field(
                name=t(L, "help_optimized.038"),
                value=t(L, "help_optimized.039"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.040"),
                value=t(L, "help_optimized.041"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.042"),
                value=t(L, "help_optimized.043"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.044"),
                value=t(L, "help_optimized.045"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.046"),
                value=t(L, "help_optimized.047"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.048"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_moderation_page: {e}")

    async def show_utilities_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.049"),
                description=t(L, "help_optimized.050"),
                color=0x3498db
            )

            embed.add_field(
                name=t(L, "help_optimized.051"),
                value=t(L, "help_optimized.052"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.053"),
                value=t(L, "help_optimized.054"),
                inline=False
            )

            embed.add_field(
                name=t(L, "botconfig.015"),
                value=t(L, "help_optimized.055"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.056"),
                value=t(L, "help_optimized.057"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.058"),
                value=t(L, "help_optimized.059"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.060"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_utilities_page: {e}")

    async def show_info_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "botconfig.021"),
                description=t(L, "help_optimized.061"),
                color=0x9b59b6
            )

            embed.add_field(
                name=t(L, "help_optimized.062"),
                value=t(L, "help_optimized.063"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.064"),
                value=t(L, "help_optimized.065"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.066"),
                value=t(L, "help_optimized.067"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.068"),
                value=t(L, "help_optimized.069"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.070"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_info_page: {e}")

    async def show_roles_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.071"),
                description=t(L, "help_optimized.072"),
                color=0xf39c12
            )

            embed.add_field(
                name=t(L, "help_optimized.073"),
                value=t(L, "help_optimized.074"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.075"),
                value=t(L, "help_optimized.076"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.077"),
                value=t(L, "help_optimized.078"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.079"),
                value=t(L, "help_optimized.080"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.081"),
                value=t(L, "help_optimized.082"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.083"),
                value=t(L, "help_optimized.084"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.085"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_roles_page: {e}")

    async def show_ranks_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.083"),
                description=t(L, "help_optimized.086"),
                color=0xf39c12
            )

            embed.add_field(
                name=t(L, "help_optimized.087"),
                value=t(L, "help_optimized.088"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.089"),
                value=t(L, "help_optimized.090"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.091"),
                value=t(L, "help_optimized.092"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.093"),
                value=t(L, "help_optimized.094"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.095"),
                value=t(L, "help_optimized.096"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.097"),
                value=t(L, "help_optimized.098"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.099"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_ranks_page: {e}")

    async def show_communication_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.100"),
                description=t(L, "help_optimized.101"),
                color=0x3498db
            )

            embed.add_field(
                name=t(L, "help_optimized.102"),
                value=t(L, "help_optimized.103"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.104"),
                value=t(L, "help_optimized.105"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.106"),
                value=t(L, "help_optimized.107"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.108"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_communication_page: {e}")

    async def show_vocal_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.109"),
                description=t(L, "help_optimized.110"),
                color=0xe67e22
            )

            embed.add_field(
                name=t(L, "help_optimized.111"),
                value=t(L, "help_optimized.112"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.113"),
                value=t(L, "help_optimized.114"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.115"),
                value=t(L, "help_optimized.116"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.117"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_vocal_page: {e}")

    async def show_levels_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.118"),
                description=t(L, "help_optimized.119"),
                color=0x2ecc71
            )

            embed.add_field(
                name=t(L, "help_optimized.120"),
                value=t(L, "help_optimized.121"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.122"),
                value=t(L, "help_optimized.123"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.124"),
                value=t(L, "help_optimized.125"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.126"),
                value=t(L, "help_optimized.127"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.128"),
                value=t(L, "help_optimized.129"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.130"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_levels_page: {e}")

    async def show_emojis_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.131"),
                description=t(L, "help_optimized.132"),
                color=0xf1c40f
            )

            embed.add_field(
                name=t(L, "help_optimized.133"),
                value=t(L, "help_optimized.134"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.135"),
                value=t(L, "help_optimized.136"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.137"),
                value=t(L, "help_optimized.138"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.139"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_emojis_page: {e}")

    async def show_meteo_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.140"),
                description=t(L, "help_optimized.141"),
                color=0x3498db
            )

            embed.add_field(
                name=t(L, "help_optimized.142"),
                value=t(L, "help_optimized.143"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.144"),
                value=t(L, "help_optimized.145"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.146"),
                value=t(L, "help_optimized.147"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.148"),
                value=t(L, "help_optimized.149"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.150"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_meteo_page: {e}")

    async def show_welcome_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.151"),
                description=t(L, "help_optimized.152"),
                color=0xe91e63
            )

            embed.add_field(
                name=t(L, "help_optimized.144"),
                value=t(L, "help_optimized.153"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.154"),
                value=t(L, "help_optimized.155"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.156"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_welcome_page: {e}")

    async def show_giveaways_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.157"),
                description=t(L, "help_optimized.158"),
                color=0xff6b6b
            )

            embed.add_field(
                name=t(L, "help_optimized.159"),
                value=t(L, "help_optimized.160"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.161"),
                value=t(L, "help_optimized.162"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.163"),
                value=t(L, "help_optimized.164"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.165"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_giveaways_page: {e}")

    async def show_autorole_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.166"),
                description=t(L, "help_optimized.029"),
                color=0x9b59b6
            )

            embed.add_field(
                name=t(L, "help_optimized.167"),
                value=t(L, "help_optimized.168"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.169"),
                value=t(L, "help_optimized.170"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.171"),
                value=t(L, "help_optimized.172"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.173"),
                value=t(L, "help_optimized.174"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.175"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_autorole_page: {e}")

    async def show_support_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.176"),
                description=t(L, "help_optimized.177"),
                color=0x9b59b6
            )

            embed.add_field(
                name=t(L, "help_optimized.178"),
                value=t(L, "help_optimized.179"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.180"),
                value=t(L, "help_optimized.181"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.182"),
                value=t(L, "help_optimized.183"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.184"),
                value=t(L, "help_optimized.185"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.186"),
                value=t(L, "help_optimized.187"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.188"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_support_page: {e}")

    async def show_tickets_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            embed = discord.Embed(
                title=t(L, "help_optimized.189"),
                description=t(L, "help_optimized.190"),
                color=0x34495e
            )

            embed.add_field(
                name=t(L, "help_optimized.191"),
                value=t(L, "help_optimized.192"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.154"),
                value=t(L, "help_optimized.193"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.194"),
                value=t(L, "help_optimized.195"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.196"),
                value=t(L, "help_optimized.197"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.198"),
                value=t(L, "help_optimized.199"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.095"),
                value=t(L, "help_optimized.200"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.201"),
                value="""```
1. /ticket-manage-setup custom_id:support name:Support
2. /ticket-manage-edit custom_id:support add_mention_role:@Moderators
3. /ticket-manage-edit custom_id:support add_mention_role:@Support
4. /ticket-manage-send
→ Only @Moderators and @Support will have access!
```""",
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.202"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_tickets_page: {e}")

    async def show_owner_page(self, interaction: discord.Interaction):
        L = self.lang
        try:
            # check si le user est owner
            if not self.check_owner(interaction.user.id):
                embed = discord.Embed(
                    title=t(L, "help_optimized.224"),
                    description=t(L, "help_optimized.225"),
                    color=0xe74c3c
                )
                embed.add_field(
                    name=t(L, "help_optimized.226"),
                    value=t(L, "help_optimized.227"),
                    inline=False
                )
                await interaction.response.edit_message(embed=embed, view=self)
                return

            embed = discord.Embed(
                title=t(L, "help_optimized.203"),
                description=t(L, "help_optimized.204"),
                color=0xffd700
            )

            embed.add_field(
                name=t(L, "help_optimized.205"),
                value=t(L, "help_optimized.206"),
                inline=False
            )

            embed.add_field(
                name=t(L, "botconfig.015"),
                value=t(L, "help_optimized.207"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.208"),
                value=t(L, "help_optimized.209"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.210"),
                value=t(L, "help_optimized.211"),
                inline=False
            )

            embed.add_field(
                name=t(L, "help_optimized.212"),
                value=t(L, "help_optimized.213"),
                inline=False
            )

            embed.set_footer(text=t(L, "help_optimized.214"))
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Error in show_owner_page: {e}")


class HelpCommand(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="help", description="Show the bot help")
    async def help(self, interaction: discord.Interaction):
        """Display the interactive help menu"""
        L = get_language(interaction)
        try:
            # immediate response to avoid timeout
            embed = discord.Embed(
                title=f"🤖 Help Menu - {self.bot.user.name}" if L == "en" else f"🤖 Menu d'aide - {self.bot.user.name}",
                description=t(L, "help_optimized.215"),
                color=0x3498db
            )

            await interaction.response.send_message(embed=embed, ephemeral=False)

            # cree la view apres la reponse
            view = CategoryView(self.bot, L)

            # update with full content
            final_embed = discord.Embed(
                title=f"🤖 Help Menu - {self.bot.user.name}" if L == "en" else f"🤖 Menu d'aide - {self.bot.user.name}",
                description=t(L, "help_optimized.034"),
                color=0x3498db,
                timestamp=discord.utils.utcnow()
            )

            # ajoute chaque categorie une par une pour forcer l'affichage
            final_embed.add_field(name="🛠️ " + t(L, "help_optimized.002"),
                value=t(L, "help_optimized.216"), inline=True)
            final_embed.add_field(name="💠 " + t(L, "help_optimized.003"),
                value=t(L, "help_optimized.019"), inline=True)
            final_embed.add_field(name="ℹ️ " + t(L, "help_optimized.004"),
                value=t(L, "help_optimized.217"), inline=True)
            final_embed.add_field(name="👑 " + t(L, "help_optimized.005"),
                value=t(L, "help_optimized.218"), inline=True)
            final_embed.add_field(name="📢 " + t(L, "help_optimized.007"),
                value=t(L, "help_optimized.022"), inline=True)
            final_embed.add_field(name="🎤 " + t(L, "help_optimized.008"),
                value=t(L, "help_optimized.023"), inline=True)
            final_embed.add_field(name="📈 " + t(L, "help_optimized.009"),
                value=t(L, "help_optimized.024"), inline=True)
            final_embed.add_field(name="😃 " + t(L, "help_optimized.010"),
                value=t(L, "help_optimized.025"), inline=True)
            final_embed.add_field(name="☀️ " + t(L, "help_optimized.011"),
                value=t(L, "help_optimized.219"), inline=True)
            final_embed.add_field(name="🌸 " + t(L, "help_optimized.012"),
                value=t(L, "help_optimized.220"), inline=True)
            final_embed.add_field(name="🎉 " + t(L, "help_optimized.013"),
                value=t(L, "help_optimized.221"), inline=True)
            final_embed.add_field(name="🤖 " + t(L, "help_optimized.014"),
                value=t(L, "help_optimized.029"), inline=True)
            final_embed.add_field(name="💜 " + t(L, "help_optimized.015"),
                value=t(L, "help_optimized.030"), inline=True)
            final_embed.add_field(name="🎫 " + t(L, "help_optimized.016"),
                value=t(L, "help_optimized.222"), inline=True)
            final_embed.add_field(name="🎖️ " + t(L, "help_optimized.006"),
                value=t(L, "help_optimized.032"), inline=True)
            final_embed.add_field(name="👑 " + t(L, "help_optimized.017"),
                value=t(L, "help_optimized.033"), inline=True)

            final_embed.set_footer(text=t(L, "help_optimized.223"))

            await interaction.edit_original_response(embed=final_embed, view=view)

        except Exception as e:
            print(f"Error in help command: {e}")
            error_embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "help_optimized.228", v0=str(e)),
                color=0xe74c3c
            )
            try:
                await interaction.response.send_message(embed=error_embed, ephemeral=True)
            except:
                await interaction.edit_original_response(embed=error_embed, view=None)


async def setup(bot):
    await bot.add_cog(HelpCommand(bot))
