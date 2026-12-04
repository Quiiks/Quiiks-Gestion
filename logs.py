import discord
from discord.ext import commands
from discord import app_commands
import json
import datetime
import os
import asyncio
from collections import defaultdict
import time

from i18n import get_language, t, translate_view_labels

# noms francais des types de logs (les cles sont les memes que LogsSystem.log_types)
LOG_TYPE_NAMES_FR = {
    "voice_logs": "🔊 Logs vocaux",
    "message_logs": "💬 Logs messages",
    "member_logs": "👥 Logs membres",
    "channel_logs": "📺 Logs salons",
    "role_logs": "🎭 Logs rôles",
    "server_logs": "🏠 Logs serveur",
    "mod_logs": "🔨 Logs modération",
    "invite_logs": "🔗 Logs invitations",
    "emoji_logs": "😀 Logs émojis",
    "webhook_logs": "🔌 Logs webhooks",
    "bot_usage_logs": "🤖 Logs utilisation du bot",
}


class LogsSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.logs_config_file = "data/logs_config.json"
        self.logs_config = self.load_logs_config()

        # ultra-responsive system for populated servers - no rate limit
        self.rate_limiter = defaultdict(lambda: defaultdict(float))
        self.rate_limit_duration = 0.0  # INSTANT - pas de delai

        # cache to store channel states to detect who moved them
        self.channel_cache = {}
        self.recent_actions = defaultdict(list)  # pour stocker les actions recentes par user

        # ANTI-SPAM : systeme pour eviter trop de recherches dans les audit logs
        self.audit_search_cooldown = defaultdict(float)  # cooldown par type d'event
        self.audit_cooldown_duration = 2.0  # 2 secondes de cooldown entre les recherches

        # ANTI-LOOP : systeme pour empecher le bot de detecter ses propres actions
        # uses a global bot variable to avoid loops
        self.pending_authorizations = {}  # autorisations en attente par salon

        # NEW: bot action tracking system
        self.bot_actions = {}  # pour suivre qui utilise le bot pour quoi

        # available log types (keys are stable ids, names are per language)
        self.log_types = {
            "voice_logs": "🔊 Voice Logs",
            "message_logs": "💬 Message Logs",
            "member_logs": "👥 Member Logs",
            "channel_logs": "📺 Channel Logs",
            "role_logs": "🎭 Role Logs",
            "server_logs": "🏠 Server Logs",
            "mod_logs": "🔨 Moderation Logs",
            "invite_logs": "🔗 Invite Logs",
            "emoji_logs": "😀 Emoji Logs",
            "webhook_logs": "🔌 Webhook Logs",
            "bot_usage_logs": "🤖 Bot Usage Logs"
        }

        print("🗂️ Log system initialized")

    def log_names(self, lang="en"):
        """Log type names in the given language"""
        return self.log_types if lang == "en" else {k: LOG_TYPE_NAMES_FR.get(k, v) for k, v in self.log_types.items()}

    async def _expire_authorization(self, channel_id):
        """Function to expire an authorization after 5 minutes"""
        await asyncio.sleep(300)  # 5 minutes
        if channel_id in self.pending_authorizations:
            del self.pending_authorizations[channel_id]

    def load_logs_config(self):
        """Load the logs configuration"""
        if not os.path.exists("data"):
            os.makedirs("data")

        if os.path.exists(self.logs_config_file):
            try:
                with open(self.logs_config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    print(f"✅ Log configuration loaded: {len(config)} server(s)")
                    return config
            except Exception as e:
                print(f"⚠️ Error loading logs config: {e}")

        print("📝 Creating new logs configuration")
        return {}

    def save_logs_config(self):
        """Save the logs configuration"""
        try:
            with open(self.logs_config_file, 'w', encoding='utf-8') as f:
                json.dump(self.logs_config, f, indent=2, ensure_ascii=False)
            print(f"💾 Log configuration saved")
        except Exception as e:
            print(f"❌ Error saving logs config: {e}")

    def get_log_channel(self, guild_id: int, log_type: str):
        """Get the log channel for a specific type"""
        guild_config = self.logs_config.get(str(guild_id), {})
        return guild_config.get(log_type)

    def set_log_channel(self, guild_id: int, log_type: str, channel_id: int):
        """Set the log channel for a specific type"""
        if str(guild_id) not in self.logs_config:
            self.logs_config[str(guild_id)] = {}

        self.logs_config[str(guild_id)][log_type] = channel_id
        self.save_logs_config()

    def should_log(self, guild_id: int, log_type: str, event_key: str) -> bool:
        """ALWAYS LOG - No rate limiting for populated servers"""
        return True  # INSTANT - no rate limiting

    def can_search_audit_logs(self, guild_id: int, action_type: str) -> bool:
        """Check if we can search audit logs (anti-spam)"""
        now = time.time()
        key = f"{guild_id}_{action_type}"

        if key in self.audit_search_cooldown:
            if now - self.audit_search_cooldown[key] < self.audit_cooldown_duration:
                return False  # trop tot, on skip la recherche

        self.audit_search_cooldown[key] = now
        return True

    async def send_log(self, guild, log_type: str, embed: discord.Embed, event_key: str = "default", ping_alert_role: bool = False):
        """Send an INSTANT log - Optimized for populated servers with optional alert role ping"""
        channel_id = self.get_log_channel(guild.id, log_type)
        if channel_id:
            channel = guild.get_channel(channel_id)
            if channel:
                try:
                    # prepare the message content
                    content = None

                    # si on doit ping le role d'alerte, on recup le role configure
                    if ping_alert_role:
                        guild_config = self.logs_config.get(str(guild.id), {})
                        alert_role_id = guild_config.get("alert_role")
                        if alert_role_id:
                            alert_role = guild.get_role(alert_role_id)
                            if alert_role:
                                content = f"🚨 {alert_role.mention}"

                    # send the message with or without ping
                    await channel.send(content=content, embed=embed)
                except discord.HTTPException as e:
                    if e.status == 429:  # rate limit discord seulement
                        try:
                            await asyncio.sleep(0.2)  # minimal wait
                            await channel.send(content=content, embed=embed)
                        except Exception:
                            pass  # ignore si ca passe pas
                except Exception:
                    pass
                except Exception:
                    pass

    def should_ping_alert_role(self, guild_id: int, log_type: str) -> bool:
        """Check if this log type should ping the alert role"""
        guild_config = self.logs_config.get(str(guild_id), {})
        ping_types = guild_config.get("ping_types", [])
        return log_type in ping_types

    def create_azuria_embed(self, title: str, color: int, user: discord.Member = None, lang="en"):
        """Create a full Azuria-style embed"""
        embed = discord.Embed(
            color=color,
            timestamp=datetime.datetime.utcnow()
        )

        if user:
            embed.set_author(
                name=f"{title}",
                icon_url=user.display_avatar.url
            )
            embed.add_field(
                name=t(lang, "logs.113"),
                value=f"{user.mention}\n({user.id})",
                inline=True
            )
        else:
            embed.set_author(name=title)

        return embed

    async def log_bot_action(self, guild, user, action, target=None, details=""):
        """Log an action performed via the bot - FULL VERSION FOR ALL ACTIONS"""
        try:
            L = get_language(guild) if not isinstance(guild, int) else get_language(guild)
            # log TOUJOURS les actions du bot, meme si pas configure
            # utilise bot_usage_logs si configure, sinon mod_logs
            try:
                log_channel = self.get_log_channel(guild.id if hasattr(guild, 'id') else guild, "bot_usage_logs")
                if not log_channel:
                    log_channel = self.get_log_channel(guild.id if hasattr(guild, 'id') else guild, "mod_logs")
            except Exception:
                log_channel = None

            if not log_channel:
                return  # no channel configured

            # couleurs selon le type d'action
            color_map = {
                "Ban": 0xff0000,
                "Unban": 0x00ff00,
                "Kick": 0xff7f00,
                "Timeout": 0xffa500,
                "Warn": 0xffff00,
                "Clear": 0x87ceeb,
                "Pin": 0x00ffff,
                "Unpin": 0x00bfff,
                "Nick": 0x9370db,
                "Lock": 0xff6347,
                "Unlock": 0x32cd32,
                "Role": 0xff69b4,
                "Voice": 0x8a2be2,
                "Config": 0x4169e1,
                "Ticket": 0x20b2aa,
                "Annonce": 0x1e90ff,
                "Giveaway": 0xffd700,
                "Level": 0x00ced1,
                "Automod": 0xff4500,
                "Welcome": 0x98fb98,
                "Meteo": 0x87cefa,
                "Stats": 0xdda0dd,
                "Say": 0xf0e68c,
                "Emoji": 0xffefd5,
                "Slowmode": 0xd2691e
            }

            # determine the color based on the action
            action_key = action.split()[0] if action else "Default"
            color = color_map.get(action_key, 0x00ff88)

            embed = discord.Embed(
                title=f"🤖 {action}",
                color=color,
                timestamp=datetime.datetime.utcnow()
            )

            # user qui fait l'action
            try:
                if hasattr(user, 'mention') and hasattr(user, 'name'):
                    user_info = f"{user.mention}\n`{user.name}"
                    if hasattr(user, 'discriminator') and user.discriminator != '0':
                        user_info += f"#{user.discriminator}"
                    user_info += f"`\nID: `{getattr(user, 'id', 'N/A')}`"
                elif hasattr(user, 'name'):
                    user_info = f"`{user.name}`\nID: `{getattr(user, 'id', 'N/A')}`"
                elif isinstance(user, int):
                    user_info = f"ID: `{user}`"
                else:
                    user_info = f"`{str(user)}`"

                embed.add_field(
                    name=t(L, "remove_sanctions.033"),
                    value=user_info,
                    inline=True
                )
            except Exception as user_error:
                # safe fallback if error while displaying the user
                embed.add_field(
                    name=t(L, "remove_sanctions.033"),
                    value=f"`{str(user)}`",
                    inline=True
                )

            # serveur
            try:
                if hasattr(guild, 'name') and hasattr(guild, 'id'):
                    guild_info = f"`{guild.name}`\nID: `{guild.id}`"
                elif isinstance(guild, int):
                    guild_info = f"ID: `{guild}`"
                else:
                    guild_info = f"`{str(guild)}`"

                embed.add_field(
                    name=t(L, "help_optimized.064"),
                    value=guild_info,
                    inline=True
                )
            except Exception as guild_error:
                # safe fallback if error while displaying the server
                embed.add_field(
                    name=t(L, "help_optimized.064"),
                    value=f"`{str(guild)}`",
                    inline=True
                )

            # cible de l'action (si y en a une)
            if target:
                try:
                    if hasattr(target, 'mention'):
                        # it's a user/member/role/channel
                        target_info = f"{target.mention}\n`{getattr(target, 'name', str(target))}"
                        if hasattr(target, 'discriminator'):
                            target_info += f"#{target.discriminator}"
                        target_info += f"`\nID: `{getattr(target, 'id', 'N/A')}`"
                    elif hasattr(target, 'name'):
                        # objet avec un nom mais pas de mention
                        target_info = f"`{target.name}`\nID: `{getattr(target, 'id', 'N/A')}`"
                    elif isinstance(target, int):
                        # it's a user/object ID
                        target_info = f"ID: `{target}`"
                    else:
                        # string ou autre
                        target_info = f"`{str(target)}`"

                    embed.add_field(
                        name=t(L, "logs.174"),
                        value=target_info,
                        inline=True
                    )
                except Exception as target_error:
                    # safe fallback if error while displaying the target
                    embed.add_field(
                        name=t(L, "logs.174"),
                        value=f"`{str(target)}`",
                        inline=True
                    )

            # details de l'action
            if details:
                # if the details are long, truncate them
                if len(details) > 1000:
                    details = details[:997] + "..."

                embed.add_field(
                    name=t(L, "logs.158"),
                    value=f"```\n{details}\n```",
                    inline=False
                )

            # ajoute un timestamp precis dans le footer
            footer_text = t(L, "logs.001", v0=datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3])
            try:
                icon_url = None
                if hasattr(user, 'avatar') and user.avatar:
                    icon_url = user.avatar.url

                embed.set_footer(text=footer_text, icon_url=icon_url)
            except Exception as footer_error:
                # fallback without icon if error
                embed.set_footer(text=footer_text)

            # envoie dans le bon salon
            if log_channel:
                try:
                    # get the appropriate guild object for get_channel
                    guild_obj = guild if hasattr(guild, 'get_channel') else None
                    if not guild_obj and hasattr(self.bot, 'get_guild'):
                        guild_id = guild.id if hasattr(guild, 'id') else guild
                        guild_obj = self.bot.get_guild(guild_id)

                    if guild_obj:
                        channel = guild_obj.get_channel(log_channel)
                        if channel:
                            await channel.send(embed=embed)
                except Exception as send_error:
                    print(f"Error sending bot action log: {send_error}")

        except Exception as e:
            # log silencieux pour pas casser les commandes
            print(f"Error logging bot action: {e}")

    def create_log_embed(self, title: str, description: str, color: int, user: discord.Member = None):
        """Create a standardized log embed"""
        embed = discord.Embed(
            title=title,
            description=description,
            color=color,
            timestamp=datetime.datetime.utcnow()
        )

        if user:
            embed.set_author(
                name=f"{user.display_name} ({user.id})",
                icon_url=user.display_avatar.url
            )

        return embed

    def safe_mention(self, obj, fallback="Unknown"):
        """Get a safe mention or a fallback if the object is None"""
        if obj is None:
            return fallback

        try:
            if hasattr(obj, 'mention'):
                return obj.mention
            elif hasattr(obj, 'name'):
                return f"#{obj.name}"
            else:
                return str(obj)
        except Exception:
            return fallback

    def safe_channel_info(self, channel, fallback="Channel deleted"):
        """Get channel information safely"""
        if channel is None:
            return fallback

        try:
            return f"{channel.mention}\n({channel.name})"
        except Exception:
            return fallback

    async def get_responsible_user(self, guild, action_type, target_id=None, limit=5, seconds_ago=30):
        """Get the user responsible for an action via audit logs"""
        if not self.can_search_audit_logs(guild.id, f"audit_{action_type.name}"):
            return None

        try:
            async for entry in guild.audit_logs(
                action=action_type,
                limit=limit,
                after=datetime.datetime.utcnow() - datetime.timedelta(seconds=seconds_ago)
            ):
                # if we are looking for a specific target
                if target_id:
                    if hasattr(entry, 'target') and entry.target and hasattr(entry.target, 'id'):
                        if entry.target.id == target_id:
                            return entry.user
                else:
                    # retourne le premier trouve
                    return entry.user
        except Exception as e:
            print(f"Error searching audit logs for {action_type}: {e}")

        return None

    # =================================================================
    # LOGS VOCAUX COMPLETS - style Azuria
    # =================================================================

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        """ULTRA-COMPLETE and INSTANT voice logs - Populated servers"""
        if member.bot:
            return

        guild = member.guild
        L = get_language(guild)

        # affiche tout tout de suite - pas de check
        changes = []

        # determine main action type and color
        main_action = ""
        color = 0x3498db

        if before.channel is None and after.channel is not None:
            main_action = t(L, "logs.002")
            color = 0x2ecc71
        elif before.channel is not None and after.channel is None:
            main_action = t(L, "logs.021")
            color = 0xe74c3c
        elif before.channel != after.channel:
            main_action = t(L, "logs.114")
            color = 0xf39c12
        else:
            main_action = t(L, "logs.115")
            color = 0x3498db

        # cree l'embed principal ultra detaille
        embed = self.create_azuria_embed(t(L, "logs.003"), color, member, L)
        embed.description = main_action

        # === channel information ===
        if before.channel is None and after.channel is not None:
            # CONNECT
            embed.add_field(
                name=t(L, "logs.116"),
                value=t(L, "logs.117", v0=after.channel.mention, v1=after.channel.name, v2=after.channel.id, v3=len(after.channel.members)),
                inline=True
            )
        elif before.channel is not None and after.channel is None:
            # DISCONNECT
            embed.add_field(
                name=t(L, "logs.159"),
                value=t(L, "logs.160", v0=before.channel.mention, v1=before.channel.name, v2=before.channel.id, v3=len(before.channel.members)),
                inline=True
            )
        elif before.channel != after.channel:
            # MOVE
            embed.add_field(
                name=t(L, "logs.159"),
                value=f"{before.channel.mention}\n`{before.channel.name}`",
                inline=True
            )
            embed.add_field(
                name=t(L, "logs.175"),
                value=t(L, "logs.176", v0=after.channel.mention, v1=after.channel.name, v2=len(after.channel.members)),
                inline=True
            )
        else:
            # SAME CHANNEL
            embed.add_field(
                name=t(L, "logs.177"),
                value=t(L, "logs.176", v0=after.channel.mention, v1=after.channel.name, v2=len(after.channel.members)),
                inline=True
            )

        # === ETAT INSTANTANE COMPLET ===
        # auto-mute (user mutes themselves)
        if before.self_mute != after.self_mute:
            if after.self_mute:
                status = t(L, "logs.022")
                action_text = "Auto-Mute: Enabled by user"
            else:
                status = t(L, "logs.023")
                action_text = "Auto-Mute: Disabled by user"
            embed.add_field(name=t(L, "logs.118"), value=status, inline=True)
            changes.append(action_text)

        # auto-deafen (user se deafen lui-meme)
        if before.self_deaf != after.self_deaf:
            if after.self_deaf:
                status = t(L, "logs.022")
                action_text = "Auto-Deafen: Enabled by user"
            else:
                status = t(L, "logs.024")
                action_text = "Auto-Deafen: Disabled by user"
            embed.add_field(name=t(L, "logs.119"), value=status, inline=True)
            changes.append(action_text)

        # INSTANT stream
        if before.self_stream != after.self_stream:
            if after.self_stream:
                status = t(L, "logs.025")
            else:
                status = t(L, "logs.026")
            embed.add_field(name=t(L, "logs.120"), value=status, inline=True)
            changes.append(f"Stream: {'Started' if after.self_stream else 'Stopped'}")

        # INSTANT camera
        if before.self_video != after.self_video:
            status = t(L, "logs.027") if after.self_video else t(L, "logs.028")
            embed.add_field(name=t(L, "logs.121"), value=status, inline=True)
            changes.append(f"Camera: {'Enabled' if after.self_video else 'Disabled'}")

        # === ETAT VOCAL COMPLET (TOUJOURS AFFICHE) ===
        current_state = []
        if after.channel:
            # etat actuel complet
            if after.self_mute:
                current_state.append(t(L, "logs.122"))
            if after.self_deaf:
                current_state.append(t(L, "logs.123"))
            if after.self_stream:
                current_state.append(t(L, "logs.120"))
            if after.self_video:
                current_state.append(t(L, "logs.121"))

            if not current_state:
                current_state.append(t(L, "logs.124"))

            embed.add_field(
                name=t(L, "logs.125"),
                value="\n".join(current_state),
                inline=False
            )

        # precise timestamp
        embed.set_footer(text=f"ID: {member.id} • {datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3]}")

        # ENVOI INSTANTANE - PAS DE RATE LIMIT
        await self.send_log(guild, "voice_logs", embed, f"voice_instant_{member.id}")

    # =================================================================
    # LOGS MESSAGES - style Azuria
    # =================================================================

    @commands.Cog.listener()
    async def on_message_delete(self, message):
        """Logs for deleted messages (Azuria style)"""
        if message.author.bot or not message.guild:
            return

        # avoid empty messages
        if not message.content and not message.attachments:
            return

        L = get_language(message.guild)
        embed = self.create_azuria_embed(t(L, "logs.004"), 0xe74c3c, message.author, L)

        # salon
        embed.add_field(
            name=t(L, "logs.029"),
            value=f"{message.channel.mention}\n({message.channel.id})",
            inline=True
        )

        # message content
        content = message.content[:1000] if message.content else t(L, "message_cleanup.013")
        embed.add_field(
            name=t(L, "logs.030"),
            value=f"```{content}```",
            inline=False
        )

        # pieces jointes
        if message.attachments:
            attachments_info = []
            for attachment in message.attachments[:5]:  # limit to 5
                attachments_info.append(f"📎 {attachment.filename}")

            embed.add_field(
                name=t(L, "logs.126"),
                value="\n".join(attachments_info),
                inline=True
            )

        # infos supplementaires
        embed.add_field(name=t(L, "logs.031"), value=message.id, inline=True)
        embed.set_footer(text=t(L, "logs.186", v0=message.author.id))

        await self.send_log(message.guild, "message_logs", embed, f"delete_{message.channel.id}")

    @commands.Cog.listener()
    async def on_message_edit(self, before, after):
        """Logs for edited messages (Azuria style)"""
        if before.author.bot or not before.guild or before.content == after.content:
            return

        # ignore minor edits
        if len(before.content) < 3 and len(after.content) < 3:
            return

        L = get_language(before.guild)
        embed = self.create_azuria_embed(t(L, "logs.005"), 0xf39c12, before.author, L)

        # salon
        embed.add_field(
            name=t(L, "logs.029"),
            value=f"{before.channel.mention}\n({before.channel.id})",
            inline=True
        )

        # link to the message
        embed.add_field(
            name=t(L, "logs.032"),
            value=t(L, "logs.033", v0=after.jump_url),
            inline=True
        )

        # avant/apres le contenu
        before_content = before.content[:500] if before.content else t(L, "logs.006")
        after_content = after.content[:500] if after.content else t(L, "logs.006")

        embed.add_field(
            name=t(L, "logs.034"),
            value=f"```{before_content}```",
            inline=False
        )

        embed.add_field(
            name=t(L, "logs.035"),
            value=f"```{after_content}```",
            inline=False
        )

        embed.add_field(name=t(L, "logs.031"), value=after.id, inline=True)
        embed.set_footer(text=t(L, "logs.186", v0=before.author.id))

        await self.send_log(before.guild, "message_logs", embed, f"edit_{before.channel.id}")

    # =================================================================
    # LOGS MEMBRES - Member Logs
    # =================================================================

    @commands.Cog.listener()
    async def on_member_join(self, member):
        """Logs for new members (optimized)"""
        L = get_language(member.guild)
        embed = self.create_log_embed(
            t(L, "logs.007"),
            t(L, "logs.008", v0=member.mention, v1=int(member.created_at.timestamp()), v2=member.guild.member_count),
            0x2ecc71,
            member
        )

        await self.send_log(member.guild, "member_logs", embed, f"join_{member.id}")

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        """Logs for members who leave (optimized)"""
        L = get_language(member.guild)
        roles_text = ', '.join([role.mention for role in member.roles[1:3]]) if len(member.roles) > 1 else t(L, "annonce.001")
        embed = self.create_log_embed(
            t(L, "logs.009"),
            t(L, "logs.010", v0=member.mention, v1=int(member.joined_at.timestamp()), v2=roles_text, v3=member.guild.member_count),
            0xe74c3c,
            member
        )

        await self.send_log(member.guild, "member_logs", embed, f"leave_{member.id}")

    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        """Logs for member updates (optimized)"""
        if before.bot:  # ignore les bots
            return

        L = get_language(after.guild)
        changes = []

        # display name change
        if before.display_name != after.display_name:
            changes.append(t(L, "logs.036", v0=before.display_name, v1=after.display_name))

        # changements de roles (seulement les 3 premiers pour eviter le spam)
        if before.roles != after.roles:
            added_roles = set(after.roles) - set(before.roles)
            removed_roles = set(before.roles) - set(after.roles)

            if added_roles:
                roles_list = list(added_roles)[:3]  # limit to 3 roles
                changes.append(t(L, "logs.127", v0=', '.join([role.mention for role in roles_list])))
                if len(added_roles) > 3:
                    changes.append(t(L, "logs.161", v0=len(added_roles) - 3))

            if removed_roles:
                roles_list = list(removed_roles)[:3]  # limite a 3 roles
                changes.append(t(L, "logs.128", v0=', '.join([role.mention for role in roles_list])))
                if len(removed_roles) > 3:
                    changes.append(t(L, "logs.161", v0=len(removed_roles) - 3))

        if changes:
            embed = self.create_log_embed(
                t(L, "logs.037"),
                f"**{t(L, "logs.113")}:** {after.mention}\n" + "\n".join(changes),
                0x3498db,
                after
            )

            await self.send_log(after.guild, "member_logs", embed, f"update_{after.id}")

    # =================================================================
    # LOGS SALONS - style Azuria avec position
    # =================================================================

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel):
        """Channel creation logs with user detection"""
        L = get_language(channel.guild)

        # detect who created the channel
        responsible_user = await self.get_responsible_user(
            channel.guild,
            discord.AuditLogAction.channel_create,
            channel.id
        )

        if responsible_user:
            embed = self.create_azuria_embed(t(L, "logs.038"), 0x2ecc71, responsible_user, L)
        else:
            embed = self.create_azuria_embed(t(L, "logs.038"), 0x2ecc71, None, L)

        embed.add_field(name=t(L, "logs.039"), value=f"{channel.mention}\n({channel.name})", inline=True)
        embed.add_field(name=t(L, "logs.040"), value=f"{channel.type.name.title()}", inline=True)
        embed.add_field(name=t(L, "logs.041"),
                        value=f"{channel.category.name if channel.category else t(L, "role_management.024")}", inline=True)

        if responsible_user:
            embed.set_footer(text=t(L, "logs.129", v0=channel.id, v1=responsible_user.name))
        else:
            embed.set_footer(text=t(L, "logs.130", v0=channel.id))

        await self.send_log(channel.guild, "channel_logs", embed)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        """Channel deletion logs with user detection"""
        L = get_language(channel.guild)

        # detecte qui a supprime le salon
        responsible_user = await self.get_responsible_user(
            channel.guild,
            discord.AuditLogAction.channel_delete,
            channel.id
        )

        if responsible_user:
            embed = self.create_azuria_embed(t(L, "logs.042"), 0xe74c3c, responsible_user, L)
        else:
            embed = self.create_azuria_embed(t(L, "logs.042"), 0xe74c3c, None, L)

        embed.add_field(name=t(L, "logs.039"), value=f"#{channel.name}", inline=True)
        embed.add_field(name=t(L, "logs.040"), value=f"{channel.type.name.title()}", inline=True)
        embed.add_field(name=t(L, "logs.041"),
                        value=f"{channel.category.name if channel.category else t(L, "role_management.024")}", inline=True)

        if responsible_user:
            embed.set_footer(text=t(L, "logs.131", v0=channel.id, v1=responsible_user.name))
        else:
            embed.set_footer(text=t(L, "logs.132", v0=channel.id))

        await self.send_log(channel.guild, "channel_logs", embed)

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before, after):
        """Channel modification logs - ONLY important changes (no position/move)"""

        # ========================================
        # ANTI-LOOP : ignore si le bot est en train de restaurer le salon
        # ========================================

        if after.id in self.bot.bot_channel_moves:
            # le bot restaure ce salon, on ignore
            return

        L = get_language(after.guild)

        # ========================================
        # SEULEMENT LES CHANGEMENTS IMPORTANTS
        # ========================================

        changes = []
        none_text = t(L, "annonce.001")

        # only changes that really matter (not position/category/move)
        if before.name != after.name:
            changes.append(t(L, "logs.043", v0=before.name, v1=after.name))

        if hasattr(before, 'topic') and before.topic != after.topic:
            before_topic = (before.topic[:50] + "...") if before.topic and len(before.topic) > 50 else (before.topic or none_text)
            after_topic = (after.topic[:50] + "...") if after.topic and len(after.topic) > 50 else (after.topic or none_text)
            changes.append(t(L, "logs.044", v0=before_topic, v1=after_topic))

        if hasattr(before, 'nsfw') and before.nsfw != after.nsfw:
            yes, no = t(L, "logs.045"), t(L, "logs.046")
            changes.append(f"**NSFW:** {yes if before.nsfw else no} → {yes if after.nsfw else no}")

        if hasattr(before, 'slowmode_delay') and before.slowmode_delay != after.slowmode_delay:
            changes.append(t(L, "logs.047", v0=before.slowmode_delay, v1=after.slowmode_delay))

        if hasattr(before, 'bitrate') and before.bitrate != after.bitrate:
            changes.append(t(L, "logs.048", v0=before.bitrate, v1=after.bitrate))

        if hasattr(before, 'user_limit') and before.user_limit != after.user_limit:
            unlimited = t(L, "logs.011")
            before_limit = str(before.user_limit) if before.user_limit > 0 else unlimited
            after_limit = str(after.user_limit) if after.user_limit > 0 else unlimited
            changes.append(t(L, "logs.049", v0=before_limit, v1=after_limit))

        if before.overwrites != after.overwrites:
            changes.append(t(L, "logs.050"))

        # log seulement s'il y a des changements IMPORTANTS
        if changes:
            # detect who made the changes
            responsible_user = await self.get_responsible_user(
                after.guild,
                discord.AuditLogAction.channel_update,
                after.id
            )

            if responsible_user:
                embed = self.create_azuria_embed(t(L, "logs.133"), 0xf39c12, responsible_user, L)
            else:
                embed = self.create_azuria_embed(t(L, "logs.133"), 0xf39c12, None, L)

            embed.add_field(name=t(L, "logs.029"), value=f"{after.mention}", inline=True)
            embed.add_field(name=t(L, "logs.040"), value=f"{after.type.name.title()}", inline=True)

            if responsible_user:
                embed.add_field(name=t(L, "logs.162"), value=f"{responsible_user.mention}", inline=True)

            # ajoute les changements
            embed.add_field(name=t(L, "logs.134"), value="\n".join(changes), inline=False)

            if responsible_user:
                embed.set_footer(text=t(L, "logs.163", v0=after.id, v1=responsible_user.name))
            else:
                embed.set_footer(text=t(L, "logs.164", v0=after.id))

            # send log
            await self.send_log(after.guild, "channel_logs", embed)

        # PAS DE LOG pour position/move/category - completement enleve

    # =================================================================
    # LOGS ROLES - Role Logs
    # =================================================================

    @commands.Cog.listener()
    async def on_guild_role_create(self, role):
        """Logs for role creation"""
        L = get_language(role.guild)
        # detecte qui a cree le role
        responsible_user = await self.get_responsible_user(
            role.guild,
            discord.AuditLogAction.role_create,
            role.id
        )
        perms_count = len([p for p, v in role.permissions if v])

        if responsible_user:
            embed = self.create_log_embed(
                t(L, "logs.051"),
                t(L, "logs.052", v0=role.mention, v1=role.color, v2=perms_count, v3=responsible_user.mention, v4=role.id),
                0x2ecc71,
                responsible_user
            )
        else:
            embed = self.create_log_embed(
                t(L, "logs.051"),
                t(L, "logs.053", v0=role.mention, v1=role.color, v2=perms_count, v3=role.id),
                0x2ecc71
            )

        await self.send_log(role.guild, "role_logs", embed)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        """Logs for role deletion"""
        L = get_language(role.guild)
        # detect who deleted the role
        responsible_user = await self.get_responsible_user(
            role.guild,
            discord.AuditLogAction.role_delete,
            role.id
        )

        if responsible_user:
            embed = self.create_log_embed(
                t(L, "logs.054"),
                t(L, "logs.055", v0=role.name, v1=role.color, v2=len(role.members), v3=responsible_user.mention, v4=role.id),
                0xe74c3c,
                responsible_user
            )
        else:
            embed = self.create_log_embed(
                t(L, "logs.054"),
                t(L, "logs.056", v0=role.name, v1=role.color, v2=len(role.members), v3=role.id),
                0xe74c3c
            )

        await self.send_log(role.guild, "role_logs", embed)

    @commands.Cog.listener()
    async def on_guild_role_update(self, before, after):
        """Logs for role updates"""
        L = get_language(after.guild)
        changes = []

        if before.name != after.name:
            changes.append(t(L, "logs.043", v0=before.name, v1=after.name))

        if before.color != after.color:
            changes.append(t(L, "logs.057", v0=before.color, v1=after.color))

        if before.permissions != after.permissions:
            changes.append(t(L, "logs.058"))

        # enleve le log de la position du role
        # if before.position != after.position:
        #     changes.append(f"**Position:** {before.position} → {after.position}")

        if changes:
            # detect who modified the role
            responsible_user = await self.get_responsible_user(
                after.guild,
                discord.AuditLogAction.role_update,
                after.id
            )

            if responsible_user:
                embed = self.create_log_embed(
                    t(L, "logs.135"),
                    t(L, "logs.165", v0=after.mention, v1=responsible_user.mention) +
                    "\n".join(changes),
                    0xf39c12,
                    responsible_user
                )
            else:
                embed = self.create_log_embed(
                    t(L, "logs.135"),
                    t(L, "logs.166", v0=after.mention) +
                    "\n".join(changes),
                    0xf39c12
                )

            await self.send_log(after.guild, "role_logs", embed)

    # =================================================================
    # LOGS SERVEUR - Server Logs
    # =================================================================

    @commands.Cog.listener()
    async def on_guild_update(self, before, after):
        """Logs for server modifications - FULL VERSION"""
        L = get_language(after)
        none_text = t(L, "annonce.001")
        changes = []

        # infos de base
        if before.name != after.name:
            changes.append(t(L, "logs.043", v0=before.name, v1=after.name))

        if before.description != after.description:
            old_desc = before.description[:50] + "..." if before.description and len(before.description) > 50 else before.description or none_text
            new_desc = after.description[:50] + "..." if after.description and len(after.description) > 50 else after.description or none_text
            changes.append(t(L, "logs.059", v0=old_desc, v1=new_desc))

        # security and moderation settings
        if before.verification_level != after.verification_level:
            changes.append(t(L, "logs.060", v0=before.verification_level.name, v1=after.verification_level.name))

        if before.explicit_content_filter != after.explicit_content_filter:
            changes.append(t(L, "logs.061", v0=before.explicit_content_filter.name, v1=after.explicit_content_filter.name))

        if before.default_notifications != after.default_notifications:
            changes.append(t(L, "logs.062", v0=before.default_notifications.name, v1=after.default_notifications.name))

        if before.mfa_level != after.mfa_level:
            changes.append(t(L, "logs.063", v0=before.mfa_level.name, v1=after.mfa_level.name))

        # settings communaute et discovery
        if before.nsfw_level != after.nsfw_level:
            changes.append(t(L, "logs.064", v0=before.nsfw_level.name, v1=after.nsfw_level.name))

        if before.preferred_locale != after.preferred_locale:
            changes.append(t(L, "logs.065", v0=before.preferred_locale, v1=after.preferred_locale))

        # parametres AFK
        if before.afk_timeout != after.afk_timeout:
            changes.append(t(L, "logs.066", v0=before.afk_timeout, v1=after.afk_timeout))

        if before.afk_channel != after.afk_channel:
            old_afk = before.afk_channel.name if before.afk_channel else none_text
            new_afk = after.afk_channel.name if after.afk_channel else none_text
            changes.append(t(L, "logs.067", v0=old_afk, v1=new_afk))

        # salons systeme
        if before.system_channel != after.system_channel:
            old_sys = before.system_channel.name if before.system_channel else none_text
            new_sys = after.system_channel.name if after.system_channel else none_text
            changes.append(t(L, "logs.068", v0=old_sys, v1=new_sys))

        if before.rules_channel != after.rules_channel:
            old_rules = before.rules_channel.name if before.rules_channel else none_text
            new_rules = after.rules_channel.name if after.rules_channel else none_text
            changes.append(t(L, "logs.069", v0=old_rules, v1=new_rules))

        if before.public_updates_channel != after.public_updates_channel:
            old_updates = before.public_updates_channel.name if before.public_updates_channel else none_text
            new_updates = after.public_updates_channel.name if after.public_updates_channel else none_text
            changes.append(t(L, "logs.070", v0=old_updates, v1=new_updates))

        # server images
        if before.icon != after.icon:
            changes.append(t(L, "logs.071"))

        if before.banner != after.banner:
            changes.append(t(L, "logs.072"))

        if before.splash != after.splash:
            changes.append(t(L, "logs.073"))

        if before.discovery_splash != after.discovery_splash:
            changes.append(t(L, "logs.074"))

        # features du serveur
        if before.features != after.features:
            added_features = set(after.features) - set(before.features)
            removed_features = set(before.features) - set(after.features)

            if added_features:
                features_text = ", ".join(added_features)
                changes.append(t(L, "logs.136", v0=features_text))

            if removed_features:
                features_text = ", ".join(removed_features)
                changes.append(t(L, "logs.137", v0=features_text))

        # boost settings
        if before.premium_progress_bar_enabled != after.premium_progress_bar_enabled:
            status = t(L, "logs.075") if after.premium_progress_bar_enabled else t(L, "logs.076")
            changes.append(t(L, "logs.077", v0=status))

        # si des changements ont ete detectes
        if changes:
            # split the changes into several embeds if too long
            max_length = 4000  # limite de discord
            current_length = 0
            current_changes = []
            embed_count = 1
            title = t(L, "logs.012")
            part = t(L, "logs.013")

            for change in changes:
                if current_length + len(change) + 2 > max_length and current_changes:
                    # send the current embed
                    embed = self.create_log_embed(
                        f"{title} {part + str(embed_count) + ')' if len(changes) > 5 else ''}",
                        "\n".join(current_changes),
                        0xf39c12
                    )
                    await self.send_log(after, "server_logs", embed)

                    # prepare le suivant
                    current_changes = [change]
                    current_length = len(change)
                    embed_count += 1
                else:
                    current_changes.append(change)
                    current_length += len(change) + 2

            # send the last embed
            if current_changes:
                embed = self.create_log_embed(
                    f"{title} {part + str(embed_count) + ')' if embed_count > 1 else ''}",
                    "\n".join(current_changes),
                    0xf39c12
                )
                await self.send_log(after, "server_logs", embed)

    # =================================================================
    # LOGS INVITATIONS - Invite Logs
    # =================================================================

    @commands.Cog.listener()
    async def on_invite_create(self, invite):
        """Logs for invite creation"""
        try:
            L = get_language(invite.guild)
            # handle case where channel may be None
            channel_name = invite.channel.mention if invite.channel else t(L, "logs.078")
            inviter_name = invite.inviter.mention if invite.inviter else t(L, "remove_sanctions.040")

            if invite.max_age:
                expires = f"**{t(L, "logs.167")}:** <t:{int(invite.created_at.timestamp() + invite.max_age)}:R>\n"
            else:
                expires = f"**{t(L, "logs.167")}:** {t(L, "records_system.003")}\n"
            max_uses = invite.max_uses if invite.max_uses else t(L, "logs.079")

            embed = self.create_log_embed(
                t(L, "logs.080"),
                f"**{t(L, "logs.168")}:** {invite.code}\n"
                f"**{t(L, "logs.029")}:** {channel_name}\n"
                f"**{t(L, "logs.180")}:** {inviter_name}\n"
                + expires
                + f"**{t(L, "logs.178")}:** {max_uses}",
                0x2ecc71,
                invite.inviter
            )

            await self.send_log(invite.guild, "invite_logs", embed)
        except Exception as e:
            print(f"Error logging invite created: {e}")

    @commands.Cog.listener()
    async def on_invite_delete(self, invite):
        """Logs for invite deletion"""
        try:
            L = get_language(invite.guild)
            # gere le cas ou le salon peut etre None
            channel_name = invite.channel.mention if invite.channel else t(L, "logs.078")

            embed = self.create_log_embed(
                t(L, "logs.081"),
                f"**{t(L, "logs.168")}:** {invite.code}\n"
                f"**{t(L, "logs.029")}:** {channel_name}\n"
                f"**{t(L, "logs.169")}:** {invite.uses} {t(L, "logs.170")}",
                0xe74c3c
            )

            await self.send_log(invite.guild, "invite_logs", embed)
        except Exception as e:
            print(f"Error logging invite deleted: {e}")

    # =================================================================
    # LOGS INTEGRATIONS - Integration Logs
    # =================================================================

    @commands.Cog.listener()
    async def on_integration_create(self, integration):
        """Logs for integrations created"""
        L = get_language(integration.guild)

        # detect who created the integration via audit logs
        responsible_user = None
        try:
            async for entry in integration.guild.audit_logs(action=discord.AuditLogAction.integration_create, limit=3):
                if entry.target and hasattr(entry.target, 'id') and entry.target.id == integration.id:
                    # check que l'entree est recente (moins de 30 secondes)
                    time_diff = (datetime.datetime.utcnow() - entry.created_at.replace(tzinfo=None)).total_seconds()
                    if time_diff <= 30:
                        responsible_user = entry.user
                        break
        except Exception as e:
            print(f"Error fetching audit logs for integration: {e}")

        # create the embed
        embed = self.create_azuria_embed(
            t(L, "logs.014"), 0x3498db, responsible_user, L)

        embed.add_field(
            name=t(L, "logs.082"),
            value=t(L, "logs.083", v0=integration.name, v1=integration.type, v2=integration.id),
            inline=False
        )

        if responsible_user:
            embed.set_footer(text=t(L, "logs.138", v0=integration.id, v1=responsible_user.name))
        else:
            embed.set_footer(text=t(L, "logs.139", v0=integration.id))

        await self.send_log(integration.guild, "text_logs", embed)

    # =================================================================
    # LOGS EMOJIS - Emoji Logs
    # =================================================================

    @commands.Cog.listener()
    async def on_guild_emojis_update(self, guild, before, after):
        """Logs for emojis updated"""
        L = get_language(guild)
        added = set(after) - set(before)
        removed = set(before) - set(after)

        for emoji in added:
            # detecte qui a ajoute l'emoji
            responsible_user = await self.get_responsible_user(
                guild,
                discord.AuditLogAction.emoji_create,
                emoji.id
            )
            animated = t(L, "logs.045") if emoji.animated else t(L, "logs.046")

            if responsible_user:
                embed = self.create_log_embed(
                    t(L, "logs.140"),
                    t(L, "logs.141", v0=emoji.name, v1=emoji.id, v2=animated, v3=responsible_user.mention),
                    0x2ecc71,
                    responsible_user
                )
            else:
                embed = self.create_log_embed(
                    t(L, "logs.140"),
                    t(L, "logs.142", v0=emoji.name, v1=emoji.id, v2=animated),
                    0x2ecc71
                )

            embed.set_thumbnail(url=emoji.url)
            await self.send_log(guild, "emoji_logs", embed)

        for emoji in removed:
            # detect who deleted the emoji
            responsible_user = await self.get_responsible_user(
                guild,
                discord.AuditLogAction.emoji_delete,
                emoji.id
            )

            if responsible_user:
                embed = self.create_log_embed(
                    t(L, "logs.143"),
                    t(L, "logs.144", v0=emoji.name, v1=emoji.id, v2=responsible_user.mention),
                    0xe74c3c,
                    responsible_user
                )
            else:
                embed = self.create_log_embed(
                    t(L, "logs.143"),
                    t(L, "logs.145", v0=emoji.name, v1=emoji.id),
                    0xe74c3c
                )

            await self.send_log(guild, "emoji_logs", embed)

    # =================================================================
    # LOGS MODERATION - commandes de modo
    # =================================================================

    async def log_mod_action(self, guild, user, target, action, reason=None, duration=None):
        """Log a moderation action"""
        L = get_language(guild)
        embed = self.create_azuria_embed(f"🔨 {action}", 0xe74c3c, user, L)

        # infos sur la cible
        embed.add_field(
            name=t(L, "message_cleanup.015"),
            value=f"{target.mention}\n({target.id})",
            inline=True
        )

        # moderator
        embed.add_field(
            name=t(L, "logs.084"),
            value=f"{user.mention}\n({user.id})",
            inline=True
        )

        # duree (si y en a une)
        if duration:
            embed.add_field(
                name=t(L, "Giveaway.004"),
                value=duration,
                inline=True
            )

        # reason
        if reason:
            embed.add_field(
                name=t(L, "message_cleanup.010"),
                value=reason,
                inline=False
            )

        await self.send_log(guild, "mod_logs", embed)

    @commands.Cog.listener()
    async def on_app_command_completion(self, interaction: discord.Interaction, command: app_commands.Command):
        """Logs for ALL commands executed via the bot"""
        try:
            # log CHAQUE commande executee
            command_name = command.name if hasattr(command, 'name') else str(command)

            # retrieve the command options safely
            options_data = interaction.data.get("options", [])
            options_text = ""

            if options_data:
                options_list = []
                for option in options_data:
                    if isinstance(option, dict):
                        name = option.get("name", "")
                        value = option.get("value", "")
                        if name and value:
                            # limite la longueur des valeurs pour pas avoir des logs trop longs
                            if len(str(value)) > 50:
                                value = str(value)[:47] + "..."
                            options_list.append(f"{name}: {value}")

                if options_list:
                    options_text = " | ".join(options_list)

            # build the command details
            details = f"Command: /{command_name}"
            if options_text:
                details += f"\nOptions: {options_text}"

            # log l'action via le systeme de logs du bot
            await self.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action=f"Command /{command_name}",
                target=None,
                details=details
            )

            # special handling for moderation commands (legacy system)
            mod_commands = {
                "ban": "🔨 Ban",
                "unban": "🔓 Unban",
                "kick": "👢 Kick",
                "timeout": "⏰ Timeout",
                "warn": "⚠️ Warning",
                "clear": "🧹 Clear"
            }

            # si c'est une commande de modo, on utilise aussi l'ancien systeme de logs
            if command_name in mod_commands:
                try:
                    options = {}
                    for option in options_data:
                        if isinstance(option, dict):
                            name = option.get("name")
                            value = option.get("value")
                            if name is not None:
                                options[name] = value

                    # retrieve the targeted user
                    target = options.get("user") or options.get("member")
                    if target:
                        # recup la raison si y en a une
                        L = get_language(interaction)
                        reason = options.get("reason", t(L, "message_cleanup.001"))

                        # retrieve the duration for the timeout
                        duration = None
                        if command_name == "timeout":
                            duration = options.get("duration", t(L, "logs.181"))

                        # log l'action de modo dans le systeme specialise
                        await self.log_mod_action(
                            interaction.guild,
                            interaction.user,
                            target,
                            mod_commands[command_name],
                            reason,
                            duration
                        )
                except Exception as mod_error:
                    print(f"Error logging moderation action for {command_name}: {mod_error}")

        except Exception as e:
            print(f"Error logging the command {command_name if 'command_name' in locals() else 'unknown'}: {e}")

    # =================================================================
    # MONITORING AVANCE - ONBOARDING ET PARAMETRES SYSTEME
    # =================================================================

    async def check_advanced_server_changes(self, guild):
        """Check advanced server changes via audit logs"""
        try:
            if not self.can_search_audit_logs(guild.id, "advanced_server_changes"):
                return

            L = get_language(guild)
            # search for recent changes in the audit logs
            async for entry in guild.audit_logs(limit=10):
                # check que l'entree est recente (moins de 60 secondes)
                time_diff = (datetime.datetime.utcnow() - entry.created_at.replace(tzinfo=None)).total_seconds()
                if time_diff > 60:
                    break

                changes_detected = []

                # onboarding changes
                if entry.action == discord.AuditLogAction.guild_update:
                    # analyse les changements dans les donnees
                    if hasattr(entry, 'changes') and entry.changes:
                        for change in entry.changes:
                            change_name = getattr(change, 'key', 'unknown')

                            # onboarding and system settings
                            if change_name in ['safety_alerts_channel_id', 'onboarding_enabled', 'onboarding_mode']:
                                old_val = getattr(change, 'before', None)
                                new_val = getattr(change, 'after', None)
                                changes_detected.append(f"**{change_name}:** {old_val} → {new_val}")
                            # parametres de securite avances
                            elif change_name in ['system_channel_flags', 'discovery_splash_hash', 'invite_splash_hash']:
                                changes_detected.append(t(L, "logs.183", v0=change_name.replace('_', ' ').title()))
                            # community settings
                            elif change_name in ['public_updates_channel_id', 'rules_channel_id', 'safety_alerts_channel_id']:
                                old_val = getattr(change, 'before', None)
                                new_val = getattr(change, 'after', None)
                                old_channel = f"<#{old_val}>" if old_val else t(L, "annonce.001")
                                new_channel = f"<#{new_val}>" if new_val else t(L, "annonce.001")
                                changes_detected.append(f"**{change_name.replace('_', ' ').title()}:** {old_channel} → {new_channel}")

                # si des changements ont ete detectes
                if changes_detected:
                    embed = self.create_log_embed(
                        t(L, "logs.171"),
                        "\n".join(changes_detected),
                        0xe67e22,
                        entry.user
                    )

                    embed.add_field(
                        name=t(L, "logs.179"),
                        value=f"{t(L, "logs.182")}: {entry.action.name}",
                        inline=True
                    )

                    await self.send_log(guild, "server_logs", embed)

        except Exception as e:
            print(f"Error checking advanced changes: {e}")

    # =================================================================
    # MONITORING DES CHANGEMENTS DE STICKERS
    # =================================================================

    @commands.Cog.listener()
    async def on_guild_stickers_update(self, guild, before, after):
        """Logs for stickers updated"""
        L = get_language(guild)
        added = set(after) - set(before)
        removed = set(before) - set(after)

        for sticker in added:
            embed = self.create_log_embed(
                t(L, "logs.085"),
                t(L, "logs.086", v0=sticker.name, v1=sticker.id, v2=sticker.description or 'None', v3=sticker.description or 'Aucune'),
                0x2ecc71
            )
            if sticker.url:
                embed.set_thumbnail(url=sticker.url)
            await self.send_log(guild, "emoji_logs", embed)

        for sticker in removed:
            embed = self.create_log_embed(
                t(L, "logs.087"),
                f"**{t(L, "logs.039")}:** {sticker.name}\n**ID:** {sticker.id}",
                0xe74c3c
            )
            await self.send_log(guild, "emoji_logs", embed)

    # =================================================================
    # thread changes monitoring
    # =================================================================

    @commands.Cog.listener()
    async def on_thread_create(self, thread):
        """Logs for threads created"""
        L = get_language(thread.guild)
        embed = self.create_log_embed(
            t(L, "logs.015"),
            t(L, "logs.016", v0=thread.name, v1=thread.parent.mention, v2=thread.type.name, v3=thread.auto_archive_duration),
            0x2ecc71,
            thread.owner if thread.owner else None
        )

        await self.send_log(thread.guild, "channel_logs", embed)

    @commands.Cog.listener()
    async def on_thread_delete(self, thread):
        """Logs for threads deleted"""
        L = get_language(thread.guild)
        unknown = t(L, "remove_sanctions.040")
        embed = self.create_log_embed(
            t(L, "logs.017"),
            t(L, "logs.018", v0=thread.name, v1=thread.parent.mention if thread.parent else unknown, v2=thread.message_count or unknown),
            0xe74c3c
        )

        await self.send_log(thread.guild, "channel_logs", embed)

    # =================================================================
    # COMMANDE PRINCIPALE DE GESTION DES LOGS
    # =================================================================

    @app_commands.command(name="logs", description="🗂️ Manage the server log system")
    async def logs_command(self, interaction: discord.Interaction):
        """Main command to manage logs"""
        L = get_language(interaction)
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                t(L, "logs.146"), ephemeral=True)
            return

        await self.show_logs_panel(interaction)

    async def show_logs_panel(self, interaction: discord.Interaction):
        """Display the log management panel"""
        L = get_language(interaction)
        names = self.log_names(L)
        embed = discord.Embed(
            title=t(L, "logs.088"),
            description=t(L, "logs.089"),
            color=0x3498db,
            timestamp=datetime.datetime.utcnow()
        )

        guild_config = self.logs_config.get(str(interaction.guild.id), {})

        # show configured alert role
        alert_role_id = guild_config.get("alert_role")
        if alert_role_id:
            alert_role = interaction.guild.get_role(alert_role_id)
            alert_status = f"✅ {alert_role.mention}" if alert_role else t(L, "logs.090")
        else:
            alert_status = t(L, "records_system.042")

        # montre quels types de logs ping ce role
        ping_types = guild_config.get("ping_types", [])
        if ping_types:
            ping_list = []
            for log_type in ping_types:
                if log_type in names:
                    ping_list.append(names[log_type])
            ping_status = "\n".join([f"• {name}" for name in ping_list[:5]])  # limit to 5 for display
            if len(ping_list) > 5:
                ping_status += t(L, "clearuser.020", v0=len(ping_list) - 5)
        else:
            ping_status = t(L, "logs.019")

        embed.add_field(
            name=t(L, "logs.091"),
            value=t(L, "logs.092", v0=alert_status, v1=ping_status),
            inline=False
        )

        for log_type, log_name in names.items():
            channel_id = guild_config.get(log_type)
            if channel_id:
                channel = interaction.guild.get_channel(channel_id)
                status = f"✅ {channel.mention}" if channel else t(L, "logs.147")
            else:
                status = t(L, "records_system.042")

            embed.add_field(
                name=log_name,
                value=status,
                inline=True
            )

        embed.set_footer(text=t(L, "logs.093"))

        # cree les boutons
        view = LogsConfigView(self, interaction.guild.id, L)

        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class LogsConfigView(discord.ui.View):
    def __init__(self, logs_cog, guild_id, lang="en"):
        super().__init__(timeout=300)
        self.logs_cog = logs_cog
        self.guild_id = guild_id

        # create a select menu with all log types
        self.add_item(LogsSelect(logs_cog, guild_id, lang))

        # ajoute le bouton pour configurer le role d'alerte
        self.add_item(AlertRoleButton(logs_cog, guild_id, lang))

        # add button to configure ping types
        self.add_item(PingTypesButton(logs_cog, guild_id, lang))

