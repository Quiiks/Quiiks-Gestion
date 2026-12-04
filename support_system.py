import discord
from discord.ext import commands, tasks
from discord import app_commands
import json
import os
import asyncio
from datetime import datetime
import aiohttp
from io import BytesIO
from PIL import Image

from i18n import get_language, t, translate_view_labels

DEFAULT_IMAGE = "attachment://e3058a6c44fd4316bed10cae37d317ea.gif"

async def get_dominant_color(image_url: str):
    """Extract the dominant color from an image"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(image_url) as resp:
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
    return 0xf39c12  # orange par defaut pour les boosts

def create_support_notification_embed(user_mention: str, support_role_mention: str, status_type: str,
                                     image_url: str = None, removal_reason: str = None, lang="en"):
    """Creates an embed for support notifications"""

    if status_type == "gained":
        embed = discord.Embed(
            title=t(lang, "support_system.010"),
            description=t(lang, "support_system.011", v0=user_mention),
            color=0x9b59b6
        )
        embed.add_field(
            name=t(lang, "support_system.012"),
            value=t(lang, "support_system.013", v0=support_role_mention),
            inline=False
        )
    else:  # status_type == "lost" -> le cas perdu
        # context-aware removal reason
        if removal_reason == "disconnect":
            reason_text = t(lang, "support_system.005")
        elif removal_reason == "self-removal":
            reason_text = t(lang, "support_system.014")
        elif removal_reason == "status modified":
            reason_text = t(lang, "support_system.041")
        else:
            reason_text = t(lang, "support_system.041")

        embed = discord.Embed(
            title=t(lang, "support_system.015"),
            description=t(lang, "support_system.016", v0=user_mention, v1=reason_text),
            color=0xe74c3c
        )
        embed.add_field(
            name=t(lang, "rank_system.106"),
            value=t(lang, "support_system.017", v0=support_role_mention),
            inline=False
        )

    # ajoute l'image si fournie
    if image_url and image_url != DEFAULT_IMAGE:
        embed.set_thumbnail(url=image_url)

    embed.timestamp = datetime.utcnow()
    return embed

async def create_booster_notification_embed(user_mention: str, boost_role_mention: str, old_boost_role_mention: str = None,
                                     notification_type: str = "gained", image_url: str = None, lang="en"):
    """Creates an embed for boost notifications with color extracted from the image"""

    # extract the dominant color from the image
    embed_color = 0xf39c12  # couleur par defaut
    if image_url and image_url != DEFAULT_IMAGE:
        try:
            embed_color = await get_dominant_color(image_url)
        except:
            pass

    if notification_type == "gained":
        embed = discord.Embed(
            title=t(lang, "support_system.018"),
            description=t(lang, "support_system.019", v0=user_mention),
            color=embed_color
        )

        reward_text = t(lang, "support_system.001", v0=boost_role_mention)
        if old_boost_role_mention:
            reward_text += t(lang, "support_system.006", v0=old_boost_role_mention)
        else:
            reward_text += t(lang, "support_system.007")
        reward_text += t(lang, "support_system.002")

        embed.add_field(name=t(lang, "support_system.012"), value=reward_text, inline=False)

    else:  # notification_type == "lost"
        embed = discord.Embed(
            title=t(lang, "support_system.020"),
            description=t(lang, "support_system.021", v0=user_mention),
            color=0xe74c3c
        )

        info_text = t(lang, "support_system.003", v0=boost_role_mention)
        if old_boost_role_mention:
            info_text += t(lang, "support_system.008", v0=old_boost_role_mention)
        info_text += t(lang, "support_system.004")

        embed.add_field(name=t(lang, "rank_system.106"), value=info_text, inline=False)

    # ajoute l'image si fournie
    if image_url and image_url != DEFAULT_IMAGE:
        embed.set_thumbnail(url=image_url)

    embed.timestamp = datetime.utcnow()
    return embed

class ChannelRoleModal(discord.ui.Modal):
    """Modal to configure the channel and the role"""
    def __init__(self, current_config: dict, lang="en"):
        super().__init__(title=t(lang, "support_system.022"), timeout=300)

        self.channel_id = discord.ui.TextInput(
            label=t(lang, "support_system.023"),
            placeholder="123456789012345678",
            required=True,
            default=str(current_config.get("channel_id", "")) if current_config.get("channel_id") else "",
            max_length=20
        )
        self.add_item(self.channel_id)

        self.role_id = discord.ui.TextInput(
            label=t(lang, "support_system.024"),
            placeholder="123456789012345678",
            required=True,
            default=str(current_config.get("role_id", "")) if current_config.get("role_id") else "",
            max_length=20
        )
        self.add_item(self.role_id)

class KeywordsModal(discord.ui.Modal):
    """Modal to configure the keywords"""
    def __init__(self, current_config: dict, lang="en"):
        super().__init__(title=t(lang, "support_system.025"), timeout=300)

        current_keywords = current_config.get("keywords", [])
        keywords_text = ", ".join(current_keywords) if current_keywords else ""

        self.keywords = discord.ui.TextInput(
            label=t(lang, "support_system.026"),
            style=discord.TextStyle.paragraph,
            placeholder=t(lang, "support_system.027"),
            required=True,
            default=keywords_text,
            max_length=1000
        )
        self.add_item(self.keywords)

class ImageModal(discord.ui.Modal):
    """Modal to configure the notification image"""
    def __init__(self, current_config: dict, lang="en"):
        super().__init__(title=t(lang, "support_system.028"), timeout=300)

        self.image_url = discord.ui.TextInput(
            label=t(lang, "support_system.029"),
            placeholder="https://example.com/image.gif",
            required=False,
            default=current_config.get("image_url", ""),
            max_length=2000
        )
        self.add_item(self.image_url)

class BoosterRolesModal(discord.ui.Modal):
    """Modal to configure the boost roles"""
    def __init__(self, current_config: dict, lang="en"):
        super().__init__(title=t(lang, "support_system.030"), timeout=300)

        self.boost_role_id = discord.ui.TextInput(
            label=t(lang, "support_system.031"),
            placeholder="123456789012345678",
            required=True,
            default=str(current_config.get("boost_role_id", "")) if current_config.get("boost_role_id") else "",
            max_length=20
        )
        self.add_item(self.boost_role_id)

        self.old_boost_role_id = discord.ui.TextInput(
            label=t(lang, "support_system.032"),
            placeholder="123456789012345678",
            required=False,
            default=str(current_config.get("old_boost_role_id", "")) if current_config.get("old_boost_role_id") else "",
            max_length=20
        )
        self.add_item(self.old_boost_role_id)

        self.boost_channel_id = discord.ui.TextInput(
            label=t(lang, "support_system.033"),
            placeholder=t(lang, "support_system.034"),
            required=False,
            default=str(current_config.get("boost_channel_id", "")) if current_config.get("boost_channel_id") else "",
            max_length=20
        )
        self.add_item(self.boost_channel_id)

class SupportConfigView(discord.ui.View):
    """View for the support system configuration"""

    def __init__(self, config: dict, guild_id: str, cog, lang="en"):
        super().__init__(timeout=300)
        self.config = config
        self.guild_id = guild_id
        self.cog = cog
        self.lang = lang
        translate_view_labels(self, lang, {
            "🔧 Channel & Role": "support_system.084",
            "🔧 Channel & Role": "support_system.078",
            "🔍 Keywords": "support_system.050",
            "🖼️ Notification image": "support_system.079",
            "🚀 Boost Roles": "support_system.080",
            "👁️ View config": "support_system.081",
            "🔍 Scan all members": "support_system.082",
            "❌ Disable": "support_system.083",
        })

    @discord.ui.button(label="🔧 Channel & Role", style=discord.ButtonStyle.primary)
    async def configure_channel_role(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Configure the channel and the role"""
        L = self.lang
        current_config = self.config.get(self.guild_id, {})
        modal = ChannelRoleModal(current_config, L)

        async def modal_callback(modal_interaction: discord.Interaction):
            try:
                channel_id = int(modal.channel_id.value.strip()) if modal.channel_id.value.strip() else None
                role_id = int(modal.role_id.value.strip()) if modal.role_id.value.strip() else None
            except ValueError:
                await modal_interaction.response.send_message(
                    t(L, "support_system.073"), ephemeral=True)
                return

            channel = modal_interaction.guild.get_channel(channel_id) if channel_id else None
            role = modal_interaction.guild.get_role(role_id) if role_id else None

            if not channel:
                await modal_interaction.response.send_message(
                    t(L, "support_system.064"), ephemeral=True)
                return
            if not role:
                await modal_interaction.response.send_message(
                    t(L, "annonce.026"), ephemeral=True)
                return

            if role.position >= modal_interaction.guild.me.top_role.position:
                await modal_interaction.response.send_message(
                    t(L, "support_system.065", v0=role.mention), ephemeral=True)
                return

            if self.guild_id not in self.config:
                self.config[self.guild_id] = {}

            self.config[self.guild_id].update({
                "channel_id": channel_id,
                "role_id": role_id,
                "enabled": True
            })
            self.cog.save_config(self.config)

            await modal_interaction.response.send_message(
                t(L, "support_system.042", v0=channel.mention, v1=role.mention), ephemeral=True)

        modal.on_submit = modal_callback
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🔍 Keywords", style=discord.ButtonStyle.secondary)
    async def configure_keywords(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Configure the keywords"""
        L = self.lang
        current_config = self.config.get(self.guild_id, {})
        modal = KeywordsModal(current_config, L)

        async def modal_callback(modal_interaction: discord.Interaction):
            keywords = [kw.strip() for kw in modal.keywords.value.split(',') if kw.strip()]

            if self.guild_id not in self.config:
                self.config[self.guild_id] = {}

            self.config[self.guild_id]["keywords"] = keywords
            self.cog.save_config(self.config)

            await modal_interaction.response.send_message(
                t(L, "support_system.043", v0=', '.join(keywords)), ephemeral=True)

        modal.on_submit = modal_callback
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🖼️ Notification image", style=discord.ButtonStyle.secondary)
    async def configure_image(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Configure the image"""
        L = self.lang
        current_config = self.config.get(self.guild_id, {})
        modal = ImageModal(current_config, L)

        async def modal_callback(modal_interaction: discord.Interaction):
            image_url = modal.image_url.value.strip() if modal.image_url.value else DEFAULT_IMAGE

            if self.guild_id not in self.config:
                self.config[self.guild_id] = {}

            self.config[self.guild_id]["image_url"] = image_url
            self.cog.save_config(self.config)

            await modal_interaction.response.send_message(
                t(L, "support_system.044", v0=image_url), ephemeral=True)

        modal.on_submit = modal_callback
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🚀 Boost Roles", style=discord.ButtonStyle.secondary)
    async def configure_boost_roles(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Configure the boost roles"""
        L = self.lang
        current_config = self.config.get(self.guild_id, {})
        modal = BoosterRolesModal(current_config, L)

        async def modal_callback(modal_interaction: discord.Interaction):
            try:
                boost_role_id = int(modal.boost_role_id.value.strip()) if modal.boost_role_id.value.strip() else None
                old_boost_role_id = int(modal.old_boost_role_id.value.strip()) if modal.old_boost_role_id.value.strip() else None
                boost_channel_id = int(modal.boost_channel_id.value.strip()) if modal.boost_channel_id.value.strip() else None
            except ValueError:
                await modal_interaction.response.send_message(
                    t(L, "support_system.073"), ephemeral=True)
                return

            boost_role = modal_interaction.guild.get_role(boost_role_id) if boost_role_id else None
            old_boost_role = modal_interaction.guild.get_role(old_boost_role_id) if old_boost_role_id else None
            boost_channel = modal_interaction.guild.get_channel(boost_channel_id) if boost_channel_id else None

            if not boost_role:
                await modal_interaction.response.send_message(
                    t(L, "support_system.066"), ephemeral=True)
                return

            if old_boost_role_id and not old_boost_role:
                await modal_interaction.response.send_message(
                    t(L, "support_system.067"), ephemeral=True)
                return

            if boost_channel_id and not boost_channel:
                await modal_interaction.response.send_message(
                    t(L, "support_system.068"), ephemeral=True)
                return

            if self.guild_id not in self.config:
                self.config[self.guild_id] = {}

            self.config[self.guild_id].update({
                "boost_role_id": boost_role_id,
                "old_boost_role_id": old_boost_role_id,
                "boost_channel_id": boost_channel_id
            })
            self.cog.save_config(self.config)

            msg = t(L, "support_system.009", v0=boost_role.mention)
            if old_boost_role:
                msg += t(L, "support_system.035", v0=old_boost_role.mention)
            if boost_channel:
                msg += t(L, "support_system.036", v0=boost_channel.mention)

            await modal_interaction.response.send_message(msg, ephemeral=True)

        modal.on_submit = modal_callback
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="👁️ View config", style=discord.ButtonStyle.success)
    async def view_config(self, interaction: discord.Interaction, button: discord.ui.Button):
        """View the current configuration"""
        L = self.lang
        current_config = self.config.get(self.guild_id, {})
        not_configured = t(L, "records_system.042")
        if not current_config.get("enabled", False):
            embed = discord.Embed(
                title=t(L, "support_system.045"),
                description=t(L, "support_system.046"),
                color=0xff0000
            )
        else:
            embed = discord.Embed(
                title=t(L, "support_system.047"),
                color=0x0099ff
            )

            # channel
            channel = self.cog.bot.get_channel(current_config.get("channel_id"))
            embed.add_field(name=t(L, "support_system.048"),
                            value=channel.mention if channel else not_configured, inline=True)

            # salon boost
            boost_channel_id = current_config.get("boost_channel_id")
            if boost_channel_id:
                boost_channel = self.cog.bot.get_channel(boost_channel_id)
                embed.add_field(name=t(L, "support_system.069"),
                                value=boost_channel.mention if boost_channel else t(L, "role_embed_system.048"),
                                inline=True)
            else:
                embed.add_field(name=t(L, "support_system.069"),
                                value=t(L, "support_system.070"), inline=True)

            # role
            role = interaction.guild.get_role(current_config.get("role_id"))
            embed.add_field(name=t(L, "support_system.049"),
                            value=role.mention if role else not_configured, inline=True)

            # mots-cles
            keywords = current_config.get("keywords", [])
            embed.add_field(
                name=t(L, "support_system.050"),
                value="\n".join([f"• `{kw}`" for kw in keywords]) if keywords else not_configured,
                inline=False
            )

            # image
            image_url = current_config.get("image_url")
            embed.add_field(name=t(L, "support_system.051"),
                            value=t(L, "support_system.071") if image_url else not_configured, inline=True)

            # roles boost
            boost_role = interaction.guild.get_role(current_config.get("boost_role_id"))
            embed.add_field(name=t(L, "support_system.052"),
                            value=boost_role.mention if boost_role else not_configured, inline=True)

            old_boost_role = interaction.guild.get_role(current_config.get("old_boost_role_id"))
            embed.add_field(name=t(L, "support_system.053"),
                            value=old_boost_role.mention if old_boost_role else not_configured, inline=True)

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🔍 Scan all members", style=discord.ButtonStyle.secondary, row=1)
    async def scan_all_members(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Scan all online members"""
        L = self.lang
        await interaction.response.defer(ephemeral=True)
        count = await self.cog.scan_all_online_members(interaction.guild)
        embed = discord.Embed(
            title=t(L, "support_system.037"),
            description=t(L, "support_system.038", v0=count),
            color=0x00ff00
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @discord.ui.button(label="❌ Disable", style=discord.ButtonStyle.danger, row=1)
    async def disable_system(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Disable the system"""
        L = self.lang
        if self.guild_id in self.config:
            self.config[self.guild_id]["enabled"] = False
            self.cog.save_config(self.config)
            embed = discord.Embed(
                title=t(L, "support_system.045"),
                description=t(L, "support_system.054"),
                color=0xff0000
            )
        else:
            embed = discord.Embed(
                title=t(L, "support_system.055"),
                description=t(L, "support_system.056"),
                color=0x0099ff
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

class SupportSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/support_config.json"
        self.ensure_config_exists()
        self.check_support_status.start()
        print("🛡️ Support system initialized")

    def ensure_config_exists(self):
        """Create the configuration file if it does not exist"""
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(self.config_file):
            default_config = {}
            with open(self.config_file, 'w') as f:
                json.dump(default_config, f, indent=2)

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

    @app_commands.command(name="support-config", description="🛡️ Interactive configuration of the support system")
    async def support_config(self, interaction: discord.Interaction, channel: discord.TextChannel = None, role: discord.Role = None):
        """Interactive configuration of the support system"""
        L = get_language(interaction)

        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message(
                t(L, "meteo.025"), ephemeral=True)
            return

        config = self.load_config()
        guild_id = str(interaction.guild.id)

        # quick configuration if channel and role provided
        if channel and role:
            # check les perms du bot
            if role.position >= interaction.guild.me.top_role.position:
                await interaction.response.send_message(
                    t(L, "support_system.072", v0=role.mention),
                    ephemeral=True
                )
                return

            if guild_id not in config:
                config[guild_id] = {}

            config[guild_id].update({
                "enabled": True,
                "channel_id": channel.id,
                "role_id": role.id,
                "keywords": ["/Hayano", "Hayano"],  # default keywords
                "last_check": {}
            })

            self.save_config(config)

            embed = discord.Embed(
                title=t(L, "support_system.057"),
                description=t(L, "support_system.058"),
                color=0x00ff00
            )
            embed.add_field(name=t(L, "support_system.059"), value=channel.mention, inline=True)
            embed.add_field(name=t(L, "massdm.013"), value=role.mention, inline=True)
            embed.add_field(name=t(L, "support_system.050"), value="• `/Hayano`\n• `Hayano`", inline=False)
            embed.add_field(name=t(L, "support_system.060"),
                            value=t(L, "support_system.061"), inline=False)

            await interaction.response.send_message(embed=embed)
            return

        # interface interactive
        embed = discord.Embed(
            title=t(L, "support_system.039"),
            description=t(L, "support_system.040"),
            color=0x0099ff
        )

        current_config = config.get(guild_id, {})
        if current_config.get("enabled"):
            channel_obj = self.bot.get_channel(current_config.get("channel_id"))
            role_obj = interaction.guild.get_role(current_config.get("role_id"))

            embed.add_field(
                name=t(L, "support_system.062"),
                value=t(L, "support_system.063", v0=channel_obj.mention if channel_obj else '❌ Not found', v1=role_obj.mention if role_obj else '❌ Not found', v2=channel_obj.mention if channel_obj else '❌ Introuvable', v3=role_obj.mention if role_obj else '❌ Introuvable'),
                inline=False
            )
        else:
            embed.add_field(
                name=t(L, "records_system.040"),
                value=t(L, "records_system.042"),
                inline=False
            )

        view = SupportConfigView(config, guild_id, self, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    async def scan_all_online_members(self, guild):
        """Scan all online members to detect support"""
        try:
            config = self.load_config()
            guild_id = str(guild.id)

            if guild_id not in config or not config[guild_id].get("enabled", False):
                return 0

            guild_config = config[guild_id]
            channel = self.bot.get_channel(guild_config.get("channel_id"))
            role = guild.get_role(guild_config.get("role_id"))
            keywords = guild_config.get("keywords", [])

            if not all([channel, role, keywords]):
                return 0

            print(f"🔍 Scanning all online members on {guild.name}...")

            checked_count = 0
            online_members = [member for member in guild.members
                            if not member.bot and member.status != discord.Status.offline]

            print(f"📊 {len(online_members)} online members detected")

            for member in online_members:
                try:
                    await self.check_single_member_support(member, "automatic scan")
                    checked_count += 1

                    # small delay to avoid rate limiting
                    if checked_count % 50 == 0:
                        await asyncio.sleep(1)

                except Exception as e:
                    print(f"Error scanning member {member.display_name}: {e}")

            print(f"✅ Scan completed: {checked_count} members checked")
            return checked_count

        except Exception as e:
            print(f"General scan error: {e}")
            return 0

    @tasks.loop(minutes=5)
    async def check_support_status(self):
        """Periodic status check (every 5 minutes)"""
        try:
            for guild in self.bot.guilds:
                if guild.unavailable:
                    continue

                config = self.load_config()
                guild_id = str(guild.id)

                if guild_id not in config or not config[guild_id].get("enabled", False):
                    continue

                # scan tous les membres en ligne de temps en temps
                await self.scan_all_online_members(guild)

        except Exception as e:
            print(f"Periodic check error: {e}")

    @check_support_status.before_loop
    async def before_check_support_status(self):
        """Wait for the bot to be ready before starting the loop"""
        await self.bot.wait_until_ready()

    async def detect_support_in_member(self, member, keywords, debug_mode=False, server_tag=None):
        """Detect if a member supports the server (custom status only)"""

        if debug_mode:
            print(f"🔍 Checking CUSTOM STATUS for {member.display_name} ({member.id})")
            print(f"   📝 Configured keywords: {keywords}")
            print(f"   🎯 Available activities: {len(member.activities)}")

        # check custom status only
        for i, activity in enumerate(member.activities):
            if debug_mode:
                print(f"   🎯 Activity {i+1}: {type(activity).__name__}")

            # status custom (CustomActivity)
            if isinstance(activity, discord.CustomActivity) and getattr(activity, "name", None):
                status_text = activity.name
                if debug_mode:
                    print(f"   💜 STATUS FOUND: '{status_text}'")

                # check each keyword
                for keyword in keywords:
                    if keyword.lower() in status_text.lower():
                        if debug_mode:
                            print(f"   ✅ STATUS MATCH: '{keyword}' detected!")
                        return ("status", status_text)
                    elif debug_mode:
                        print(f"   ❌ '{keyword}' not found in status")

        if debug_mode:
            print(f"   ❌ No custom status with keywords detected")

        # check simple des noms (backup)
        if debug_mode:
            print(f"   📝 Final check in names...")

        # check the keywords in the names (simple fallback)
        for keyword in keywords:
            # dans le display name
            if keyword.lower() in member.display_name.lower():
                if debug_mode:
                    print(f"   ✅ NAME MATCH: '{keyword}' found in display_name!")
                return ("display_name", member.display_name)

            # in the username
            if keyword.lower() in member.name.lower():
                if debug_mode:
                    print(f"   ✅ NAME MATCH: '{keyword}' found in username!")
                return ("username", member.name)

        # log final
        if debug_mode:
            print(f"   ❌ FINAL RESULT: No support content found for {member.display_name}")
            print(f"   📊 Only the custom status and names were checked")

        return False

    async def check_single_member_support(self, member, trigger_reason="change detected"):
        """Check a SINGLE member on an event"""
        try:
            guild_id = str(member.guild.id)
            config = self.load_config()
            guild_config = config.get(guild_id, {})

            if not guild_config.get("enabled", False):
                return

            channel = self.bot.get_channel(guild_config.get("channel_id"))
            role = member.guild.get_role(guild_config.get("role_id"))
            keywords = guild_config.get("keywords", [])

            if not all([channel, role, keywords]):
                return

            debug_mode = guild_config.get("debug", False)
            if debug_mode:
                print(f"🔍 Event-based check of {member.display_name} - Reason: {trigger_reason}")

            # detect support ONLY for this member
            support_result = await self.detect_support_in_member(
                member, keywords, debug_mode, guild_config.get("server_tag")
            )
            has_support = bool(support_result)
            support_type, support_content = support_result if support_result else (None, None)

            # gere l'ajout/retrait du role
            member_has_role = role in member.roles
            last_check = guild_config.get("last_check", {})
            member_id = str(member.id)
            member_last_status = last_check.get(member_id, False)

            if debug_mode:
                print(f"   📊 State: Support={has_support}, Role={member_has_role}, LastStatus={member_last_status}")
                if support_result:
                    print(f"   🔍 Support detected: Type='{support_type}', Content='{support_content}'")

            if has_support and not member_has_role:
                # give the role
                try:
                    await member.add_roles(role, reason=f"Support detected - {trigger_reason}")
                    print(f"✅ Role assigned to {member.display_name} (type: {support_type}) - {trigger_reason}")
                    await self.send_support_notification(channel, member, support_type, support_content, "gained", guild_config)

                    last_check[member_id] = True
                except discord.Forbidden:
                    print(f"❌ Unable to assign the role to {member.display_name}")

            elif not has_support and member_has_role and member_last_status:
                # double check avant de retirer le role
                await asyncio.sleep(2)
                support_result_recheck = await self.detect_support_in_member(
                    member, keywords, debug_mode, guild_config.get("server_tag")
                )

                if not support_result_recheck:
                    try:
                        await member.remove_roles(role, reason=t(member.guild, "support_system.085", v0=trigger_reason))
                        print(f"➖ Role removed from {member.display_name} - {trigger_reason}")
                        # determine the removal reason for the notification
                        removal_reason = None
                        if "disconnect" in trigger_reason.lower():
                            removal_reason = "disconnect"
                        elif "self" in trigger_reason.lower() or "removed" in trigger_reason.lower():
                            removal_reason = "self-removal"
                        elif "status" in trigger_reason.lower():
                            removal_reason = "status modified"
                        await self.send_support_notification(channel, member, "removed", "", "lost", guild_config, removal_reason=removal_reason)

                        last_check[member_id] = False
                    except discord.Forbidden:
                        print(f"❌ Unable to remove the role from {member.display_name}")
                else:
                    last_check[member_id] = True

            # sauvegarde le status
            last_check[member_id] = has_support
            guild_config["last_check"] = last_check
            config[guild_id] = guild_config
            self.save_config(config)

        except Exception as e:
            print(f"Error in check_single_member_support for {member.display_name}: {e}")

    async def send_support_notification(self, channel, member, support_type, content, action, guild_config=None, removal_reason=None):
        """Send a notification with the new embed system"""
        try:
            L = get_language(member.guild)
            config = self.load_config()
            guild_id = str(member.guild.id)
            guild_config = config.get(guild_id, {})

            # retrieve the configured role
            role = member.guild.get_role(guild_config.get("role_id"))
            role_mention = role.mention if role else "@supportrole"

            # recup l'URL de l'image configuree
            image_url = guild_config.get("image_url")
            if not image_url:
                image_url = DEFAULT_IMAGE  # default image

            # cree l'embed de notification
            user_mention = f"@{member.display_name}"  # display the name without ping
            embed = create_support_notification_embed(user_mention, role_mention, action, image_url, removal_reason, L)

            # envoie le message avec l'embed
            await channel.send(embed=embed)

        except Exception as e:
            print(f"Notification sending error: {e}")

    # ===== LISTENERS POUR LA DETECTION EN TEMPS REEL =====

    @commands.Cog.listener()
    async def on_user_update(self, before, after):
        """Detect global user changes (username, global name)"""
        try:
            config = self.load_config()

            # if the username or global name changed
            username_changed = before.name != after.name
            global_name_changed = getattr(before, 'global_name', None) != getattr(after, 'global_name', None)

            if not (username_changed or global_name_changed):
                return

            # check tous les serveurs ou ce user est membre
            for guild in self.bot.guilds:
                guild_id = str(guild.id)
                if guild_id not in config or not config[guild_id].get("enabled", False):
                    continue

                member = guild.get_member(after.id)
                if not member:
                    continue

                guild_config = config[guild_id]
                keywords = guild_config.get("keywords", [])
                debug_mode = guild_config.get("debug", False)

                if not keywords:
                    continue

                if debug_mode:
                    print(f"🌐 Global user change for {after.display_name}:")
                    if username_changed:
                        print(f"   - Username: '{before.name}' → '{after.name}'")
                    if global_name_changed:
                        print(f"   - Global name: '{getattr(before, 'global_name', None)}' → '{getattr(after, 'global_name', None)}'")

                # immediate check
                await self.check_single_member_support(member, "global user change")

        except Exception as e:
            print(f"on_user_update error: {e}")

    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        """Detect boost changes AND nickname/display name changes"""
        try:
            # ignore les bots
            if after.bot:
                return

            config = self.load_config()
            guild_id = str(after.guild.id)

            if guild_id not in config or not config[guild_id].get("enabled", False):
                return

            guild_config = config[guild_id]
            keywords = guild_config.get("keywords", [])
            debug_mode = guild_config.get("debug", False)
            L = get_language(after.guild)

            # === handling boost changes ===
            if hasattr(before, 'premium_since') and hasattr(after, 'premium_since'):
                before_boosting = before.premium_since is not None
                after_boosting = after.premium_since is not None

                if before_boosting != after_boosting:
                    # check que les roles boost sont configures
                    boost_role_id = guild_config.get("boost_role_id")
                    if boost_role_id:
                        boost_role = after.guild.get_role(boost_role_id)
                        if boost_role:
                            old_boost_role_id = guild_config.get("old_boost_role_id")
                            old_boost_role = after.guild.get_role(old_boost_role_id) if old_boost_role_id else None

                            # use the boost channel if configured, otherwise use the default support channel
                            boost_channel_id = guild_config.get("boost_channel_id")
                            if boost_channel_id:
                                channel = self.bot.get_channel(boost_channel_id)
                            else:
                                channel_id = guild_config.get("channel_id")
                                channel = self.bot.get_channel(channel_id) if channel_id else None

                            if channel:
                                image_url = guild_config.get("image_url", DEFAULT_IMAGE)

                                if after_boosting and not before_boosting:
                                    # nouveau boost
                                    print(f"💎 [BOOST DETECTED via on_member_update] {after.display_name} boosts {after.guild.name}")
                                    try:
                                        await after.add_roles(boost_role, reason=t(after.guild, "support_system.086"))
                                        if old_boost_role:
                                            await after.add_roles(old_boost_role, reason=t(after.guild, "support_system.091"))

                                        # send the boost notification
                                        boost_embed = await create_booster_notification_embed(
                                            user_mention=f"<@{after.id}>",
                                            boost_role_mention=boost_role.mention,
                                            old_boost_role_mention=old_boost_role.mention if old_boost_role else None,
                                            notification_type="gained",
                                            image_url=image_url,
                                            lang=L
                                        )

                                        await channel.send(embed=boost_embed)
                                        print(f"🚀 {after.display_name} started boosting in {after.guild.name}")

                                    except Exception as e:
                                        print(f"Error while assigning the booster role: {e}")

                                elif before_boosting and not after_boosting:
                                    # boost retire
                                    try:
                                        await after.remove_roles(boost_role, reason=t(after.guild, "support_system.087"))
                                        # do not remove the old booster role, it is for life

                                        # envoie la notif de unboost
                                        boost_embed = await create_booster_notification_embed(
                                            user_mention=f"<@{after.id}>",
                                            boost_role_mention=boost_role.mention,
                                            old_boost_role_mention=old_boost_role.mention if old_boost_role else None,
                                            notification_type="lost",
                                            image_url=image_url,
                                            lang=L
                                        )

                                        await channel.send(embed=boost_embed)
                                        print(f"💔 {after.display_name} stopped boosting in {after.guild.name}")

                                    except Exception as e:
                                        print(f"Error while removing the booster role: {e}")

            # === GESTION DES CHANGEMENTS DE NOM/PSEUDO POUR LE SUPPORT ===
            if not keywords:
                return

            changes_detected = False
            trigger_reasons = []

            # check name/nickname changes
            if before.nick != after.nick:
                changes_detected = True
                trigger_reasons.append("nickname")
                if debug_mode:
                    print(f"🏷️ Nickname change: '{before.nick}' → '{after.nick}'")

            if before.display_name != after.display_name:
                changes_detected = True
                trigger_reasons.append("display name")
                if debug_mode:
                    print(f"🏷️ Display name change: '{before.display_name}' → '{after.display_name}'")

            # si des changements de nom sont detectes, on check le support
            if changes_detected:
                if debug_mode:
                    print(f"🔄 Name changes detected for {after.display_name}: {', '.join(trigger_reasons)}")

                await self.check_single_member_support(after, f"change {'/'.join(trigger_reasons)}")

        except Exception as e:
            print(f"on_member_update error: {e}")

    @commands.Cog.listener()
    async def on_presence_update(self, before, after):
        """Detect custom status changes - FIXED VERSION"""
        try:
            # ignore bots
            if after.bot:
                return

            # recup le membre du serveur
            member = after  # after is already a member object

            config = self.load_config()
            guild_id = str(member.guild.id)

            if guild_id not in config or not config[guild_id].get("enabled", False):
                return

            guild_config = config[guild_id]
            keywords = guild_config.get("keywords", [])
            debug_mode = guild_config.get("debug", False)

            if not keywords:
                return

            if debug_mode:
                print(f"💜 PRESENCE UPDATE: {member.display_name}")
                print(f"   📊 Activities: {len(member.activities)}")

            # check chaque activite - EXACTEMENT comme dans l'ancien code
            support_detected = False
            status_content = None

            for activity in member.activities:
                if isinstance(activity, discord.CustomActivity) and activity.name:
                    status_text = activity.name.lower()

                    if debug_mode:
                        print(f"   💜 Custom Status found: '{activity.name}'")

                    # check each keyword
                    for keyword in keywords:
                        if keyword.lower() in status_text:
                            if debug_mode:
                                print(f"   ✅ MATCH! Keyword '{keyword}' found in status: {activity.name}")

                            support_detected = True
                            status_content = activity.name
                            break

                    if support_detected:
                        break

                    if debug_mode:
                        print(f"   ❌ No keyword found in '{activity.name}'")

            if debug_mode:
                print(f"   📊 Support detected: {support_detected}")

            # gere l'ajout/retrait du role
            await self.handle_status_support_change(member, support_detected, status_content, guild_config)

        except Exception as e:
            print(f"on_presence_update error: {e}")

    async def handle_status_support_change(self, member, support_detected, status_content, guild_config):
        """Handle support changes based on status"""
        try:
            L = get_language(member.guild)
            channel = self.bot.get_channel(guild_config.get("channel_id"))
            role = member.guild.get_role(guild_config.get("role_id"))

            if not all([channel, role]):
                return

            member_has_role = role in member.roles
            debug_mode = guild_config.get("debug", False)

            if debug_mode:
                print(f"   📊 State: Support={support_detected}, Role={member_has_role}")

            if support_detected and not member_has_role:
                # give the role
                try:
                    await member.add_roles(role, reason=t(L, "support_system.088"))
                    print(f"✅ Support role assigned to {member.display_name} for: {status_content}")
                    print(f"📢 Sending notification in channel {channel.name} (ID: {channel.id})")

                    # embed classique direct (LayoutView pas supporte sur cette version)
                    embed = discord.Embed(
                        title=t(L, "support_system.010"),
                        description=t(L, "support_system.011", v0=member.mention),
                        color=0x9b59b6
                    )
                    embed.add_field(
                        name=t(L, "support_system.074"),
                        value=f"```{status_content}```",
                        inline=False
                    )
                    embed.add_field(
                        name=t(L, "support_system.012"),
                        value=t(L, "support_system.075", v0=role.mention),
                        inline=False
                    )
                    embed.set_thumbnail(url=member.display_avatar.url)
                    embed.timestamp = datetime.utcnow()

                    await channel.send(embed=embed)
                    print(f"📨 Notification sent successfully in {channel.name}")

                except discord.Forbidden:
                    print(f"❌ Unable to assign the role to {member.display_name}")

            elif not support_detected and member_has_role:
                # remove the role
                try:
                    await member.remove_roles(role, reason=t(L, "support_system.089"))
                    print(f"➖ Support role removed from {member.display_name}")
                    print(f"📢 Sending removal notification in channel {channel.name} (ID: {channel.id})")

                    # embed classique direct
                    embed = discord.Embed(
                        title=t(L, "support_system.076"),
                        description=t(L, "support_system.077", v0=member.mention),
                        color=0xe74c3c
                    )
                    embed.set_thumbnail(url=member.display_avatar.url)
                    embed.timestamp = datetime.utcnow()

                    await channel.send(embed=embed)
                    print(f"📨 Removal notification sent successfully in {channel.name}")

                except discord.Forbidden:
                    print(f"❌ Unable to remove the role from {member.display_name}")

        except Exception as e:
            print(f"handle_status_support_change error: {e}")

    @commands.Cog.listener()
    async def on_message(self, message):
        """Detect Discord boost system messages"""
        try:
            # check if it's a boost system message
            if message.type == discord.MessageType.premium_guild_subscription:
                print(f"💎 [BOOST SYSTEM MESSAGE DETECTED] from {message.author} in {message.guild.name}")
                L = get_language(message.guild)

                config = self.load_config()
                guild_id = str(message.guild.id)

                if guild_id not in config or not config[guild_id].get("enabled", False):
                    print(f"⚠️ Support system not configured for {message.guild.name}")
                    return

                guild_config = config[guild_id]
                boost_role_id = guild_config.get("boost_role_id")

                if not boost_role_id:
                    print(f"⚠️ Boost role not configured for {message.guild.name}")
                    return

                member = message.author
                boost_role = message.guild.get_role(boost_role_id)
                old_boost_role_id = guild_config.get("old_boost_role_id") or guild_config.get("old_booster_role_id")
                old_boost_role = message.guild.get_role(old_boost_role_id) if old_boost_role_id else None

                # utilise le salon boost si configure
                boost_channel_id = guild_config.get("boost_channel_id")
                if boost_channel_id:
                    channel = self.bot.get_channel(boost_channel_id)
                else:
                    channel_id = guild_config.get("channel_id")
                    channel = self.bot.get_channel(channel_id) if channel_id else None

                if not all([boost_role, channel]):
                    print(f"⚠️ Incomplete configuration (role or channel missing)")
                    return

                # role assignment
                try:
                    if boost_role not in member.roles:
                        await member.add_roles(boost_role, reason=t(member.guild, "support_system.090"))
                        print(f"✅ Booster role assigned to {member.display_name}")

                    if old_boost_role and old_boost_role not in member.roles:
                        await member.add_roles(old_boost_role, reason=t(member.guild, "support_system.091"))
                        print(f"✅ Old Booster role assigned to {member.display_name}")
                except discord.Forbidden:
                    print(f"❌ Unable to assign the roles to {member.display_name} (permissions)")
                except Exception as e:
                    print(f"❌ Role assignment error: {e}")

                # envoie la notif de boost
                try:
                    image_url = guild_config.get("image_url", DEFAULT_IMAGE)

                    boost_embed = await create_booster_notification_embed(
                        user_mention=member.mention,
                        boost_role_mention=boost_role.mention,
                        old_boost_role_mention=old_boost_role.mention if old_boost_role else None,
                        notification_type="gained",
                        image_url=image_url,
                        lang=L
                    )

                    await channel.send(embed=boost_embed)
                    print(f"✅ Boost notification sent for {member.display_name}")
                except Exception as e:
                    print(f"❌ Notification sending error: {e}")
                    import traceback
                    traceback.print_exc()

        except Exception as e:
            print(f"❌ Critical error in on_message (boost): {e}")
            import traceback
            traceback.print_exc()

async def setup(bot):
    await bot.add_cog(SupportSystem(bot))
