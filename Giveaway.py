import discord
from discord.ext import commands, tasks
from discord import app_commands
import json
import random
import asyncio
from datetime import datetime, timedelta
import time
import os

from i18n import get_language, t, translate_view_labels

# markers used in giveaway embeds, in both languages.
# /gwreroll les relit, donc il doit reconnaitre toutes les variantes.
PRIZE_MARKERS = ("**Prize:**", "**Lot :**")
REQUIREMENTS_NAMES = ("⚠️ Requirements", "⚠️ Conditions")
ENDED_TITLES = ("Giveaway Ended", "Giveaway terminé")


class GiveawayModal(discord.ui.Modal):
    def __init__(self, cog, lang="en"):
        super().__init__(title=t(lang, "Giveaway.001"))
        self.cog = cog
        self.lang = lang
        L = lang

        self.prize = discord.ui.TextInput(
            label=t(L, "Giveaway.002"),
            placeholder=t(L, "Giveaway.003"),
            required=True,
            max_length=100
        )
        self.add_item(self.prize)

        self.duration = discord.ui.TextInput(
            label=t(L, "Giveaway.004"),
            placeholder=t(L, "Giveaway.005"),
            required=True,
            max_length=10
        )
        self.add_item(self.duration)

        self.winners = discord.ui.TextInput(
            label=t(L, "Giveaway.006"),
            placeholder=t(L, "Giveaway.007"),
            required=True,
            max_length=2,
            default="1"
        )
        self.add_item(self.winners)

        self.requirements = discord.ui.TextInput(
            label=t(L, "Giveaway.008"),
            placeholder=t(L, "Giveaway.009"),
            required=False,
            max_length=200,
            style=discord.TextStyle.paragraph
        )
        self.add_item(self.requirements)

        self.banner = discord.ui.TextInput(
            label=t(L, "Giveaway.010"),
            placeholder=t(L, "Giveaway.011"),
            required=False,
            max_length=200
        )
        self.add_item(self.banner)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        # check duration
        seconds = self.cog.parse_time(self.duration.value)
        if not seconds:
            await interaction.response.send_message(
                t(L, "Giveaway.018"),
                ephemeral=True
            )
            return

        if seconds < 30:
            await interaction.response.send_message(
                t(L, "Giveaway.019"),
                ephemeral=True
            )
            return

        # check le nb de gagnants
        try:
            winners_count = int(self.winners.value)
            if winners_count < 1:
                raise ValueError()
        except ValueError:
            await interaction.response.send_message(
                t(L, "Giveaway.029"),
                ephemeral=True
            )
            return

        end_time = time.time() + seconds

        # create the embed
        embed = discord.Embed(
            title="🎉 GIVEAWAY 🎉",
            description=t(L, "Giveaway.012", v0=self.prize.value, v1=int(end_time), v2=interaction.user.mention),
            color=0x00ff88,
            timestamp=datetime.now()
        )

        if self.requirements.value:
            embed.add_field(
                name=t(L, "Giveaway.020"),
                value=self.requirements.value,
                inline=False
            )

        # ajoute la banniere si une URL est donnee
        if self.banner.value:
            try:
                embed.set_image(url=self.banner.value)
            except:
                await interaction.response.send_message(
                    t(L, "Giveaway.042"),
                    ephemeral=True
                )
                return

        # send the message and add the reaction
        await interaction.response.send_message(t(L, "Giveaway.013"), ephemeral=True)
        giveaway_message = await interaction.channel.send(embed=embed)

        # ajoute l'ID dans le footer apres avoir recup l'ID du message
        embed.set_footer(text=t(L, "Giveaway.014", v0=winners_count, v1='s' if winners_count > 1 else '', v2=giveaway_message.id))
        await giveaway_message.edit(embed=embed)

        await giveaway_message.add_reaction("🎉")

        # save giveaway information
        guild_id = str(interaction.guild_id)
        if guild_id not in self.cog.active_giveaways:
            self.cog.active_giveaways[guild_id] = {}

        self.cog.active_giveaways[guild_id][str(giveaway_message.id)] = {
            'prize': self.prize.value,
            'winners': winners_count,
            'end_time': end_time,
            'channel_id': interaction.channel.id,
            'host_id': interaction.user.id,
            'requirements': self.requirements.value if self.requirements.value else None,
            'banner': self.banner.value if self.banner.value else None
        }
        self.cog.save_giveaways()

        # log l'action
        try:
            await self.cog.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="giveaway_create",
                target=self.prize.value,
                details=t(L, "Giveaway.030", v0=self.prize.value, v1=self.duration.value, v2=winners_count, v3=interaction.channel.name)
            )
        except:
            pass