class LogsSelect(discord.ui.Select):
    def __init__(self, logs_cog, guild_id, lang="en"):
        self.logs_cog = logs_cog
        self.guild_id = guild_id
        self.lang = lang

        options = []
        for log_type, log_name in logs_cog.log_names(lang).items():
            options.append(discord.SelectOption(
                label=log_name,
                value=log_type,
                description=t(lang, "logs.172", v0=log_name.lower())
            ))

        super().__init__(placeholder=t(lang, "logs.094"),
                         options=options)

    async def callback(self, interaction: discord.Interaction):
        log_type = self.values[0]
        log_name = self.logs_cog.log_names(self.lang)[log_type]

        # cree le modal pour demander le salon
        modal = LogsChannelModal(self.logs_cog, self.guild_id, log_type, log_name, self.lang)
        await interaction.response.send_modal(modal)

class LogsChannelModal(discord.ui.Modal):
    def __init__(self, logs_cog, guild_id, log_type, log_name, lang="en"):
        super().__init__(title=t(lang, "logs.095", v0=log_name))
        self.logs_cog = logs_cog
        self.guild_id = guild_id
        self.log_type = log_type
        self.lang = lang

        self.channel_input = discord.ui.TextInput(
            label=t(lang, "logs.096"),
            placeholder=t(lang, "logs.097"),
            required=True,
            max_length=100
        )
        self.add_item(self.channel_input)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        channel_input = self.channel_input.value.strip()

        # try to find the channel
        channel = None

        # si c'est un ID numerique
        if channel_input.isdigit():
            channel = interaction.guild.get_channel(int(channel_input))
        # if it is a mention (#channel)
        elif channel_input.startswith('#'):
            channel_name = channel_input[1:]
            channel = discord.utils.get(interaction.guild.channels, name=channel_name)
        # si c'est juste le nom
        else:
            channel = discord.utils.get(interaction.guild.channels, name=channel_input)

        if not channel:
            await interaction.response.send_message(
                t(L, "logs.148", v0=channel_input),
                ephemeral=True
            )
            return

        # save configuration
        self.logs_cog.set_log_channel(self.guild_id, self.log_type, channel.id)

        log_name = self.logs_cog.log_names(L)[self.log_type]

        await interaction.response.send_message(
            t(L, "logs.098", v0=log_name, v1=channel.mention),
            ephemeral=True
        )

