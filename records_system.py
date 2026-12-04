import discord
from discord import app_commands
from discord.ext import commands, tasks
import json
import os
from datetime import datetime
import pytz
import aiohttp
from io import BytesIO
from PIL import Image

from i18n import get_language, t, translate_view_labels


class SoutientRoleModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, lang="en"):
        super().__init__(title=t(lang, "records_system.013"))
        self.cog = cog
        self.guild_id = guild_id
        self.lang = lang

        self.role_id = discord.ui.TextInput(
            label=t(lang, "records_system.014"),
            placeholder=t(lang, "records_system.015"),
            required=False,
            max_length=20
        )
        self.add_item(self.role_id)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()

        if self.guild_id not in config:
            config[self.guild_id] = {}

        if self.role_id.value.strip():
            try:
                role = interaction.guild.get_role(int(self.role_id.value))
                if not role:
                    await interaction.response.send_message(
                        t(L, "records_system.051"), ephemeral=True)
                    return

                config[self.guild_id]["soutient_role_id"] = str(role.id)
                self.cog.save_config(config)

                # update the records
                await self.cog.update_records_message(interaction.guild)

                success_embed = discord.Embed(
                    title=t(L, "records_system.043"),
                    description=t(L, "records_system.044", v0=role.mention),
                    color=0x00ff00
                )
                await interaction.response.send_message(embed=success_embed, ephemeral=True)

            except ValueError:
                await interaction.response.send_message(t(L, "records_system.050"), ephemeral=True)
        else:
            # desactive le suivi des supporters
            if "soutient_role_id" in config[self.guild_id]:
                del config[self.guild_id]["soutient_role_id"]
                self.cog.save_config(config)

                success_embed = discord.Embed(
                    title=t(L, "records_system.045"),
                    description=t(L, "records_system.046"),
                    color=0xff9900
                )
                await interaction.response.send_message(embed=success_embed, ephemeral=True)


class ChannelSelectModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, lang="en"):
        super().__init__(title=t(lang, "records_system.016"))
        self.cog = cog
        self.guild_id = guild_id
        self.lang = lang

        self.channel_id = discord.ui.TextInput(
            label=t(lang, "records_system.017"),
            placeholder=t(lang, "records_system.018"),
            required=True,
            max_length=20
        )
        self.add_item(self.channel_id)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            channel = interaction.guild.get_channel(int(self.channel_id.value))
            if not channel:
                await interaction.response.send_message(t(L, "records_system.047"), ephemeral=True)
                return

            config = self.cog.load_config()

            # initialize the config
            config[self.guild_id] = {
                "channel_id": str(channel.id),
                "message_id": None
            }
            self.cog.save_config(config)

            # initialise les records avec les stats actuelles
            records = self.cog.load_records()
            current_stats = self.cog.get_server_stats(interaction.guild)

            records[self.guild_id] = {
                "membres": current_stats["membres"],
                "en_ligne": current_stats["en_ligne"],
                "en_vocal": current_stats["en_vocal"],
                "boost": current_stats["boost"],
                "ancien_trophee": None,
                "nouveau_trophee": t(L, "records_system.019"),
                "last_update": datetime.now().timestamp()
            }

            # add supporter only if configured
            if "soutient" in current_stats:
                records[self.guild_id]["soutient"] = current_stats["soutient"]
            self.cog.save_records(records)

            # cree et envoie le message initial
            embed = await self.cog.create_records_embed(interaction.guild, records[self.guild_id], current_stats)

            try:
                message = await channel.send(embed=embed)
                config[self.guild_id]["message_id"] = str(message.id)
                self.cog.save_config(config)

                success_embed = discord.Embed(
                    title=t(L, "records_system.048"),
                    description=t(L, "records_system.049", v0=channel.mention),
                    color=0x00ff00
                )
                await interaction.response.send_message(embed=success_embed, ephemeral=True)

            except Exception as e:
                await interaction.response.send_message(t(L, "role.008", v0=e), ephemeral=True)

        except ValueError:
            await interaction.response.send_message(t(L, "records_system.050"), ephemeral=True)