class GiveawayView(discord.ui.View):
    def __init__(self, cog, lang="en"):
        super().__init__(timeout=300)  # timeout de 5 minutes
        self.cog = cog
        self.lang = lang
        translate_view_labels(self, lang, {
            "Configure": "Giveaway.047",
            "Cancel": "Giveaway.046",
        })
        if lang == "fr":
            labels = {"Configure": t("fr", "Giveaway.044"), "Cancel": t("fr", "Giveaway.045")}
            for item in self.children:
                if item.label in labels:
                    item.label = labels[item.label]

    @discord.ui.button(label="Configure", style=discord.ButtonStyle.green, emoji="⚙️")
    async def configure(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = GiveawayModal(self.cog, get_language(interaction))
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.red, emoji="❌")
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.message.delete()

class Giveaway(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.giveaways_file = "data/giveaways.json"
        self.active_giveaways = {}
        # cree le dossier data si il existe pas
        os.makedirs("data", exist_ok=True)
        self.check_giveaways.start()
        self.load_giveaways()

    def cog_unload(self):
        self.check_giveaways.cancel()

    def load_giveaways(self):
        try:
            with open(self.giveaways_file, 'r') as f:
                self.active_giveaways = json.load(f)
        except FileNotFoundError:
            self.active_giveaways = {}
            self.save_giveaways()
        except json.JSONDecodeError:
            print("⚠️ giveaways.json is corrupted, creating a new file")
            self.active_giveaways = {}
            self.save_giveaways()

    def save_giveaways(self):
        try:
            # create the data folder if it does not exist
            os.makedirs("data", exist_ok=True)
            with open(self.giveaways_file, 'w') as f:
                json.dump(self.active_giveaways, f, indent=4)
        except Exception as e:
            print(f"❌ Error while saving giveaways: {e}")

    def get_guild_giveaways(self, guild_id: str):
        """Get giveaways for a specific server"""
        if guild_id not in self.active_giveaways:
            self.active_giveaways[guild_id] = {}
        return self.active_giveaways[guild_id]

    @tasks.loop(seconds=30)
    async def check_giveaways(self):
        current_time = time.time()
        ended_giveaways = []

        for guild_id in self.active_giveaways.copy():
            for message_id, giveaway in self.active_giveaways[guild_id].copy().items():
                if current_time >= giveaway['end_time']:
                    try:
                        channel = self.bot.get_channel(giveaway['channel_id'])
                        if channel:
                            message = await channel.fetch_message(int(message_id))
                            if message:
                                await self.end_giveaway(message, giveaway)
                                if guild_id not in ended_giveaways:
                                    ended_giveaways.append((guild_id, message_id))
                    except Exception as e:
                        print(f"Error while ending giveaway {message_id}: {e}")
                        if guild_id not in ended_giveaways:
                            ended_giveaways.append((guild_id, message_id))

        # enleve les giveaways finis
        for guild_id, message_id in ended_giveaways:
            if guild_id in self.active_giveaways and message_id in self.active_giveaways[guild_id]:
                self.active_giveaways[guild_id].pop(message_id, None)
                if not self.active_giveaways[guild_id]:  # if the server has no more giveaways
                    self.active_giveaways.pop(guild_id, None)

        if ended_giveaways:
            self.save_giveaways()

    @check_giveaways.before_loop
    async def before_check_giveaways(self):
        await self.bot.wait_until_ready()

    async def end_giveaway(self, message, giveaway_data):
        L = get_language(message.guild)
        try:
            # recup les reactions
            message = await message.channel.fetch_message(message.id)
            reaction = next((r for r in message.reactions if str(r.emoji) == "🎉"), None)

            if not reaction:
                await message.channel.send(t(L, "Giveaway.031"))
                return

            # get participants (exclude the bot)
            users = [user async for user in reaction.users() if not user.bot]

            if not users:
                await message.channel.send(t(L, "Giveaway.032"))
                return

            # choisit le/les gagnant(s)
            winners_count = min(giveaway_data['winners'], len(users))
            winners = random.sample(users, winners_count)
            winners_mentions = ', '.join(winner.mention for winner in winners)

            # create the end embed
            embed = discord.Embed(
                title=t(L, "Giveaway.021"),
                description=t(L, "Giveaway.022", v0=giveaway_data['prize'], v1='s' if len(winners) > 1 else '', v2=winners_mentions),
                color=0x00ff00,
                timestamp=datetime.now()
            )

            if giveaway_data.get('requirements'):
                embed.add_field(
                    name=t(L, "Giveaway.020"),
                    value=giveaway_data['requirements'],
                    inline=False
                )

            # garde la banniere si y en avait une
            if giveaway_data.get('banner'):
                embed.set_image(url=giveaway_data['banner'])

            embed.set_footer(text=f"{len(users)} participant{'s' if len(users) > 1 else ''} • ID: {message.id}")

            # send the results
            await message.edit(embed=embed)

            await message.channel.send(t(L, "Giveaway.023", v0=winners_mentions, v1=giveaway_data['prize']))

        except Exception as e:
            print(f"Error while ending the giveaway: {e}")
            await message.channel.send(t(L, "Giveaway.033"))

    def parse_time(self, time_str):
        """Convert a time string (e.g. 1h, 30m, 1d) into seconds"""
        try:
            value = int(time_str[:-1])
            unit = time_str[-1].lower()

            if unit == 's':
                return value
            elif unit == 'm':
                return value * 60
            elif unit == 'h':
                return value * 3600
            elif unit == 'd':
                return value * 86400
            else:
                return None
        except:
            return None

    @app_commands.command(name="giveaway", description="🎉 Create a new giveaway")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def giveaway(self, interaction: discord.Interaction):
        """Create a new giveaway interactively"""
        L = get_language(interaction)
        embed = discord.Embed(
            title=t(L, "Giveaway.015"),
            description=t(L, "Giveaway.016"),
            color=0x00ff88
        )

        view = GiveawayView(self, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @app_commands.command(name="gwend", description="🎉 End a giveaway manually")
    @app_commands.describe(message_id="ID of the giveaway message to end")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def gwend(self, interaction: discord.Interaction, message_id: str):
        """End a giveaway manually"""
        L = get_language(interaction)
        try:
            guild_id = str(interaction.guild_id)
            if guild_id not in self.active_giveaways or message_id not in self.active_giveaways[guild_id]:
                await interaction.response.send_message(
                    t(L, "Giveaway.034"),
                    ephemeral=True
                )
                return

            giveaway = self.active_giveaways[guild_id][message_id]
            channel = self.bot.get_channel(giveaway['channel_id'])

            if not channel:
                await interaction.response.send_message(
                    t(L, "Giveaway.035"),
                    ephemeral=True
                )
                return

            message = await channel.fetch_message(int(message_id))
            if not message:
                await interaction.response.send_message(
                    t(L, "Giveaway.036"),
                    ephemeral=True
                )
                return

            await interaction.response.send_message(
                t(L, "Giveaway.024"),
                ephemeral=True
            )

            await self.end_giveaway(message, giveaway)
            if guild_id in self.active_giveaways and message_id in self.active_giveaways[guild_id]:
                self.active_giveaways[guild_id].pop(message_id, None)
                if not self.active_giveaways[guild_id]:  # si le serveur a plus de giveaways
                    self.active_giveaways.pop(guild_id, None)
            self.save_giveaways()

            # log the action
            try:
                await self.bot.log_bot_action(
                    guild=interaction.guild,
                    user=interaction.user,
                    action="giveaway_end",
                    target=giveaway.get('prize', 'Giveaway'),
                    details=t(L, "Giveaway.043", v0=giveaway.get('prize', 'N/A'), v1=message_id)
                )
            except:
                pass

        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=str(e)),
                ephemeral=True
            )

    @app_commands.command(name="gwreroll", description="🎉 Reroll an ended giveaway")
    @app_commands.describe(message_id="ID of the giveaway message to reroll")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def gwreroll(self, interaction: discord.Interaction, message_id: str):
        """Reroll an ended giveaway with a new winner"""
        L = get_language(interaction)
        try:
            channel = interaction.channel
            message = await channel.fetch_message(int(message_id))

            if not message:
                await interaction.response.send_message(
                    t(L, "Giveaway.036"),
                    ephemeral=True
                )
                return

            # check si c'est un message de giveaway (fini ou pas), dans les 2 langues
            title = message.embeds[0].title if message.embeds and message.embeds[0].title else ""
            if not message.embeds or ("GIVEAWAY" not in title and not any(t in title for t in ENDED_TITLES)):
                await interaction.response.send_message(
                    t(L, "Giveaway.038"),
                    ephemeral=True
                )
                return

            reaction = next((r for r in message.reactions if str(r.emoji) == "🎉"), None)
            if not reaction:
                await interaction.response.send_message(
                    t(L, "Giveaway.039"),
                    ephemeral=True
                )
                return

            # get participants (exclude the bot)
            users = [user async for user in reaction.users() if not user.bot]

            if not users:
                await interaction.response.send_message(
                    t(L, "Giveaway.040"),
                    ephemeral=True
                )
                return

            # choisit un nouveau gagnant
            winner = random.choice(users)

            # extract the giveaway prize (works for both languages)
            embed = message.embeds[0]
            prize = None
            description = embed.description or ""
            for marker in PRIZE_MARKERS:
                if marker in description:
                    prize = description.split(marker)[1].split("\n")[0].strip()
                    break
            if prize is None:
                prize = t(L, "Giveaway.017")

            # cree un nouvel embed pour annoncer le nouveau gagnant
            reroll_embed = discord.Embed(
                title=t(L, "Giveaway.025"),
                description=t(L, "Giveaway.026", v0=prize, v1=winner.mention),
                color=0x00ff88,
                timestamp=datetime.now()
            )

            # keep the requirements if they exist
            for field in embed.fields:
                if field.name in REQUIREMENTS_NAMES:
                    reroll_embed.add_field(
                        name=t(L, "Giveaway.020"),
                        value=field.value,
                        inline=False
                    )

            # garde la banniere si elle existe
            if embed.image:
                reroll_embed.set_image(url=embed.image.url)

            reroll_embed.set_footer(text=t(L, "Giveaway.027", v0=message.id))

            await interaction.response.send_message(embed=reroll_embed)

            # send an additional notification
            await interaction.channel.send(t(L, "Giveaway.028", v0=winner.mention, v1=prize))

        except ValueError:
            await interaction.response.send_message(
                t(L, "Giveaway.041"),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=str(e)),
                ephemeral=True
            )

async def setup(bot):
    await bot.add_cog(Giveaway(bot))
    print("✅ Giveaway.py extension loaded successfully!")