class AlertRoleButton(discord.ui.Button):
    def __init__(self, logs_cog, guild_id, lang="en"):
        super().__init__(label=t(lang, "logs.099"),
                         style=discord.ButtonStyle.danger)
        self.logs_cog = logs_cog
        self.guild_id = guild_id
        self.lang = lang

    async def callback(self, interaction: discord.Interaction):
        """Configure the role that will be pinged for protection alerts"""

        # cree le modal pour demander le role
        modal = AlertRoleModal(self.logs_cog, self.guild_id, self.lang)
        await interaction.response.send_modal(modal)

class AlertRoleModal(discord.ui.Modal):
    def __init__(self, logs_cog, guild_id, lang="en"):
        super().__init__(title=t(lang, "logs.099"))
        self.logs_cog = logs_cog
        self.guild_id = guild_id
        self.lang = lang

        self.role_input = discord.ui.TextInput(
            label=t(lang, "logs.100"),
            placeholder=t(lang, "logs.187"),
            required=True,
            max_length=100
        )
        self.add_item(self.role_input)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        role_input = self.role_input.value.strip()

        # try to find the role
        role = None

        # si c'est une mention
        if role_input.startswith('<@&') and role_input.endswith('>'):
            role_id = role_input[3:-1]
            try:
                role = interaction.guild.get_role(int(role_id))
            except ValueError:
                pass

        # if it's just an ID
        elif role_input.isdigit():
            role = interaction.guild.get_role(int(role_input))

        # cherche par nom
        else:
            for guild_role in interaction.guild.roles:
                if guild_role.name.lower() == role_input.lower():
                    role = guild_role
                    break

        if not role:
            await interaction.response.send_message(
                t(L, "logs.149"),
                ephemeral=True)
            return

        # save configuration
        if str(self.guild_id) not in self.logs_cog.logs_config:
            self.logs_cog.logs_config[str(self.guild_id)] = {}

        self.logs_cog.logs_config[str(self.guild_id)]["alert_role"] = role.id
        self.logs_cog.save_logs_config()

        await interaction.response.send_message(
            t(L, "logs.101", v0=role.mention),
            ephemeral=True)