class RecordsManagementView(discord.ui.View):
    def __init__(self, cog, guild_id, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.guild_id = guild_id
        self.lang = lang
        translate_view_labels(self, lang, {
            "🎗️ Supporter Role": "records_system.057",
            "⚙️ Configure": "records_system.052",
            "🔄 Update": "records_system.053",
            "📊 View Records": "records_system.054",
            "🎗️ Supporter Role": "records_system.055",
            "🗑️ Reset": "records_system.056",
        })

    @discord.ui.button(label="⚙️ Configure", style=discord.ButtonStyle.green, row=0)
    async def setup_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = ChannelSelectModal(self.cog, self.guild_id, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🔄 Update", style=discord.ButtonStyle.blurple, row=0)
    async def update_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog.load_config()

        if self.guild_id not in config:
            await interaction.response.send_message(
                t(L, "records_system.036"), ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        await self.cog.update_records_message(interaction.guild)

        current_stats = self.cog.get_server_stats(interaction.guild)

        description_text = t(L, "records_system.001", v0=current_stats['membres'], v1=current_stats['en_ligne'], v2=current_stats['en_vocal'], v3=current_stats['boost'])

        # add supporter only if configured
        if "soutient" in current_stats:
            description_text += t(L, "records_system.002", v0=current_stats['soutient'])

        embed = discord.Embed(
            title=t(L, "records_system.020"),
            description=description_text,
            color=0x00ff00
        )

        await interaction.followup.send(embed=embed, ephemeral=True)

    @discord.ui.button(label="📊 View Records", style=discord.ButtonStyle.secondary, row=0)
    async def view_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        records = self.cog.load_records()

        if self.guild_id not in records:
            await interaction.response.send_message(t(L, "records_system.037"), ephemeral=True)
            return

        guild_records = records[self.guild_id]
        current_stats = self.cog.get_server_stats(interaction.guild)

        embed = discord.Embed(
            title=t(L, "records_system.021"),
            color=0x2b2d31
        )

        if interaction.guild.icon:
            embed.set_thumbnail(url=interaction.guild.icon.url)

        # records vs actuel
        stats = [
            (t(L, "records_system.022"), "membres"),
            (t(L, "records_system.023"), "en_ligne"),
            (t(L, "records_system.024"), "en_vocal"),
            (t(L, "records_system.025"), "boost")
        ]

        # add supporter only if configured
        if "soutient" in current_stats:
            stats.append((t(L, "records_system.038"), "soutient"))

        for emoji_name, stat_key in stats:
            record = guild_records.get(stat_key, 0)
            current = current_stats.get(stat_key, 0)

            if current >= record:
                status = "🔥"
            else:
                status = "📉"

            embed.add_field(
                name=emoji_name,
                value=t(L, "records_system.039", v0=record, v1=current, v2=status),
                inline=True
            )

        embed.set_footer(text=t(L, "records_system.026", v0=self.cog.format_date(guild_records.get('last_update'), L)))

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🎗️ Supporter Role", style=discord.ButtonStyle.secondary, row=1)
    async def soutient_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = SoutientRoleModal(self.cog, self.guild_id, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🗑️ Reset", style=discord.ButtonStyle.danger, row=1)
    async def reset_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        records = self.cog.load_records()

        if self.guild_id in records:
            del records[self.guild_id]
            self.cog.save_records(records)

        embed = discord.Embed(
            title=t(L, "records_system.027"),
            description=t(L, "records_system.028"),
            color=0xff9900
        )

        await interaction.response.send_message(embed=embed, ephemeral=True)


class RecordsSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/records_config.json"
        self.records_file = "data/records_data.json"
        self.check_records.start()

    def cog_unload(self):
        self.check_records.cancel()

    def load_config(self):
        """Load the records configuration"""
        if not os.path.exists(self.config_file):
            os.makedirs("data", exist_ok=True)
            return {}

        with open(self.config_file, 'r', encoding='utf-8') as f:
            return json.load(f)

    def save_config(self, config):
        """Save the configuration"""
        os.makedirs("data", exist_ok=True)
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=4, ensure_ascii=False)

    def load_records(self):
        """Load the records data"""
        if not os.path.exists(self.records_file):
            os.makedirs("data", exist_ok=True)
            return {}

        with open(self.records_file, 'r', encoding='utf-8') as f:
            return json.load(f)

    def save_records(self, records):
        """Save the records"""
        os.makedirs("data", exist_ok=True)
        with open(self.records_file, 'w', encoding='utf-8') as f:
            json.dump(records, f, indent=4, ensure_ascii=False)

    async def is_owner(self, user_id: int) -> bool:
        """Check if the user is a bot owner"""
        try:
            with open("data/bot_owners.json", "r") as f:
                owners_data = json.load(f)
                return user_id in owners_data.get("principal_owners", []) or user_id in owners_data.get("owners", [])
        except:
            return False

    def get_server_stats(self, guild: discord.Guild):
        """Get the current server statistics"""
        members_total = guild.member_count
        members_online = sum(1 for m in guild.members if m.status != discord.Status.offline)
        members_in_voice = sum(1 for m in guild.members if m.voice)
        boost_count = guild.premium_subscription_count or 0

        # compte les membres avec le role supporter depuis la config des records
        soutient_count = None  # none if not configured
        try:
            config = self.load_config()
            guild_id = str(guild.id)

            if guild_id in config:
                role_id = config[guild_id].get("soutient_role_id")
                if role_id:
                    soutient_role = guild.get_role(int(role_id))
                    if soutient_role:
                        soutient_count = len(soutient_role.members)
        except:
            pass

        stats = {
            "membres": members_total,
            "en_ligne": members_online,
            "en_vocal": members_in_voice,
            "boost": boost_count
        }

        # ajoute supporter seulement si configure
        if soutient_count is not None:
            stats["soutient"] = soutient_count

        return stats

    def format_date(self, timestamp, lang="en"):
        """Format a date"""
        if not timestamp:
            return t(lang, "records_system.003")

        try:
            paris_tz = pytz.timezone('Europe/Paris')
            dt = datetime.fromtimestamp(timestamp, tz=paris_tz)
            return dt.strftime("%d/%m/%Y %H:%M")
        except:
            return t(lang, "records_system.003")

    async def get_dominant_color(self, icon_url: str):
        """Extract the dominant color from the server icon"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(icon_url) as resp:
                    if resp.status == 200:
                        data = await resp.read()
                        image = Image.open(BytesIO(data))
                        image = image.convert('RGB')
                        image = image.resize((50, 50))  # reduce to optimize

                        # recup les couleurs les plus frequentes
                        pixels = list(image.getdata())

                        # exclude colors that are too dark or too light
                        filtered_pixels = [
                            p for p in pixels
                            if 30 < sum(p) < 700  # exclut le noir et le blanc purs
                        ]

                        if not filtered_pixels:
                            filtered_pixels = pixels

                        # calculate the average of the colors
                        avg_color = tuple(sum(c) // len(filtered_pixels) for c in zip(*filtered_pixels))

                        # convertit RGB en hex
                        hex_color = (avg_color[0] << 16) + (avg_color[1] << 8) + avg_color[2]
                        return hex_color
        except Exception as e:
            print(f"Color extraction error: {e}")

        # default color if error
        return 0x2b2d31

    async def create_records_embed(self, guild: discord.Guild, records_data: dict, current_stats: dict):
        """Create the records embed"""
        L = get_language(guild)
        # recup la couleur dominante de l'icone
        embed_color = 0x2b2d31  # default color
        if guild.icon:
            embed_color = await self.get_dominant_color(guild.icon.url)

        embed = discord.Embed(
            title=f"*Hayano Statistics*",
            color=embed_color
        )

        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        # construit la description avec les stats EXACTEMENT comme sur le screenshot
        stats_list = [
            t(L, "records_system.004", v0=records_data.get('membres', 0)),
            t(L, "records_system.005", v0=records_data.get('en_ligne', 0)),
            t(L, "records_system.006", v0=records_data.get('en_vocal', 0)),
            t(L, "records_system.007", v0=records_data.get('boost', 0))
        ]

        # add Supporter only if present in the records
        if "soutient" in records_data:
            stats_list.append(t(L, "records_system.029", v0=records_data.get('soutient', 0)))

        embed.description = "\n".join(stats_list)

        embed.set_footer(text=t(L, "records_system.030", v0=self.format_date(records_data.get('last_update'), L)))

        return embed

    async def update_records_message(self, guild: discord.Guild):
        """Update the records message"""
        L = get_language(guild)
        config = self.load_config()
        guild_id = str(guild.id)

        if guild_id not in config:
            return

        channel_id = config[guild_id].get("channel_id")
        message_id = config[guild_id].get("message_id")

        if not channel_id:
            return

        channel = guild.get_channel(int(channel_id))
        if not channel:
            return

        # recup les stats actuelles
        current_stats = self.get_server_stats(guild)

        # load the records
        records = self.load_records()
        if guild_id not in records:
            records[guild_id] = {
                "membres": 0,
                "en_ligne": 0,
                "en_vocal": 0,
                "boost": 0,
                "last_update": None
            }
            # ajoute supporter seulement si configure
            if "soutient" in current_stats:
                records[guild_id]["soutient"] = 0

        guild_records = records[guild_id]
        new_records = []

        # check each stat (names are stored in the records trophy text, so keep them in English)
        stat_names = {
            "membres": "Members",
            "en_ligne": "Online",
            "en_vocal": "In Voice",
            "boost": "Boost"
        }

        # ajoute supporter seulement si configure
        if "soutient" in current_stats:
            stat_names["soutient"] = "Supporter"

        for stat_key, stat_name in stat_names.items():
            current_value = current_stats.get(stat_key, 0)
            old_value = guild_records.get(stat_key, 0)

            if current_value > old_value:
                new_records.append(f"{stat_name}: {old_value} → {current_value}")
                guild_records[stat_key] = current_value

        # update the timestamp
        guild_records["last_update"] = datetime.now().timestamp()

        # si nouveaux records, on update le message
        if new_records or not message_id:
            # update the old/new trophies
            if new_records:
                guild_records["ancien_trophee"] = guild_records.get("nouveau_trophee", "None")
                guild_records["nouveau_trophee"] = ", ".join(new_records)

            records[guild_id] = guild_records
            self.save_records(records)

            # cree l'embed
            embed = await self.create_records_embed(guild, guild_records, current_stats)

            try:
                if message_id:
                    # update the existing message
                    try:
                        message = await channel.fetch_message(int(message_id))
                        await message.edit(embed=embed)
                    except:
                        # message pas trouve, on en cree un nouveau
                        message = await channel.send(embed=embed)
                        config[guild_id]["message_id"] = str(message.id)
                        self.save_config(config)
                else:
                    # create a new message
                    message = await channel.send(embed=embed)
                    config[guild_id]["message_id"] = str(message.id)
                    self.save_config(config)
            except Exception as e:
                print(f"Error while updating the records message: {e}")

    @tasks.loop(minutes=5)
    async def check_records(self):
        """Check the records every 5 minutes"""
        await self.bot.wait_until_ready()

        config = self.load_config()

        for guild_id in config:
            guild = self.bot.get_guild(int(guild_id))
            if guild:
                await self.update_records_message(guild)

    @app_commands.command(name="records", description="🏆 Server records management system")
    async def records(self, interaction: discord.Interaction):
        """Interactive records management interface"""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        config = self.load_config()
        records = self.load_records()
        guild_id = str(interaction.guild.id)
        current_stats = self.get_server_stats(interaction.guild)

        # cree l'embed principal
        embed = discord.Embed(
            title=t(L, "records_system.031"),
            description=t(L, "records_system.032"),
            color=0x2b2d31
        )

        if interaction.guild.icon:
            embed.set_thumbnail(url=interaction.guild.icon.url)

        # current status
        if guild_id in config:
            channel_id = config[guild_id].get("channel_id")
            channel = interaction.guild.get_channel(int(channel_id)) if channel_id else None

            embed.add_field(
                name=t(L, "records_system.040"),
                value=t(L, "records_system.041", v0=channel.mention if channel else '❌ Not configured', v1=channel.mention if channel else '❌ Non configuré'),
                inline=False
            )
        else:
            embed.add_field(
                name=t(L, "records_system.040"),
                value=t(L, "records_system.042"),
                inline=False
            )

        # stats actuelles
        stats_text_lines = [
            t(L, "records_system.008", v0=current_stats['membres']),
            t(L, "records_system.009", v0=current_stats['en_ligne']),
            t(L, "records_system.010", v0=current_stats['en_vocal']),
            t(L, "records_system.011", v0=current_stats['boost'])
        ]

        # add supporter only if configured
        if "soutient" in current_stats:
            stats_text_lines.append(t(L, "records_system.033", v0=current_stats['soutient']))

        stats_text = "\n".join(stats_text_lines)

        embed.add_field(
            name=t(L, "records_system.034"),
            value=stats_text,
            inline=True
        )

        # records actuels
        if guild_id in records:
            guild_records = records[guild_id]
            records_text_lines = [
                t(L, "records_system.008", v0=guild_records.get('membres', 0)),
                t(L, "records_system.009", v0=guild_records.get('en_ligne', 0)),
                t(L, "records_system.010", v0=guild_records.get('en_vocal', 0)),
                t(L, "records_system.011", v0=guild_records.get('boost', 0))
            ]

            # add supporter only if present in the records
            if "soutient" in guild_records:
                records_text_lines.append(t(L, "records_system.033", v0=guild_records.get('soutient', 0)))

            records_text = "\n".join(records_text_lines)
        else:
            records_text = t(L, "records_system.012")

        embed.add_field(
            name=t(L, "records_system.035"),
            value=records_text,
            inline=True
        )

        embed.set_footer(text=t(L, "role_embed_system.034"))

        # cree la view interactive
        view = RecordsManagementView(self, guild_id, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


async def setup(bot):
    await bot.add_cog(RecordsSystem(bot))
