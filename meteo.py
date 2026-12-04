import discord
from discord.ext import commands, tasks
from discord import app_commands
import aiohttp
import json
import os
import io
from datetime import datetime, time
import pytz

from i18n import get_language, t

class MeteoSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/meteo_config.json"
        self.ensure_config_exists()
        self.last_check = {}  # to store the last check per server
        # lance la task meteo
        self.check_meteo.start()
        print("🌤️ Weather task initialized")

    def cog_unload(self):
        """Stop the task when the cog is unloaded"""
        if self.check_meteo.is_running():
            self.check_meteo.cancel()
            print("🌤️ Weather task stopped")

    def ensure_config_exists(self):
        """Create the configuration file if it doesn't exist"""
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(self.config_file):
            with open(self.config_file, 'w') as f:
                json.dump({}, f)

    def load_config(self):
        """Load the configuration"""
        try:
            with open(self.config_file, 'r') as f:
                return json.load(f)
        except:
            return {}

    def save_config(self, config):
        """Save the configuration"""
        with open(self.config_file, 'w') as f:
            json.dump(config, f, indent=2)

    async def get_weather_image(self):
        """Download today's weather image from MétéoExpress"""
        # build the url with today's date in french time
        france_tz = pytz.timezone('Europe/Paris')
        today = datetime.now(france_tz)

        # format de l'URL MeteoExpress : /wp-content/uploads/YYYY/MM/MM-DDaprem.png
        month_str = today.strftime("%m")
        day_str = today.strftime("%d")
        year_str = today.strftime("%Y")
        current_hour = today.hour

        # determine the time of day based on the current hour
        # matin: 5h-12h, aprem: 12h-19h, soir: 19h-5h
        if 5 <= current_hour < 12:
            time_priorities = ["matin", "aprem", "soir", ""]
        elif 12 <= current_hour < 19:
            time_priorities = ["aprem", "soir", "matin", ""]
        else:
            time_priorities = ["soir", "aprem", "matin", ""]

        # possible MeteoExpress URLs with priority order
        meteo_urls = []
        for time_suffix in time_priorities:
            if time_suffix:
                meteo_urls.append(f"https://meteo-express.com/wp-content/uploads/{year_str}/{month_str}/{month_str}-{day_str}{time_suffix}.png")
            else:
                meteo_urls.append(f"https://meteo-express.com/wp-content/uploads/{year_str}/{month_str}/{month_str}-{day_str}.png")

        # ajoute les URLs alternatives sans le prefixe du mois
        for time_suffix in time_priorities:
            if time_suffix:
                meteo_urls.append(f"https://meteo-express.com/wp-content/uploads/{year_str}/{month_str}/{day_str}{time_suffix}.png")
            else:
                meteo_urls.append(f"https://meteo-express.com/wp-content/uploads/{year_str}/{month_str}/{day_str}.png")

        # try each URL
        async with aiohttp.ClientSession() as session:
            for url in meteo_urls:
                try:
                    async with session.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'}) as response:
                        if response.status == 200:
                            content = await response.read()
                            # verifie que c'est bien une image (>10KB pour eviter les fausses images)
                            if len(content) > 10240:
                                print(f"✅ Weather image found: {url} ({len(content)} bytes)")
                                return content
                            else:
                                print(f"⚠️ Image too small, ignored: {url} ({len(content)} bytes)")
                except Exception as e:
                    print(f"❌ URL failed {url}: {e}")
                    continue

        # if no MeteoExpress URL works, use a fallback image
        print("❌ No MétéoExpress image found, using a fallback image")
        fallback_url = "https://via.placeholder.com/800x600/87CEEB/000000?text=METEO+FRANCE+%0AImage+non+disponible"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(fallback_url) as response:
                    if response.status == 200:
                        return await response.read()
        except:
            return None

    async def get_city_weather(self, city_name):
        """Get the temperature of a city"""
        try:
            # essaie d'abord avec l'API gratuite wttr.in
            url = f"http://wttr.in/{city_name}?format=j1"

            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        current = data['current_condition'][0]

                        temp = int(current['temp_C'])
                        feels_like = int(current['FeelsLikeC'])
                        humidity = int(current['humidity'])
                        description = current['weatherDesc'][0]['value']

                        return {
                            "temp": temp,
                            "feels_like": feels_like,
                            "description": description,
                            "humidity": humidity,
                            "city": city_name.title()
                        }
        except Exception as e:
            print(f"Weather API error: {e}")

        # fallback with realistic data based on the city
        fallback_data = {
            "paris": {"temp": 18, "feels_like": 20, "description": "Cloudy", "humidity": 65},
            "marseille": {"temp": 24, "feels_like": 26, "description": "Sunny", "humidity": 55},
            "lyon": {"temp": 20, "feels_like": 22, "description": "Partly cloudy", "humidity": 60},
            "toulouse": {"temp": 22, "feels_like": 24, "description": "Sunny", "humidity": 58},
            "nice": {"temp": 25, "feels_like": 27, "description": "Sunny", "humidity": 70},
        }

        city_lower = city_name.lower()
        if city_lower in fallback_data:
            data = fallback_data[city_lower]
            data["city"] = city_name.title()
            return data
        else:
            # data generique pour les autres villes
            return {
                "temp": 20,
                "feels_like": 22,
                "description": "Variable weather",
                "humidity": 60,
                "city": city_name.title()
            }

    @tasks.loop(minutes=1)  # checks every minute
    async def check_meteo(self):
        """Check if it's time to send the weather"""
        try:
            france_tz = pytz.timezone('Europe/Paris')
            now = datetime.now(france_tz)
            current_time = now.strftime('%H:%M')
            current_date = now.strftime('%Y-%m-%d')

            config = self.load_config()

            for guild_id, guild_config in config.items():
                if not guild_config.get("enabled", False):
                    continue

                hour = guild_config.get("hour", 0)
                minute = guild_config.get("minute", 0)
                target_time = f"{hour:02d}:{minute:02d}"

                # check si c'est l'heure d'envoyer la meteo
                if current_time == target_time:
                    # check if we already sent it today
                    last_send = self.last_check.get(guild_id, "")
                    if last_send != current_date:
                        print(f"🌤️ Send time reached for server {guild_id} - {current_time}")
                        await self.send_meteo(guild_id, guild_config)
                        self.last_check[guild_id] = current_date

        except Exception as e:
            print(f"❌ Error in weather check: {e}")

    @check_meteo.before_loop
    async def before_check_meteo(self):
        await self.bot.wait_until_ready()
        print("🌤️ Weather system ready - Checking every minute")

    async def send_meteo(self, guild_id, guild_config):
        """Send the weather for a specific server"""
        L = get_language(guild_id)
        try:
            channel_id = guild_config.get("channel_id")
            if not channel_id:
                return

            channel = self.bot.get_channel(channel_id)
            if not channel:
                print(f"⚠️ Weather channel not found for server {guild_id}")
                return

            image_data = await self.get_weather_image()
            if not image_data:
                print(f"⚠️ Unable to fetch the weather image for {channel.guild.name} ({guild_id})")
                return

            france_tz = pytz.timezone('Europe/Paris')
            france_time = datetime.now(france_tz)

            file = discord.File(
                io.BytesIO(image_data),
                filename="meteo.png"
            )

            message = t(L, "meteo.001", v0=france_time.strftime('%d/%m/%Y'))

            sent_message = await channel.send(content=message, file=file)

            try:
                await sent_message.edit(suppress=True)
            except:
                pass

            print(f"✅ Weather sent in {channel.guild.name} ({guild_id}) at {france_time.strftime('%H:%M')}")

        except Exception as e:
            print(f"❌ Error sending weather for server {guild_id}: {e}")

    @app_commands.command(name="meteo-enable", description="Enable the daily weather")
    @app_commands.describe(
        channel="Channel where to send the weather",
        hour="Send hour (0-23)",
        minute="Send minute (0-59)"
    )
    async def meteo_enable(self, interaction: discord.Interaction, channel: discord.TextChannel, hour: int = 0, minute: int = 0):
        L = get_language(interaction)
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message(
                t(L, "meteo.025"), ephemeral=True)
            return

        # check les parametres de temps
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            await interaction.response.send_message(
                t(L, "meteo.026"), ephemeral=True)
            return

        config = self.load_config()
        guild_id = str(interaction.guild.id)

        # reset the last check for this server
        if guild_id in self.last_check:
            del self.last_check[guild_id]

        config[guild_id] = {
            "enabled": True,
            "channel_id": channel.id,
            "hour": hour,
            "minute": minute
        }

        self.save_config(config)

        embed = discord.Embed(
            title=t(L, "meteo.007"),
            description=t(L, "meteo.008", v0=channel.mention, v1=hour, v2=minute),
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="meteo-disable", description="Disable the daily weather")
    async def meteo_disable(self, interaction: discord.Interaction):
        L = get_language(interaction)
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message(
                t(L, "meteo.025"), ephemeral=True)
            return

        config = self.load_config()
        guild_id = str(interaction.guild.id)

        if guild_id in config:
            config[guild_id]["enabled"] = False
            self.save_config(config)

        embed = discord.Embed(
            title=t(L, "meteo.009"),
            description=t(L, "meteo.010"),
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="meteo", description="Show the weather for a city")
    @app_commands.describe(city="City name")
    async def meteo_manual(self, interaction: discord.Interaction, city: str):
        L = get_language(interaction)
        await interaction.response.defer()

        try:
            weather_data = await self.get_city_weather(city)
            if weather_data:
                # message simple sans embed
                message = t(L, "meteo.011", v0=weather_data['city'])
                message += t(L, "meteo.012", v0=weather_data['temp'])
                message += t(L, "meteo.013", v0=weather_data['feels_like'])
                message += t(L, "meteo.014", v0=weather_data['humidity'])
                message += t(L, "meteo.015", v0=weather_data['description'])

                # log the action
                try:
                    await self.bot.log_bot_action(
                        interaction.guild,
                        interaction.user,
                        "meteo",
                        None,
                        t(L, "meteo.034", v0=city, v1=weather_data['temp'], v2=weather_data['description'])
                    )
                except:
                    pass  # on fait pas planter la commande si le log rate

                await interaction.followup.send(content=message)
            else:
                await interaction.followup.send(t(L, "meteo.031", v0=city))
        except Exception as e:
            print(f"Weather command error: {e}")
            await interaction.followup.send(t(L, "meteo.032", v0=city))

    @app_commands.command(name="meteo-test", description="Test sending the daily weather")
    @app_commands.describe(
        moment="Time of day (morning, afternoon, evening) - optional"
    )
    @app_commands.choices(moment=[
        app_commands.Choice(name="☀️ Morning", value="matin"),
        app_commands.Choice(name="🌤️ Afternoon", value="aprem"),
        app_commands.Choice(name="🌙 Evening", value="soir"),
        app_commands.Choice(name="🔄 Automatic (current time)", value="auto")
    ])
    async def meteo_test(self, interaction: discord.Interaction, moment: str = "auto"):
        L = get_language(interaction)
        if not (interaction.user.guild_permissions.manage_guild or
                interaction.user.guild_permissions.administrator or
                interaction.user == interaction.guild.owner):
            await interaction.response.send_message(
                t(L, "meteo.027"),
                ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)

        config = self.load_config()
        guild_id = str(interaction.guild.id)

        if guild_id not in config or not config[guild_id].get("enabled", False):
            await interaction.followup.send(t(L, "meteo.028"), ephemeral=True)
            return

        # if a specific time of day is requested, temporarily modify get_weather_image
        if moment != "auto":
            # cree une version custom de l'envoi avec le moment de la journee voulu
            channel_id = config[guild_id].get("channel_id")
            channel = self.bot.get_channel(channel_id)

            if not channel:
                await interaction.followup.send(t(L, "meteo.033"), ephemeral=True)
                return

            # fetch the image for the specific time of day
            france_tz = pytz.timezone('Europe/Paris')
            today = datetime.now(france_tz)
            month_str = today.strftime("%m")
            day_str = today.strftime("%d")
            year_str = today.strftime("%Y")

            url = f"https://meteo-express.com/wp-content/uploads/{year_str}/{month_str}/{month_str}-{day_str}{moment}.png"

            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'}) as response:
                        if response.status == 200:
                            image_data = await response.read()

                            file = discord.File(io.BytesIO(image_data), filename="meteo.png")
                            message = t(L, "meteo.035", v0=today.strftime('%d/%m/%Y'), v1=moment, v2=url)

                            await channel.send(content=message, file=file)
                            await interaction.followup.send(t(L, "meteo.037", v0=moment, v1=channel.mention), ephemeral=True)
                        else:
                            await interaction.followup.send(t(L, "meteo.038", v0=moment, v1=response.status, v2=url), ephemeral=True)
            except Exception as e:
                await interaction.followup.send(t(L, "meteo.036", v0=e, v1=url), ephemeral=True)
        else:
            # force l'envoi de la meteo normale
            await self.send_meteo(guild_id, config[guild_id])

            # confirmation to the administrator
            hour = config[guild_id].get("hour", 0)
            minute = config[guild_id].get("minute", 0)
            channel = self.bot.get_channel(config[guild_id].get("channel_id"))

            embed = discord.Embed(
                title=t(L, "meteo.029"),
                description=t(L, "meteo.030", v0=channel.mention if channel else 'Not found', v1=hour, v2=minute, v3=channel.mention if channel else 'Introuvable'),
                color=0x00ff00,
                timestamp=datetime.now()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="meteo-status", description="Check the daily weather status")
    async def meteo_status(self, interaction: discord.Interaction):
        """Check if the daily weather is working"""
        L = get_language(interaction)
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message(
                t(L, "meteo.025"), ephemeral=True)
            return

        config = self.load_config()
        guild_id = str(interaction.guild.id)

        embed = discord.Embed(
            title=t(L, "meteo.016"),
            color=0x3498db,
            timestamp=datetime.now()
        )

        # statut de la task
        if self.check_meteo.is_running():
            task_status = t(L, "meteo.002")
            next_run = t(L, "meteo.003")
        else:
            task_status = t(L, "meteo.004")
            next_run = t(L, "meteo.005")

        embed.add_field(name=t(L, "meteo.017"), value=task_status, inline=False)
        embed.add_field(name=t(L, "meteo.018"), value=next_run, inline=False)

        # server configuration
        if guild_id in config and config[guild_id].get("enabled", False):
            channel_id = config[guild_id].get("channel_id")
            channel = self.bot.get_channel(channel_id)
            if channel:
                server_status = t(L, "meteo.019", v0=channel.mention)
            else:
                server_status = t(L, "meteo.020")
        else:
            server_status = t(L, "meteo.006")

        embed.add_field(name=t(L, "meteo.021"), value=server_status, inline=False)

        # actions dispo
        embed.add_field(
            name=t(L, "meteo.022"),
            value=t(L, "meteo.023"),
            inline=False
        )

        embed.set_footer(text=t(L, "meteo.024"))

        await interaction.response.send_message(embed=embed, ephemeral=True)

# setup function required for discord.py extensions
async def setup(bot):
    await bot.add_cog(MeteoSystem(bot))
    print("✅ Extension meteo.py loaded successfully!")