class PingTypesButton(discord.ui.Button):
    def __init__(self, logs_cog, guild_id, lang="en"):
        super().__init__(label=t(lang, "logs.102"),
                         style=discord.ButtonStyle.secondary)
        self.logs_cog = logs_cog
        self.guild_id = guild_id
        self.lang = lang

    async def callback(self, interaction: discord.Interaction):
        """Configure which log types should ping the role"""
        L = self.lang

        # cree le select menu pour choisir les types
        view = PingTypesSelectView(self.logs_cog, self.guild_id, L)

        embed = discord.Embed(
            title=t(L, "logs.103"),
            description=t(L, "logs.104"),
            color=0x3498db
        )

        guild_config = self.logs_cog.logs_config.get(str(self.guild_id), {})
        current_ping_types = guild_config.get("ping_types", [])
        names = self.logs_cog.log_names(L)

        if current_ping_types:
            current_list = []
            for log_type in current_ping_types:
                if log_type in names:
                    current_list.append(names[log_type])

            embed.add_field(
                name=t(L, "logs.150"),
                value="\n".join([f"• {name}" for name in current_list]) if current_list else t(L, "annonce.001"),
                inline=False
            )

        embed.set_footer(text=t(L, "logs.105"))

        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class PingTypesSelectView(discord.ui.View):
    def __init__(self, logs_cog, guild_id, lang="en"):
        super().__init__(timeout=300)
        self.logs_cog = logs_cog
        self.guild_id = guild_id

        # add select menu
        self.add_item(PingTypesSelect(logs_cog, guild_id, lang))

class PingTypesSelect(discord.ui.Select):
    def __init__(self, logs_cog, guild_id, lang="en"):
        self.logs_cog = logs_cog
        self.guild_id = guild_id
        self.lang = lang

        # recup les types deja configures
        guild_config = logs_cog.logs_config.get(str(guild_id), {})
        current_ping_types = guild_config.get("ping_types", [])

        # create options
        options = []
        for log_type, log_name in logs_cog.log_names(lang).items():
            # marque comme selectionne si deja configure
            is_selected = log_type in current_ping_types

            options.append(discord.SelectOption(
                label=log_name,
                value=log_type,
                description=t(lang, "logs.173", v0=log_name.lower()),
                default=is_selected,
                emoji="🔔" if is_selected else "🔕"
            ))

        super().__init__(
            placeholder=t(lang, "logs.106"),
            options=options,
            min_values=0,
            max_values=len(options)
        )

    async def callback(self, interaction: discord.Interaction):
        """Save selected types"""
        L = self.lang
        selected_types = self.values

        # save to configuration
        if str(self.guild_id) not in self.logs_cog.logs_config:
            self.logs_cog.logs_config[str(self.guild_id)] = {}

        self.logs_cog.logs_config[str(self.guild_id)]["ping_types"] = selected_types
        self.logs_cog.save_logs_config()

        # cree la reponse
        names = self.logs_cog.log_names(L)
        if selected_types:
            selected_names = []
            for log_type in selected_types:
                if log_type in names:
                    selected_names.append(names[log_type])

            response = t(L, "logs.107") + \
                "\n".join([f"• {name}" for name in selected_names])
        else:
            response = t(L, "logs.020")

        await interaction.response.send_message(response, ephemeral=True)

# =================================================================
# SYSTEME D'AUTORISATION POUR LA PROTECTION DES SALONS
# =================================================================

class ChannelAuthorizationView(discord.ui.View):
    def __init__(self, logs_cog, channel, user, old_position, new_position, lang="en"):
        super().__init__(timeout=300)  # 5 minutes
        self.logs_cog = logs_cog
        self.channel = channel
        self.user = user
        self.old_position = old_position
        self.new_position = new_position
        self.lang = lang
        translate_view_labels(self, lang, {
            "✅ Approve": "logs.184",
            "❌ Deny": "logs.185",
        })

    @discord.ui.button(label="✅ Approve", style=discord.ButtonStyle.success)
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        # seuls les admins peuvent approuver
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                t(L, "logs.151"), ephemeral=True)
            return

        try:
            # mark as restoring to avoid loops
            self.logs_cog.bot.bot_channel_moves.add(self.channel.id)

            # deplace le salon a la nouvelle position
            await self.channel.edit(position=self.new_position, reason=f"Approved by {interaction.user.name}")

            # create confirmation embed
            embed = discord.Embed(
                title=t(L, "logs.152"),
                description=t(L, "logs.153", v0=self.channel.mention),
                color=0x2ecc71,
                timestamp=datetime.datetime.utcnow()
            )

            embed.add_field(name=t(L, "logs.154"), value=interaction.user.mention, inline=True)
            embed.add_field(name=t(L, "logs.111"),
                            value=self.user.mention if self.user else t(L, "logs.157"), inline=True)
            embed.add_field(name=t(L, "logs.155"), value=str(self.new_position), inline=True)

            await interaction.response.edit_message(embed=embed, view=None)

            # enleve du suivi apres un delai
            await asyncio.sleep(5)
            self.logs_cog.bot.bot_channel_moves.discard(self.channel.id)

        except Exception as e:
            self.logs_cog.bot.bot_channel_moves.discard(self.channel.id)
            await interaction.response.send_message(t(L, "role.008", v0=e), ephemeral=True)

    @discord.ui.button(label="❌ Deny", style=discord.ButtonStyle.danger)
    async def deny(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        # ensure only admins can deny
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                t(L, "logs.156"), ephemeral=True)
            return

        # cree l'embed de refus
        embed = discord.Embed(
            title=t(L, "logs.108"),
            description=t(L, "logs.109", v0=self.channel.mention),
            color=0xe74c3c,
            timestamp=datetime.datetime.utcnow()
        )

        embed.add_field(name=t(L, "logs.110"), value=interaction.user.mention, inline=True)
        embed.add_field(name=t(L, "logs.111"),
                        value=self.user.mention if self.user else t(L, "logs.157"), inline=True)
        embed.add_field(name=t(L, "logs.112"), value=str(self.old_position), inline=True)

        await interaction.response.edit_message(embed=embed, view=None)

    async def on_timeout(self):
        # when timeout expires, disable buttons
        for item in self.children:
            item.disabled = True

        # cree l'embed de timeout
        embed = discord.Embed(
            title="⏰ Request Expired",
            description=t(self.lang, "logs.188", v0=self.channel.mention),
            color=0x95a5a6,
            timestamp=datetime.datetime.utcnow()
        )

        embed.add_field(name=t(self.lang, "logs.189"), value=str(self.old_position), inline=True)

        # note: we can't edit_message here because we don't have an interaction

    # NOTE: the listeners below were defined INSIDE ChannelAuthorizationView in the
    # original file, so Discord never calls them. Kept unchanged (English) on purpose.
    # =================================================================
    # NOUVEAUX LISTENERS POUR LES ACTIONS DE MODO DETAILLEES
    # =================================================================
    
    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        """Capture all member changes (timeout, roles, etc.)"""
        try:
            if not self.is_log_enabled(after.guild.id, "member_logs"):
                return
                
            changes = []
            
            # timeout (communication_disabled_until)
            if before.communication_disabled_until != after.communication_disabled_until:
                if after.communication_disabled_until:
                    # membre timeout
                    until = after.communication_disabled_until
                    moderator = await self.get_responsible_user(
                        after.guild, 
                        discord.AuditLogAction.member_update, 
                        target_id=after.id
                    )
                    
                    embed = discord.Embed(
                        title="🔇 Member Timed Out",
                        color=0xff6b35,
                        timestamp=datetime.datetime.utcnow()
                    )
                    
                    embed.add_field(
                        name="👤 Member",
                        value=f"{after.mention} ({after.name}#{after.discriminator})\nID: {after.id}",
                        inline=True
                    )
                    
                    if moderator:
                        embed.add_field(
                            name="🔨 Moderator",
                            value=f"{moderator.mention} ({moderator.name}#{moderator.discriminator})\nID: {moderator.id}",
                            inline=True
                        )
                    
                    embed.add_field(
                        name="⏰ Duration",
                        value=f"Until <t:{int(until.timestamp())}:F>\n(<t:{int(until.timestamp())}:R>)",
                        inline=False
                    )
                    
                    await self.send_log(after.guild.id, "member_logs", embed)
                    
                else:
                    # timeout removed
                    moderator = await self.get_responsible_user(
                        after.guild, 
                        discord.AuditLogAction.member_update, 
                        target_id=after.id
                    )
                    
                    embed = discord.Embed(
                        title="🔊 Timeout Removed",
                        color=0x2ecc71,
                        timestamp=datetime.datetime.utcnow()
                    )
                    
                    embed.add_field(
                        name="👤 Member",
                        value=f"{after.mention} ({after.name}#{after.discriminator})\nID: {after.id}",
                        inline=True
                    )
                    
                    if moderator:
                        embed.add_field(
                            name="🔨 Moderator",
                            value=f"{moderator.mention} ({moderator.name}#{moderator.discriminator})\nID: {moderator.id}",
                            inline=True
                        )
                    
                    await self.send_log(after.guild.id, "member_logs", embed)
            
            # changements de roles detailles
            if before.roles != after.roles:
                added_roles = [role for role in after.roles if role not in before.roles]
                removed_roles = [role for role in before.roles if role not in after.roles]
                
                if added_roles or removed_roles:
                    moderator = await self.get_responsible_user(
                        after.guild, 
                        discord.AuditLogAction.member_role_update, 
                        target_id=after.id
                    )
                    
                    embed = discord.Embed(
                        title="🎭 Roles Updated",
                        color=0x3498db,
                        timestamp=datetime.datetime.utcnow()
                    )
                    
                    embed.add_field(
                        name="👤 Member",
                        value=f"{after.mention} ({after.name}#{after.discriminator})\nID: {after.id}",
                        inline=True
                    )
                    
                    if moderator:
                        embed.add_field(
                            name="🔨 Moderator",
                            value=f"{moderator.mention} ({moderator.name}#{moderator.discriminator})\nID: {moderator.id}",
                            inline=True
                        )
                    
                    if added_roles:
                        embed.add_field(
                            name="➕ Roles Added",
                            value="\n".join([f"• {role.mention}" for role in added_roles]),
                            inline=False
                        )
                    
                    if removed_roles:
                        embed.add_field(
                            name="➖ Roles Removed",
                            value="\n".join([f"• {role.mention}" for role in removed_roles]),
                            inline=False
                        )
                    
                    await self.send_log(after.guild.id, "member_logs", embed)
            
            # nickname changes
            if before.nick != after.nick:
                moderator = await self.get_responsible_user(
                    after.guild, 
                    discord.AuditLogAction.member_update, 
                    target_id=after.id
                )
                
                embed = discord.Embed(
                    title="📝 Nickname Changed",
                    color=0x9b59b6,
                    timestamp=datetime.datetime.utcnow()
                )
                
                embed.add_field(
                    name="👤 Member",
                    value=f"{after.mention} ({after.name}#{after.discriminator})\nID: {after.id}",
                    inline=True
                )
                
                if moderator:
                    embed.add_field(
                        name="🔨 Moderator",
                        value=f"{moderator.mention} ({moderator.name}#{moderator.discriminator})\nID: {moderator.id}",
                        inline=True
                    )
                
                embed.add_field(
                    name="📝 Change",
                    value=f"**Before:** {before.nick or 'No nickname'}\n**After:** {after.nick or 'No nickname'}",
                    inline=False
                )
                
                await self.send_log(after.guild.id, "member_logs", embed)
                
        except Exception as e:
            print(f"Error in on_member_update: {e}")
    
    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        """Capture bans"""
        try:
            if not self.is_log_enabled(guild.id, "mod_logs"):
                return
                
            moderator = await self.get_responsible_user(
                guild, 
                discord.AuditLogAction.ban, 
                target_id=user.id
            )
            
            embed = discord.Embed(
                title="🔨 Member Banned",
                color=0xe74c3c,
                timestamp=datetime.datetime.utcnow()
            )
            
            embed.add_field(
                name="👤 Member",
                value=f"{user.mention} ({user.name}#{user.discriminator})\nID: {user.id}",
                inline=True
            )
            
            if moderator:
                embed.add_field(
                    name="🔨 Moderator",
                    value=f"{moderator.mention} ({moderator.name}#{moderator.discriminator})\nID: {moderator.id}",
                    inline=True
                )
            
            # essaie de recup la raison
            try:
                async for entry in guild.audit_logs(action=discord.AuditLogAction.ban, limit=5):
                    if entry.target.id == user.id:
                        if entry.reason:
                            embed.add_field(
                                name="📋 Reason",
                                value=entry.reason,
                                inline=False
                            )
                        break
            except:
                pass
            
            await self.send_log(guild.id, "mod_logs", embed)
            
        except Exception as e:
            print(f"Error in on_member_ban: {e}")
    
    @commands.Cog.listener()
    async def on_member_unban(self, guild, user):
        """Capture unbans"""
        try:
            if not self.is_log_enabled(guild.id, "mod_logs"):
                return
                
            moderator = await self.get_responsible_user(
                guild, 
                discord.AuditLogAction.unban, 
                target_id=user.id
            )
            
            embed = discord.Embed(
                title="✅ Member Unbanned",
                color=0x2ecc71,
                timestamp=datetime.datetime.utcnow()
            )
            
            embed.add_field(
                name="👤 Member",
                value=f"{user.mention} ({user.name}#{user.discriminator})\nID: {user.id}",
                inline=True
            )
            
            if moderator:
                embed.add_field(
                    name="🔨 Moderator",
                    value=f"{moderator.mention} ({moderator.name}#{moderator.discriminator})\nID: {moderator.id}",
                    inline=True
                )
            
            await self.send_log(guild.id, "mod_logs", embed)
            
        except Exception as e:
            print(f"Error in on_member_unban: {e}")
    
    @commands.Cog.listener()
    async def on_member_remove(self, member):
        """Capture kicks and departures"""
        try:
            if not self.is_log_enabled(member.guild.id, "member_logs"):
                return
            
            # check if it's a kick via audit logs
            moderator = await self.get_responsible_user(
                member.guild, 
                discord.AuditLogAction.kick, 
                target_id=member.id,
                seconds_ago=10
            )
            
            if moderator:
                # c'etait un kick
                embed = discord.Embed(
                    title="👢 Member Kicked",
                    color=0xff9500,
                    timestamp=datetime.datetime.utcnow()
                )
                
                embed.add_field(
                    name="👤 Member",
                    value=f"{member.mention} ({member.name}#{member.discriminator})\nID: {member.id}",
                    inline=True
                )
                
                embed.add_field(
                    name="🔨 Moderator",
                    value=f"{moderator.mention} ({moderator.name}#{moderator.discriminator})\nID: {moderator.id}",
                    inline=True
                )
                
                # try to retrieve the reason
                try:
                    async for entry in member.guild.audit_logs(action=discord.AuditLogAction.kick, limit=5):
                        if entry.target.id == member.id:
                            if entry.reason:
                                embed.add_field(
                                    name="📋 Reason",
                                    value=entry.reason,
                                    inline=False
                                )
                            break
                except:
                    pass
                
                await self.send_log(member.guild.id, "member_logs", embed)
            
        except Exception as e:
            print(f"Error in on_member_remove: {e}")

async def setup(bot):
    await bot.add_cog(LogsSystem(bot))
