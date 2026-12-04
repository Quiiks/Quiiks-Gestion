import discord
from discord.ext import commands, tasks
from discord import app_commands
import json
import os
import datetime
import asyncio
import shutil
from datetime import timedelta
from discord.ui import View, Button, Select, Modal, TextInput

from i18n import get_language, t, translate_view_labels
from config import MAIN_OWNER_ID

class OwnerManagementView(View):
    def __init__(self, cog, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.lang = lang
        translate_view_labels(self, lang, {
            "👑 Owners": "owner.331",
            "🔐 Limited Roles": "owner.332",
            "🚨 Alerts": "owner.333",
            "🛡️ Protection": "owner.334",
            "📊 Status": "owner.335",
        })

    @discord.ui.button(label="👑 Owners", style=discord.ButtonStyle.primary, emoji="👑")
    async def manage_owners(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = get_language(interaction)
        if not await self.cog.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "owner.100"), ephemeral=True)
            return

        embed = discord.Embed(
            title=t(L, "owner.012"),
            description=t(L, "owner.013"),
            color=0x3498db
        )

        # display the owner list
        owners = self.cog.config.get("owners", [])
        principal_owners = self.cog.config.get("principal_owners", [])

        if principal_owners:
            owner_list = []
            for owner_id in principal_owners:
                user = self.cog.bot.get_user(owner_id)
                if user:
                    owner_list.append(t(L, "owner.163", v0=user.mention, v1=user.name))
                else:
                    owner_list.append(f"• ID: {owner_id} - **Principal**")
            embed.add_field(name=t(L, "owner.101"),
                            value="\n".join(owner_list) if owner_list else t(L, "annonce.001"), inline=False)

        if owners:
            owner_list = []
            for owner_id in owners:
                user = self.cog.bot.get_user(owner_id)
                if user:
                    owner_list.append(f"• {user.mention} ({user.name})")
                else:
                    owner_list.append(f"• ID: {owner_id}")
            embed.add_field(name=t(L, "owner.102"),
                            value="\n".join(owner_list) if owner_list else t(L, "annonce.001"), inline=False)

        view = OwnerActionsView(self.cog, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @discord.ui.button(label="🔐 Limited Roles", style=discord.ButtonStyle.secondary, emoji="🔐")
    async def manage_limited_roles(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = get_language(interaction)
        if not await self.cog.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "owner.100"), ephemeral=True)
            return

        guild_id = str(interaction.guild.id)
        limited_roles = self.cog.load_limited_roles(guild_id)

        embed = discord.Embed(
            title=t(L, "owner.014"),
            description=t(L, "owner.015"),
            color=0xe74c3c
        )

        if limited_roles.get("enabled", False):
            roles_list = []
            for role_id in limited_roles.get("roles", []):
                role = interaction.guild.get_role(role_id)
                if role:
                    roles_list.append(f"• {role.mention}")
                else:
                    roles_list.append(t(L, "owner.164", v0=role_id))

            embed.add_field(
                name=t(L, "owner.103"),
                value="\n".join(roles_list) if roles_list else t(L, "owner.165"),
                inline=False
            )
        else:
            embed.add_field(name=t(L, "owner.104"),
                            value=t(L, "owner.105"), inline=False)

        view = LimitedRolesView(self.cog, interaction.guild, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @discord.ui.button(label="🚨 Alerts", style=discord.ButtonStyle.danger, emoji="🚨")
    async def manage_alerts(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = get_language(interaction)
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                t(L, "owner.106"), ephemeral=True)
            return

        embed = discord.Embed(
            title=t(L, "owner.016"),
            description=t(L, "owner.017"),
            color=0xff6b35
        )

        # check la config actuelle
        try:
            with open("data/owner_alerts.json", "r", encoding="utf-8") as f:
                alerts_config = json.load(f)
                guild_config = alerts_config.get(str(interaction.guild.id), {})

                # alert channel
                if isinstance(guild_config, dict):
                    channel_id = guild_config.get("channel")
                    role_id = guild_config.get("ping_role")
                else:
                    # config ancienne (juste l'ID du salon)
                    channel_id = guild_config
                    role_id = None

                if channel_id:
                    channel = interaction.guild.get_channel(channel_id)
                    if channel:
                        embed.add_field(name=t(L, "owner.231"),
                                        value=channel.mention, inline=True)
                    else:
                        embed.add_field(name=t(L, "owner.232"),
                                        value=t(L, "owner.233"), inline=True)
                else:
                    embed.add_field(name=t(L, "owner.166"),
                                    value=t(L, "owner.167"), inline=True)

                # role to ping
                if role_id:
                    role = interaction.guild.get_role(role_id)
                    if role:
                        embed.add_field(name=t(L, "owner.168"), value=role.mention, inline=True)
                    else:
                        embed.add_field(name=t(L, "owner.234"),
                                        value=t(L, "owner.235"), inline=True)
                else:
                    embed.add_field(name=t(L, "owner.168"),
                                    value=t(L, "owner.169"), inline=True)
        except:
            embed.add_field(name=t(L, "owner.166"),
                            value=t(L, "owner.167"), inline=True)
            embed.add_field(name=t(L, "owner.168"),
                            value=t(L, "owner.169"), inline=True)

        view = AlertsView(self.cog, interaction.guild, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @discord.ui.button(label="🛡️ Protection", style=discord.ButtonStyle.success, emoji="🛡️")
    async def manage_protection(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = get_language(interaction)
        if not await self.cog.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "owner.107"), ephemeral=True)
            return

        embed = discord.Embed(
            title=t(L, "owner.018"),
            description=t(L, "owner.019"),
            color=0x2ecc71 if self.cog.protection_enabled else 0xe74c3c
        )

        # compte les listeners de protection actifs
        protection_listeners = [
            "on_member_ban", "on_member_kick", "on_guild_channel_delete",
            "on_guild_role_delete", "on_member_update", "on_webhooks_update",
            "on_guild_update", "on_member_join", "on_bulk_message_delete",
            "on_guild_role_update"
        ]

        status = t(L, "owner.001") if self.cog.protection_enabled else t(L, "owner.002")
        embed.add_field(name=t(L, "owner.020"), value=status, inline=True)
        embed.add_field(name=t(L, "owner.021"),
                        value=t(L, "owner.022", v0=len(protection_listeners)), inline=True)

        # protected role statistics
        guild_id = str(interaction.guild.id)
        limited_roles = self.cog.load_limited_roles(guild_id)
        protected_count = len(limited_roles.get("roles", []))
        embed.add_field(name=t(L, "owner.023"),
                        value=t(L, "rank_system.097", v0=protected_count), inline=True)

        embed.add_field(
            name=t(L, "owner.024"),
            value=t(L, "owner.025"),
            inline=False
        )

        view = ProtectionView(self.cog, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @discord.ui.button(label="📊 Status", style=discord.ButtonStyle.primary, emoji="📊")
    async def protection_status(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = get_language(interaction)
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                t(L, "logs.146"), ephemeral=True)
            return

        embed = discord.Embed(
            title=t(L, "owner.026"),
            description=t(L, "owner.027"),
            color=0x3498db,
            timestamp=discord.utils.utcnow()
        )

        # check si l'extension owner est chargee
        owner_cog = self.cog.bot.get_cog("OwnerCommands")
        logs_cog = self.cog.bot.get_cog("LogsSystem")

        if owner_cog:
            embed.add_field(
                name=t(L, "owner.108"),
                value=t(L, "owner.109", v0='🟢 ACTIVE' if owner_cog.protection_enabled else '🔴 INACTIVE'),
                inline=True
            )

            embed.add_field(
                name=t(L, "owner.110"),
                value=t(L, "owner.111"),
                inline=True
            )

            embed.add_field(
                name=t(L, "owner.112"),
                value=t(L, "owner.113"),
                inline=True
            )

            status_text = t(L, "owner.003", v0='🟢 **ULTRA-ACTIVE PROTECTION**' if owner_cog.protection_enabled else '🔴 **PROTECTION DISABLED**', v1='🟢 **PROTECTION ULTRA-ACTIVE**' if owner_cog.protection_enabled else '🔴 **PROTECTION DÉSACTIVÉE**')
        else:
            embed.add_field(
                name=t(L, "owner.114"),
                value=t(L, "owner.115"),
                inline=False
            )

            status_text = t(L, "owner.004")

        if logs_cog:
            embed.add_field(
                name=t(L, "owner.116"),
                value=t(L, "owner.117"),
                inline=True
            )

        embed.add_field(
            name=t(L, "owner.028"),
            value=status_text,
            inline=False
        )

        embed.set_footer(text=t(L, "owner.029"))

        await interaction.response.send_message(embed=embed, ephemeral=True)

class OwnerActionsView(View):
    def __init__(self, cog, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.lang = lang
        translate_view_labels(self, lang, {
            "➕ Add": "owner.336",
            "➖ Remove": "owner.337",
        })

    @discord.ui.button(label="➕ Add", style=discord.ButtonStyle.success)
    async def add_owner(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = AddOwnerModal(self.cog, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="➖ Remove", style=discord.ButtonStyle.danger)
    async def remove_owner(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = RemoveOwnerModal(self.cog, self.lang)
        await interaction.response.send_modal(modal)

class AddOwnerModal(Modal):
    def __init__(self, cog, lang="en"):
        super().__init__(title=t(lang, "owner.030"))
        self.cog = cog
        self.lang = lang

        self.user_id = TextInput(
            label=t(lang, "userinfo.004"),
            placeholder=t(lang, "owner.031"),
            required=True,
            max_length=20
        )
        self.add_item(self.user_id)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            user_id = int(self.user_id.value)
            user = self.cog.bot.get_user(user_id)

            if not user:
                await interaction.response.send_message(t(L, "owner.170"), ephemeral=True)
                return

            if user_id in self.cog.config.get("owners", []) or user_id in self.cog.config.get("principal_owners", []):
                await interaction.response.send_message(
                    t(L, "owner.171"), ephemeral=True)
                return

            self.cog.config.setdefault("owners", []).append(user_id)
            self.cog.save_config()

            await interaction.response.send_message(
                t(L, "owner.118", v0=user.mention), ephemeral=True)
        except ValueError:
            await interaction.response.send_message(t(L, "owner.172"), ephemeral=True)

class RemoveOwnerModal(Modal):
    def __init__(self, cog, lang="en"):
        super().__init__(title=t(lang, "owner.032"))
        self.cog = cog
        self.lang = lang

        self.user_id = TextInput(
            label=t(lang, "userinfo.004"),
            placeholder=t(lang, "owner.033"),
            required=True,
            max_length=20
        )
        self.add_item(self.user_id)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            user_id = int(self.user_id.value)

            if user_id in self.cog.config.get("owners", []):
                self.cog.config["owners"].remove(user_id)
                self.cog.save_config()
                user = self.cog.bot.get_user(user_id)
                name = user.mention if user else f"ID: {user_id}"
                await interaction.response.send_message(
                    t(L, "owner.173", v0=name), ephemeral=True)
            else:
                await interaction.response.send_message(
                    t(L, "owner.174"),
                    ephemeral=True)
        except ValueError:
            await interaction.response.send_message(t(L, "owner.172"), ephemeral=True)

class LimitedRolesView(View):
    def __init__(self, cog, guild, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.guild = guild
        self.lang = lang
        translate_view_labels(self, lang, {
            "🔒 Protect a Role": "owner.347",
            "🔒 Protect a Role": "owner.338",
            "🔓 Remove Protection": "owner.339",
            "🗑️ Reset": "owner.340",
        })

    @discord.ui.button(label="🔒 Protect a Role", style=discord.ButtonStyle.primary)
    async def add_limited_role(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = AddLimitedRoleModal(self.cog, self.guild, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🔓 Remove Protection", style=discord.ButtonStyle.secondary)
    async def remove_limited_role(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = RemoveLimitedRoleModal(self.cog, self.guild, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🗑️ Reset", style=discord.ButtonStyle.danger)
    async def reset_limited_roles(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        guild_id = str(self.guild.id)
        self.cog.save_limited_roles(guild_id, {"enabled": False, "roles": []})
        await interaction.response.send_message(t(L, "owner.034"), ephemeral=True)

class AddLimitedRoleModal(Modal):
    def __init__(self, cog, guild, lang="en"):
        super().__init__(title=t(lang, "owner.035"))
        self.cog = cog
        self.guild = guild
        self.lang = lang

        self.role_id = TextInput(
            label=t(lang, "role_embed_system.016"),
            placeholder=t(lang, "owner.036"),
            required=True,
            max_length=20
        )
        self.add_item(self.role_id)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            role_id = int(self.role_id.value)
            role = self.guild.get_role(role_id)

            if not role:
                await interaction.response.send_message(t(L, "annonce.026"), ephemeral=True)
                return

            guild_id = str(self.guild.id)
            limited_roles = self.cog.load_limited_roles(guild_id)

            if role_id in limited_roles.get("roles", []):
                await interaction.response.send_message(
                    t(L, "owner.175"), ephemeral=True)
                return

            limited_roles["enabled"] = True
            limited_roles.setdefault("roles", []).append(role_id)
            self.cog.save_limited_roles(guild_id, limited_roles)

            await interaction.response.send_message(
                t(L, "owner.119", v0=role.mention),
                ephemeral=True)
        except ValueError:
            await interaction.response.send_message(t(L, "owner.176"), ephemeral=True)

class RemoveLimitedRoleModal(Modal):
    def __init__(self, cog, guild, lang="en"):
        super().__init__(title=t(lang, "owner.037"))
        self.cog = cog
        self.guild = guild
        self.lang = lang

        self.role_id = TextInput(
            label=t(lang, "role_embed_system.016"),
            placeholder=t(lang, "owner.038"),
            required=True,
            max_length=20
        )
        self.add_item(self.role_id)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            role_id = int(self.role_id.value)
            guild_id = str(self.guild.id)
            limited_roles = self.cog.load_limited_roles(guild_id)

            if role_id in limited_roles.get("roles", []):
                limited_roles["roles"].remove(role_id)
                self.cog.save_limited_roles(guild_id, limited_roles)
                role = self.guild.get_role(role_id)
                name = role.mention if role else f"ID: {role_id}"
                await interaction.response.send_message(
                    t(L, "owner.177", v0=name), ephemeral=True)
            else:
                await interaction.response.send_message(
                    t(L, "owner.178"),
                    ephemeral=True)
        except ValueError:
            await interaction.response.send_message(t(L, "owner.176"), ephemeral=True)

class AlertsView(View):
    def __init__(self, cog, guild, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.guild = guild
        self.lang = lang
        translate_view_labels(self, lang, {
            "📡 Configure Channel": "owner.368",
            "🔔 Configure Role": "owner.346",
            "📡 Configure Channel": "owner.341",
            "🔔 Configure Role": "owner.342",
            "❌ Disable": "owner.343",
        })

    @discord.ui.button(label="📡 Configure Channel", style=discord.ButtonStyle.primary)
    async def setup_alerts_channel(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = SetupAlertsModal(self.cog, self.guild, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🔔 Configure Role", style=discord.ButtonStyle.secondary)
    async def setup_ping_role(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = SetupPingRoleModal(self.cog, self.guild, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="❌ Disable", style=discord.ButtonStyle.danger)
    async def disable_alerts(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        try:
            with open("data/owner_alerts.json", "r", encoding="utf-8") as f:
                alerts_config = json.load(f)

            if str(self.guild.id) in alerts_config:
                del alerts_config[str(self.guild.id)]

                with open("data/owner_alerts.json", "w", encoding="utf-8") as f:
                    json.dump(alerts_config, f, indent=4)

                await interaction.response.send_message(t(L, "owner.179"), ephemeral=True)
            else:
                await interaction.response.send_message(t(L, "owner.180"), ephemeral=True)
        except:
            await interaction.response.send_message(
                t(L, "owner.181"), ephemeral=True)

class SetupAlertsModal(Modal):
    def __init__(self, cog, guild, lang="en"):
        super().__init__(title=t(lang, "owner.039"))
        self.cog = cog
        self.guild = guild
        self.lang = lang

        self.channel_id = TextInput(
            label=t(lang, "records_system.017"),
            placeholder=t(lang, "owner.040"),
            required=True,
            max_length=20
        )
        self.add_item(self.channel_id)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            channel_id = int(self.channel_id.value)
            channel = self.guild.get_channel(channel_id)

            if not channel:
                await interaction.response.send_message(t(L, "support_system.064"), ephemeral=True)
                return

            os.makedirs("data", exist_ok=True)

            try:
                with open("data/owner_alerts.json", "r", encoding="utf-8") as f:
                    alerts_config = json.load(f)
            except:
                alerts_config = {}

            # new configuration format with channel and role
            guild_config = alerts_config.get(str(self.guild.id), {})
            if isinstance(guild_config, int):
                # convertit l'ancien format (juste l'ID du salon) vers le nouveau
                guild_config = {"channel": guild_config}

            guild_config["channel"] = channel_id
            alerts_config[str(self.guild.id)] = guild_config

            with open("data/owner_alerts.json", "w", encoding="utf-8") as f:
                json.dump(alerts_config, f, indent=4)

            await interaction.response.send_message(
                t(L, "owner.120", v0=channel.mention),
                ephemeral=True)
        except ValueError:
            await interaction.response.send_message(t(L, "owner.182"), ephemeral=True)

class SetupPingRoleModal(Modal):
    def __init__(self, cog, guild, lang="en"):
        super().__init__(title=t(lang, "owner.041"))
        self.cog = cog
        self.guild = guild
        self.lang = lang

        self.role_id = TextInput(
            label=t(lang, "role_embed_system.016"),
            placeholder=t(lang, "owner.042"),
            required=False,
            max_length=20
        )
        self.add_item(self.role_id)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            os.makedirs("data", exist_ok=True)

            try:
                with open("data/owner_alerts.json", "r", encoding="utf-8") as f:
                    alerts_config = json.load(f)
            except:
                alerts_config = {}

            guild_config = alerts_config.get(str(self.guild.id), {})
            if isinstance(guild_config, int):
                # convert the old format to the new format
                guild_config = {"channel": guild_config}

            if self.role_id.value.strip():
                role_id = int(self.role_id.value.strip())
                role = self.guild.get_role(role_id)

                if not role:
                    await interaction.response.send_message(t(L, "annonce.026"), ephemeral=True)
                    return

                guild_config["ping_role"] = role_id
                alerts_config[str(self.guild.id)] = guild_config

                with open("data/owner_alerts.json", "w", encoding="utf-8") as f:
                    json.dump(alerts_config, f, indent=4)

                await interaction.response.send_message(
                    t(L, "owner.183", v0=role.mention),
                    ephemeral=True)
            else:
                # enleve le role de ping si vide
                if "ping_role" in guild_config:
                    del guild_config["ping_role"]
                    alerts_config[str(self.guild.id)] = guild_config

                    with open("data/owner_alerts.json", "w", encoding="utf-8") as f:
                        json.dump(alerts_config, f, indent=4)

                await interaction.response.send_message(t(L, "owner.184"), ephemeral=True)
        except ValueError:
            await interaction.response.send_message(t(L, "owner.176"), ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(t(L, "role.008", v0=str(e)), ephemeral=True)

class ProtectionView(View):
    def __init__(self, cog, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.lang = lang
        translate_view_labels(self, lang, {
            "✅ Enable": "owner.344",
            "❌ Disable": "owner.343",
            "🧪 Test": "owner.345",
        })

    @discord.ui.button(label="✅ Enable", style=discord.ButtonStyle.success)
    async def enable_protection(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        self.cog.protection_enabled = True
        self.cog.config["protection_enabled"] = True
        self.cog.save_config()
        await interaction.response.send_message(t(L, "owner.043"), ephemeral=True)

    @discord.ui.button(label="❌ Disable", style=discord.ButtonStyle.danger)
    async def disable_protection(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        self.cog.protection_enabled = False
        self.cog.config["protection_enabled"] = False
        self.cog.save_config()
        await interaction.response.send_message(t(L, "owner.044"), ephemeral=True)

    @discord.ui.button(label="🧪 Test", style=discord.ButtonStyle.secondary)
    async def test_protection(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        try:
            # global system test
            embed = discord.Embed(
                title=t(L, "owner.121"),
                description=t(L, "owner.122"),
                color=0x3498db
            )

            # check l'etat des listeners
            protection_listeners = [
                "on_member_ban", "on_member_kick", "on_guild_channel_delete",
                "on_guild_role_delete", "on_member_update", "on_webhooks_update",
                "on_guild_update", "on_member_join", "on_bulk_message_delete",
                "on_guild_role_update"
            ]

            # check the protected roles
            guild_id = str(interaction.guild.id)
            limited_roles = self.cog.load_limited_roles(guild_id)
            protected_roles = limited_roles.get("roles", [])

            # check le salon d'alerte
            alerts_configured = False
            try:
                with open("data/owner_alerts.json", "r", encoding="utf-8") as f:
                    alerts_config = json.load(f)
                channel_id = alerts_config.get(str(interaction.guild.id))
                if channel_id:
                    channel = interaction.guild.get_channel(channel_id)
                    alerts_configured = channel is not None
            except:
                pass

            enabled_txt = t(L, "owner.045") if self.cog.protection_enabled else t(L, "owner.046")
            configured_txt = t(L, "owner.047") if alerts_configured else t(L, "tempvc.003")

            # test results
            test_results = []
            test_results.append(t(L, "owner.048", v0=enabled_txt))
            test_results.append(t(L, "owner.049", v0=len(protection_listeners)))
            test_results.append(t(L, "owner.050", v0=len(protected_roles)))
            test_results.append(t(L, "owner.051", v0='✅' if alerts_configured else '⚠️', v1=configured_txt))

            embed.add_field(
                name=t(L, "owner.063"),
                value="\n".join(test_results),
                inline=False
            )

            # envoie une notif de test
            await self.cog.send_admin_notification(
                interaction.guild,
                interaction.user,
                t(L, "owner.123"),
                t(L, "owner.124", v0=interaction.user.mention, v1='enabled' if self.cog.protection_enabled else 'disabled', v2=len(protection_listeners), v3=len(protected_roles), v4=configured_txt, v5='activée' if self.cog.protection_enabled else 'désactivée')
            )

            embed.add_field(
                name=t(L, "owner.125"),
                value=t(L, "owner.126"),
                inline=False
            )

            await interaction.response.send_message(embed=embed, ephemeral=True)

        except Exception as e:
            error_embed = discord.Embed(
                title=t(L, "owner.185"),
                description=t(L, "owner.186", v0=str(e)),
                color=0xe74c3c
            )
            await interaction.response.send_message(embed=error_embed, ephemeral=True)

class OwnerCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/bot_owners.json"
        self.MAIN_OWNER_ID = MAIN_OWNER_ID

        # configuration files for full protection
        self.alerts_config_file = "data/alerts_config.json"
        self.server_backup_file = "data/server_backup.json"
        self.dangerous_roles_file = "data/dangerous_roles.json"

        # cache pour les backups de roles et serveur
        self.roles_backup = {}
        self.server_backup = {}

        # cache of server images for restoration
        self.server_images_cache = {}

        # variable pour eviter les doubles notifs
        self.processed_events = set()

        # permissions considered dangerous
        self.DANGEROUS_PERMISSIONS = [
            "administrator", "manage_guild", "manage_roles", "manage_channels",
            "ban_members", "kick_members", "manage_messages", "manage_webhooks",
            "manage_nicknames", "mention_everyone"
        ]

        self.ensure_config_file()
        self.protection_enabled = self.config.get("protection_enabled", True)

        # init des fichiers de protection
        self.ensure_alerts_config_file()
        self.ensure_server_backup_file()
        self.ensure_dangerous_roles_file()

        print(f"🛡️ Full protection system initialized - State: {'✅ ACTIVE' if self.protection_enabled else '❌ INACTIVE'}")
        print(f"🔧 Configured owners: {len(self.config.get('principal_owners', []) + self.config.get('owners', []))} user(s)")

        # initialize backups at startup
        asyncio.create_task(self.initialize_backups())

        # lance le cache des images tout de suite et regulierement
        asyncio.create_task(self.immediate_cache_images())
        self.cache_server_images_task.start()

        # temporary whitelist to authorize legitimate role changes (ex: /rank)
        self.authorized_role_changes = {}  # {(guild_id, user_id, role_id): timestamp_expiration}

    def authorize_role_change(self, guild_id: int, user_id: int, role_id: int, duration: int = 10):
        """
        Temporarily authorize a role change to avoid false positives.
        Used by /rank, /addrole, etc.

        Args:
            guild_id: server ID
            user_id: ID of the user who will receive the role
            role_id: ID of the role to modify
            duration: Duration in seconds (default: 10s)
        """
        import time
        key = (guild_id, user_id, role_id)
        expiration = time.time() + duration
        self.authorized_role_changes[key] = expiration
        print(f"✅ Temporary authorization: User {user_id} can receive the role {role_id} for {duration}s")

    def is_role_change_authorized(self, guild_id: int, user_id: int, role_id: int) -> bool:
        """
        Checks whether a role change is authorized (temporary whitelist).

        Returns:
            True if the change is authorized, False otherwise
        """
        import time
        key = (guild_id, user_id, role_id)

        if key in self.authorized_role_changes:
            if time.time() < self.authorized_role_changes[key]:
                # the authorization is still valid
                return True
            else:
                # l'autorisation a expire, on la supprime
                del self.authorized_role_changes[key]

        return False

    def cleanup_expired_authorizations(self):
        """Clean up expired authorizations"""
        import time
        current_time = time.time()
        expired_keys = [key for key, exp_time in self.authorized_role_changes.items() if current_time > exp_time]

        for key in expired_keys:
            del self.authorized_role_changes[key]

    def ensure_alerts_config_file(self):
        """Create the alerts configuration file if it does not exist"""
        if not os.path.exists(self.alerts_config_file):
            with open(self.alerts_config_file, 'w') as f:
                json.dump({"guilds": {}}, f, indent=2)

    def ensure_server_backup_file(self):
        """Create the server backup file if it does not exist"""
        if not os.path.exists(self.server_backup_file):
            with open(self.server_backup_file, 'w') as f:
                json.dump({}, f)

    def ensure_dangerous_roles_file(self):
        """Create the dangerous roles file if it does not exist"""
        if not os.path.exists(self.dangerous_roles_file):
            with open(self.dangerous_roles_file, 'w') as f:
                json.dump({}, f)

    async def initialize_backups(self):
        """Initialize backups at startup"""
        try:
            await self.bot.wait_until_ready()
            await asyncio.sleep(2)  # wait for the bot to be fully ready

            for guild in self.bot.guilds:
                # backup tous les roles
                for role in guild.roles:
                    if role != guild.default_role:
                        await self.backup_role_info(role)

                # perform a full server backup
                await self.backup_complete_server(guild)

                # detecte et enregistre les roles dangereux
                await self.detect_and_register_dangerous_roles(guild)

            print("✅ Role and server backup cache initialized")
        except Exception as e:
            print(f"❌ Error while initializing the role cache: {e}")

    @tasks.loop(minutes=30)  # cache images every 30 minutes
    async def cache_server_images_task(self):
        """Periodic server image caching task"""
        try:
            for guild in self.bot.guilds:
                await self.cache_server_images(guild)
        except Exception as e:
            print(f"❌ Error while caching images: {e}")

    @cache_server_images_task.before_loop
    async def before_cache_task(self):
        """Wait for the bot to be ready before starting the cache"""
        await self.bot.wait_until_ready()
        await asyncio.sleep(10)  # attend 10 sec apres le demarrage

    async def immediate_cache_images(self):
        """Immediate image caching at startup"""
        try:
            await self.bot.wait_until_ready()
            await asyncio.sleep(5)  # wait for the bot to be ready

            for guild in self.bot.guilds:
                await self.cache_server_images(guild)

            print("✅ Immediate image caching completed")
        except Exception as e:
            print(f"❌ Error during immediate caching: {e}")

    async def cache_server_images(self, guild):
        """Cache the server images for restoration"""
        try:
            guild_id = str(guild.id)
            if guild_id not in self.server_images_cache:
                self.server_images_cache[guild_id] = {}
            
            # cache l'icone
            if guild.icon:
                try:
                    icon_bytes = await guild.icon.read()
                    self.server_images_cache[guild_id]['icon'] = icon_bytes
                    print(f"✅ Icon of server {guild.name} cached")
                except:
                    pass
            else:
                self.server_images_cache[guild_id]['icon'] = None
            
            # cache the banner
            if guild.banner:
                try:
                    banner_bytes = await guild.banner.read()
                    self.server_images_cache[guild_id]['banner'] = banner_bytes
                    print(f"✅ Banner of server {guild.name} cached")
                except:
                    pass
            else:
                self.server_images_cache[guild_id]['banner'] = None
            
            # cache l'image splash d'invitation
            if guild.splash:
                try:
                    splash_bytes = await guild.splash.read()
                    self.server_images_cache[guild_id]['splash'] = splash_bytes
                    print(f"✅ Invite splash image of server {guild.name} cached")
                except:
                    pass
            else:
                self.server_images_cache[guild_id]['splash'] = None
            
            # cache the discovery image
            if guild.discovery_splash:
                try:
                    discovery_bytes = await guild.discovery_splash.read()
                    self.server_images_cache[guild_id]['discovery_splash'] = discovery_bytes
                    print(f"✅ Discovery image of server {guild.name} cached")
                except:
                    pass
            else:
                self.server_images_cache[guild_id]['discovery_splash'] = None
                
        except Exception as e:
            print(f"❌ Error while caching images for {guild.name}: {e}")

    def is_role_dangerous(self, role):
        """Check if a role has dangerous permissions"""
        permissions = role.permissions
        
        if permissions.administrator:
            return True
        
        dangerous_count = sum([
            permissions.manage_guild,
            permissions.manage_roles,
            permissions.manage_channels,
            permissions.ban_members,
            permissions.kick_members,
            permissions.manage_messages,
            permissions.manage_webhooks,
            permissions.mention_everyone
        ])
        
        return dangerous_count >= 2

    async def backup_complete_server(self, guild):
        """Fully back up a server"""
        try:
            backup_data = {
                "name": guild.name,
                "description": guild.description,
                "icon_url": str(guild.icon.url) if guild.icon else None,
                "banner_url": str(guild.banner.url) if guild.banner else None,
                "verification_level": guild.verification_level.value,
                "default_notifications": guild.default_notifications.value,
                "explicit_content_filter": guild.explicit_content_filter.value,
                "mfa_level": guild.mfa_level.value,
                "channels": {},
                "roles": {},
                "categories": {},
                "backup_timestamp": datetime.datetime.now().isoformat()
            }
            
            # backup toutes les categories
            for category in guild.categories:
                backup_data["categories"][str(category.id)] = {
                    "name": category.name,
                    "position": category.position,
                    "overwrites": {}
                }
                
                for target, overwrite in category.overwrites.items():
                    target_type = "role" if isinstance(target, discord.Role) else "member"
                    backup_data["categories"][str(category.id)]["overwrites"][str(target.id)] = {
                        "type": target_type,
                        "allow": overwrite.pair()[0].value,
                        "deny": overwrite.pair()[1].value
                    }
            
            # back up all channels
            for channel in guild.channels:
                if isinstance(channel, (discord.TextChannel, discord.VoiceChannel, discord.ForumChannel)):
                    channel_data = {
                        "name": channel.name,
                        "type": str(channel.type),
                        "position": channel.position,
                        "category_id": channel.category_id,
                        "overwrites": {}
                    }
                    
                    if isinstance(channel, discord.TextChannel):
                        channel_data.update({
                            "topic": channel.topic,
                            "nsfw": channel.nsfw,
                            "slowmode_delay": channel.slowmode_delay
                        })
                    elif isinstance(channel, discord.VoiceChannel):
                        channel_data.update({
                            "bitrate": channel.bitrate,
                            "user_limit": channel.user_limit
                        })
                    
                    for target, overwrite in channel.overwrites.items():
                        target_type = "role" if isinstance(target, discord.Role) else "member"
                        channel_data["overwrites"][str(target.id)] = {
                            "type": target_type,
                            "allow": overwrite.pair()[0].value,
                            "deny": overwrite.pair()[1].value
                        }
                    
                    backup_data["channels"][str(channel.id)] = channel_data
            
            # backup tous les roles
            for role in guild.roles:
                if role != guild.default_role:
                    backup_data["roles"][str(role.id)] = {
                        "name": role.name,
                        "color": role.color.value,
                        "hoist": role.hoist,
                        "mentionable": role.mentionable,
                        "position": role.position,
                        "permissions": role.permissions.value,
                        "is_dangerous": self.is_role_dangerous(role)
                    }
            
            # save to the file
            with open(self.server_backup_file, 'r') as f:
                all_backups = json.load(f)
            
            all_backups[str(guild.id)] = backup_data
            
            with open(self.server_backup_file, 'w') as f:
                json.dump(all_backups, f, indent=2)
            
            print(f"✅ Full backup of server {guild.name} completed")
            
        except Exception as e:
            print(f"❌ Error while backing up the server: {e}")

    async def backup_role_info(self, role):
        """Back up the information of a specific role"""
        try:
            backup_data = {}
            if os.path.exists(self.server_backup_file):
                with open(self.server_backup_file, 'r') as f:
                    backup_data = json.load(f)
            
            guild_id = str(role.guild.id)
            if guild_id not in backup_data:
                backup_data[guild_id] = {"roles": {}}
            elif "roles" not in backup_data[guild_id]:
                backup_data[guild_id]["roles"] = {}
            
            role_data = {
                "name": role.name,
                "permissions": role.permissions.value,
                "color": role.color.value,
                "hoist": role.hoist,
                "mentionable": role.mentionable,
                "position": role.position,
                "created_at": role.created_at.isoformat() if role.created_at else None,
                "backup_timestamp": datetime.datetime.now().isoformat(),
                "is_dangerous": self.is_role_dangerous(role)
            }
            
            backup_data[guild_id]["roles"][str(role.id)] = role_data
            
            with open(self.server_backup_file, 'w') as f:
                json.dump(backup_data, f, indent=2)
                
        except Exception as e:
            print(f"Error while backing up the role {role.name}: {e}")

    async def detect_and_register_dangerous_roles(self, guild):
        """Automatically detect and register dangerous roles"""
        try:
            with open(self.dangerous_roles_file, 'r') as f:
                dangerous_roles = json.load(f)
            
            guild_id = str(guild.id)
            if guild_id not in dangerous_roles:
                dangerous_roles[guild_id] = {}
            
            new_dangerous_roles = []
            
            for role in guild.roles:
                if role != guild.default_role and self.is_role_dangerous(role):
                    role_id = str(role.id)
                    
                    if role_id not in dangerous_roles[guild_id]:
                        dangerous_roles[guild_id][role_id] = {
                            "name": role.name,
                            "permissions": role.permissions.value,
                            "detected_at": datetime.datetime.now().isoformat(),
                            "auto_detected": True
                        }
                        new_dangerous_roles.append(role.name)
                        print(f"🚨 New dangerous role detected: {role.name} (ID: {role.id})")
            
            with open(self.dangerous_roles_file, 'w') as f:
                json.dump(dangerous_roles, f, indent=2)
            
            if new_dangerous_roles:
                print(f"🛡️ {len(new_dangerous_roles)} new dangerous roles registered for protection")
            
        except Exception as e:
            print(f"❌ Error while detecting dangerous roles: {e}")

    async def remove_admin_roles_from_user(self, member):
        """Remove all administrative roles from a user"""
        if not self.protection_enabled:
            return []
            
        roles_removed = []
        guild_id = str(member.guild.id)
        limited_roles = self.load_limited_roles(guild_id)
        
        for role in member.roles:
            if role.id in limited_roles.get("roles", []):
                try:
                    await member.remove_roles(role, reason="🛡️ Automatic protection")
                    roles_removed.append(role)
                    print(f"🚫 Role {role.name} removed from {member.name}")
                except Exception as e:
                    print(f"Error while removing the role {role.name}: {e}")
                    
        return roles_removed

    async def _remove_processed_event(self, event_id, delay):
        """Remove a processed event after a delay"""
        await asyncio.sleep(delay)
        if event_id in self.processed_events:
            self.processed_events.remove(event_id)
        
        # init les backups au demarrage
        asyncio.create_task(self.initialize_backups())

    def verify_listeners(self):
        """Check that all protection listeners are active"""
        try:
            protection_listeners = [
                "on_member_ban", "on_member_kick", "on_guild_channel_delete", 
                "on_guild_role_delete", "on_member_update", "on_webhooks_update",
                "on_guild_update", "on_member_join", "on_bulk_message_delete",
                "on_guild_role_update"
            ]
            
            active_listeners = []
            for listener in protection_listeners:
                if hasattr(self, listener):
                    active_listeners.append(listener)
            
            print(f"🎯 Active protection listeners: {len(active_listeners)}/{len(protection_listeners)}")
            if len(active_listeners) != len(protection_listeners):
                print(f"⚠️ Missing listeners: {set(protection_listeners) - set(active_listeners)}")
        except Exception as e:
            print(f"❌ Listener verification error: {e}")

    def ensure_config_file(self):
        """Create the configuration file if it does not exist"""
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(self.config_file):
            default_config = {
                "principal_owners": [self.MAIN_OWNER_ID],
                "owners": [],
                "protection_enabled": True
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, indent=4)
        
        # load the configuration
        with open(self.config_file, 'r', encoding='utf-8') as f:
            self.config = json.load(f)

    def save_config(self):
        """Save the configuration"""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=4)

    def reload_config(self):
        """Reload the configuration from the JSON file."""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
                    self.protection_enabled = self.config.get("protection_enabled", True)
        except Exception as e:
            print(f"Error while reloading the owner config: {e}")

    async def is_owner(self, user_id: int) -> bool:
        """Checks whether the user is a bot owner (asynchronous method)."""
        if user_id == self.MAIN_OWNER_ID:
            return True
        if user_id == self.bot.user.id:
            return True
        
        self.reload_config()
        
        return (user_id in self.config.get("principal_owners", []) or 
                user_id in self.config.get("owners", []))

    def is_bot_owner(self, user_id: int) -> bool:
        """Checks whether the user is a bot owner (synchronous method)."""
        if user_id == self.MAIN_OWNER_ID:
            return True
        if user_id == self.bot.user.id:
            return True
        
        self.reload_config()
        
        return (user_id in self.config.get("principal_owners", []) or 
                user_id in self.config.get("owners", []))

    def ensure_limited_roles_file(self):
        """Create the limited roles file if it does not exist"""
        os.makedirs("data", exist_ok=True)
        limited_roles_file = "data/limited_roles.json"
        if not os.path.exists(limited_roles_file):
            with open(limited_roles_file, 'w', encoding='utf-8') as f:
                json.dump({"guilds": {}}, f, indent=4)

    def load_limited_roles(self, guild_id):
        """Load the limited roles for a server"""
        self.ensure_limited_roles_file()
        try:
            with open("data/limited_roles.json", 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get("guilds", {}).get(guild_id, {"enabled": False, "roles": []})
        except:
            return {"enabled": False, "roles": []}

    def save_limited_roles(self, guild_id, roles_data):
        """Save the limited roles for a server"""
        self.ensure_limited_roles_file()
        try:
            with open("data/limited_roles.json", 'r', encoding='utf-8') as f:
                data = json.load(f)
        except:
            data = {"guilds": {}}
        
        data["guilds"][guild_id] = roles_data
        
        with open("data/limited_roles.json", 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)

    async def send_admin_notification(self, guild, user, action, details=""):
        """Send an admin notification to the bot owners with an optional ping"""
        try:
            embed = discord.Embed(
                title=action,
                description=details,
                color=0xff0000,
                timestamp=datetime.datetime.utcnow()
            )
            
            if user:
                embed.add_field(
                    name=t(get_language(guild), "remove_sanctions.033"),
                    value=f"{user.mention} ({user.name}#{user.discriminator})\nID: {user.id}",
                    inline=False
                )
            
            embed.add_field(
                name=t(get_language(guild), "help_optimized.064"), 
                value=f"{guild.name}\nID: {guild.id}",
                inline=False
            )
            
            embed.set_footer(text=t(get_language(guild), "owner.127"))
            
            # check si un salon d'alerte est configure pour ce serveur
            try:
                with open("data/owner_alerts.json", "r", encoding="utf-8") as f:
                    alerts_config = json.load(f)
                    
                guild_config = alerts_config.get(str(guild.id))
                if guild_config:
                    # support the old format (just the channel ID) and the new format (object with channel and role)
                    if isinstance(guild_config, int):
                        channel_id = guild_config
                        ping_role_id = None
                    else:
                        channel_id = guild_config.get("channel")
                        ping_role_id = guild_config.get("ping_role")
                    
                    if channel_id:
                        channel = guild.get_channel(channel_id)
                        if channel:
                            # prepare le message de ping si un role est configure
                            ping_message = ""
                            if ping_role_id:
                                role = guild.get_role(ping_role_id)
                                if role:
                                    ping_message = f"{role.mention} "
                                    print(f"🔔 Pinging the role {role.name} for protection alert")
                            
                            # send the message with an optional ping
                        if ping_message:
                            await channel.send(content=ping_message, embed=embed)
                        else:
                            await channel.send(embed=embed)
                        
                        print(f"✅ Protection notification sent in the alert channel {channel.name}")
                        return
                    else:
                        print(f"⚠️ Alert channel {channel_id} not found")
            except FileNotFoundError:
                print("⚠️ File owner_alerts.json not found")
            except Exception as e:
                print(f"⚠️ Error while reading the alerts config: {e}")
            
            # fallback : envoie aux owners en DM
            for owner_id in self.config.get("principal_owners", []) + self.config.get("owners", []):
                try:
                    owner = self.bot.get_user(owner_id)
                    if owner:
                        await owner.send(embed=embed)
                        print(f"✅ Notification sent via DM to {owner.name}")
                except Exception as e:
                    print(f"❌ Unable to send notification to owner {owner_id}: {e}")
                    
        except Exception as e:
            print(f"❌ Error while sending admin notification: {e}")

    @app_commands.command(name="owner", description="🔧 Bot management panel (Owners)")
    async def owner_panel(self, interaction: discord.Interaction):
        """Main management panel for owners"""
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(t(get_language(interaction), "role_embed_system.049"), ephemeral=True)
            return
        L = get_language(interaction)
        
        embed = discord.Embed(
            title=t(L, "owner.052"),
            description=t(L, "owner.053"),
            color=0x3498db,
            timestamp=discord.utils.utcnow()
        )
        
        embed.add_field(
            name="👑 Owners",
            value=t(L, "owner.054"),
            inline=True
        )
        
        embed.add_field(
            name=t(L, "owner.055"),
            value=t(L, "owner.056"),
            inline=True
        )
        
        embed.add_field(
            name=t(L, "owner.057"),
            value=t(L, "owner.058"),
            inline=True
        )
        
        embed.add_field(
            name=t(L, "help_optimized.205"),
            value=t(L, "owner.059"),
            inline=True
        )
        
        embed.set_footer(text=t(L, "owner.060"))
        
        view = OwnerManagementView(self, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @app_commands.command(name="force-protection-test", description="🧪 Forced protection system test")
    async def force_protection_test(self, interaction: discord.Interaction):
        """Forced protection system test"""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(t(L, "role_embed_system.049"), ephemeral=True)
            return
        
        embed = discord.Embed(
            title=t(L, "owner.061"),
            description=t(L, "owner.062"),
            color=0x3498db,
            timestamp=discord.utils.utcnow()
        )
        
        test_results = []
        
        # test 1: protection state
        test_results.append(t(L, "owner.005", v0='🟢 ENABLED' if self.protection_enabled else '🔴 DISABLED', v1='🟢 ACTIVÉE' if self.protection_enabled else '🔴 DÉSACTIVÉE'))
        
        # test 2 : config des owners
        owners_count = len(self.config.get("principal_owners", []) + self.config.get("owners", []))
        test_results.append(t(L, "owner.006", v0=owners_count))
        
        # test 3: protected roles
        guild_id = str(interaction.guild.id)
        limited_roles = self.load_limited_roles(guild_id)
        protected_count = len(limited_roles.get("roles", []))
        protection_enabled = limited_roles.get("enabled", False)
        test_results.append(t(L, "owner.007", v0='✅' if protection_enabled else '⚠️', v1='Enabled' if protection_enabled else 'Disabled', v2=protected_count, v3='activée' if protection_enabled else 'désactivée'))
        
        # test 4 : salon d'alerte
        alerts_configured = False
        alert_channel = None
        try:
            with open("data/owner_alerts.json", "r", encoding="utf-8") as f:
                alerts_config = json.load(f)
            channel_id = alerts_config.get(str(interaction.guild.id))
            if channel_id:
                alert_channel = interaction.guild.get_channel(channel_id)
                alerts_configured = alert_channel is not None
        except:
            pass
        
        test_results.append(t(L, "owner.008", v0='✅' if alerts_configured else '⚠️', v1='Configured' if alerts_configured else 'Not configured', v2='configuré' if alerts_configured else 'non configuré'))
        
        # test 5: active listeners
        protection_listeners = [
            "on_member_ban", "on_member_kick", "on_guild_channel_delete", 
            "on_guild_role_delete", "on_member_update", "on_webhooks_update",
            "on_guild_update", "on_member_join", "on_bulk_message_delete",
            "on_guild_role_update"
        ]
        
        active_listeners = sum(1 for listener in protection_listeners if hasattr(self, listener))
        test_results.append(t(L, "owner.009", v0=active_listeners, v1=len(protection_listeners)))
        
        # test 6 : perms du bot
        bot_member = interaction.guild.get_member(self.bot.user.id)
        has_manage_roles = bot_member.guild_permissions.manage_roles if bot_member else False
        has_view_audit_log = bot_member.guild_permissions.view_audit_log if bot_member else False
        
        test_results.append(t(L, "owner.010", v0='✅' if has_manage_roles else '❌', v1='Yes' if has_manage_roles else 'No', v2='oui' if has_manage_roles else 'non'))
        test_results.append(t(L, "owner.011", v0='✅' if has_view_audit_log else '❌', v1='Yes' if has_view_audit_log else 'No', v2='oui' if has_view_audit_log else 'non'))
        
        embed.add_field(
            name=t(L, "owner.063"),
            value="\n".join(test_results),
            inline=False
        )
        
        # notification test
        try:
            await self.send_admin_notification(
                interaction.guild,
                interaction.user,
                t(L, "owner.128"),
                t(L, "owner.129", v0=interaction.user.mention, v1=interaction.guild.name, v2=int(discord.utils.utcnow().timestamp()), v3='\n'.join(test_results))
            )
            
            embed.add_field(
                name=t(L, "owner.130"),
                value=t(L, "owner.131"),
                inline=False
            )
            
        except Exception as e:
            embed.add_field(
                name=t(L, "owner.130"),
                value=t(L, "role.008", v0=str(e)),
                inline=False
            )
        
        # verdict final
        critical_issues = []
        if not self.protection_enabled:
            critical_issues.append(t(L, "owner.064"))
        if not has_manage_roles:
            critical_issues.append(t(L, "owner.065"))
        if not has_view_audit_log:
            critical_issues.append(t(L, "owner.066"))
        if not protection_enabled and protected_count > 0:
            critical_issues.append(t(L, "owner.067"))
        
        if critical_issues:
            embed.add_field(
                name=t(L, "owner.132"),
                value="• " + "\n• ".join(critical_issues),
                inline=False
            )
            embed.color = 0xe74c3c
        else:
            embed.add_field(
                name=t(L, "owner.133"),
                value=t(L, "owner.134"),
                inline=False
            )
        embed.set_footer(text=t(L, "owner.068"))
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="repair-protection", description="🔧 Repair and re-enable the protection system")
    async def repair_protection(self, interaction: discord.Interaction):
        """Fully repair and re-enable the protection system"""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(t(L, "role_embed_system.049"), ephemeral=True)
            return
        
        embed = discord.Embed(
            title=t(L, "owner.069"),
            description=t(L, "owner.070"),
            color=0xf39c12,
            timestamp=discord.utils.utcnow()
        )
        
        repairs = []
        
        # repair 1: enable general protection
        if not self.protection_enabled:
            self.protection_enabled = True
            self.config["protection_enabled"] = True
            self.save_config()
            repairs.append(t(L, "owner.071"))
        else:
            repairs.append(t(L, "owner.072"))
        
        # reparation 2 : active la protection des roles pour ce serveur
        guild_id = str(interaction.guild.id)
        limited_roles = self.load_limited_roles(guild_id)
        if not limited_roles.get("enabled", False) and limited_roles.get("roles", []):
            limited_roles["enabled"] = True
            self.save_limited_roles(guild_id, limited_roles)
            repairs.append(t(L, "owner.073", v0=len(limited_roles.get('roles', []))))
        elif limited_roles.get("enabled", False):
            repairs.append(t(L, "owner.135", v0=len(limited_roles.get('roles', []))))
        else:
            repairs.append(t(L, "owner.136"))
        
        # repair 3: check the bot's permissions
        bot_member = interaction.guild.get_member(self.bot.user.id)
        if bot_member:
            missing_perms = []
            if not bot_member.guild_permissions.manage_roles:
                missing_perms.append("Manage Roles")
            if not bot_member.guild_permissions.view_audit_log:
                missing_perms.append("View Audit Log")
            if not bot_member.guild_permissions.manage_channels:
                missing_perms.append("Manage Channels")
            
            if missing_perms:
                repairs.append(t(L, "owner.137", v0=', '.join(missing_perms)))
                embed.add_field(
                    name=t(L, "owner.187"),
                    value=t(L, "owner.188", v0=chr(10).join(missing_perms)),
                    inline=False
                )
            else:
                repairs.append(t(L, "owner.138"))
        
        embed.add_field(
            name=t(L, "owner.074"),
            value="\n".join(repairs),
            inline=False
        )
        
        # test final du systeme
        try:
            await self.send_admin_notification(
                interaction.guild,
                interaction.user,
                t(L, "owner.139"),
                t(L, "owner.140", v0=interaction.user.mention, v1=interaction.guild.name, v2='\n'.join(repairs))
            )
            
            embed.add_field(
                name=t(L, "owner.141"),
                value=t(L, "owner.142"),
                inline=False
            )
            embed.color = 0x2ecc71
            
        except Exception as e:
            embed.add_field(
                name=t(L, "owner.189"),
                value=t(L, "owner.186", v0=str(e)),
                inline=False
            )
            embed.color = 0xe74c3c
        
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # =================================================================
    # LISTENERS DE PROTECTION AUTO (SYSTEME COMPLET)
    # =================================================================
    
    @commands.Cog.listener()
    async def on_guild_update(self, before, after):
        """Monitor and restore server modifications (name, icon, banner, etc.)"""
        if not self.protection_enabled:
            return
            
        try:
            changes = []
            restore_needed = False
            
            # check all possible changes
            if before.name != after.name:
                changes.append(f"Name: {before.name} → {after.name}")
                restore_needed = True
            
            if before.icon != after.icon:
                changes.append("Server icon modified")
                restore_needed = True
            
            if before.banner != after.banner:
                changes.append("Server banner modified")
                restore_needed = True
            
            if before.description != after.description:
                changes.append("Description modified")
                restore_needed = True
            
            if before.verification_level != after.verification_level:
                changes.append(f"Verification level: {before.verification_level} → {after.verification_level}")
                restore_needed = True
            
            if before.default_notifications != after.default_notifications:
                changes.append("Default notifications modified")
                restore_needed = True
            
            if before.explicit_content_filter != after.explicit_content_filter:
                changes.append("Explicit content filter modified")
                restore_needed = True
            
            if before.mfa_level != after.mfa_level:
                changes.append("MFA level modified")
                restore_needed = True
            
            # parametres avances en plus
            if before.splash != after.splash:
                changes.append("Invite splash image modified")
                restore_needed = True
            
            if before.discovery_splash != after.discovery_splash:
                changes.append("Discovery image modified")
                restore_needed = True
            
            if before.vanity_url_code != after.vanity_url_code:
                changes.append(f"Custom URL: {before.vanity_url_code} → {after.vanity_url_code}")
                restore_needed = True
            
            if before.preferred_locale != after.preferred_locale:
                changes.append(f"Preferred language: {before.preferred_locale} → {after.preferred_locale}")
                restore_needed = True
            
            if before.nsfw_level != after.nsfw_level:
                changes.append(f"NSFW level: {before.nsfw_level} → {after.nsfw_level}")
                restore_needed = True
            
            # check the system channels
            if before.system_channel != after.system_channel:
                changes.append("System channel modified")
                restore_needed = True
            
            if before.rules_channel != after.rules_channel:
                changes.append("Rules channel modified")
                restore_needed = True
            
            if before.public_updates_channel != after.public_updates_channel:
                changes.append("Public updates channel modified")
                restore_needed = True
            
            if before.afk_channel != after.afk_channel:
                changes.append("AFK channel modified")
                restore_needed = True
            
            if before.afk_timeout != after.afk_timeout:
                changes.append(f"AFK timeout: {before.afk_timeout}s -> {after.afk_timeout}s")
                restore_needed = True
            
            if changes and restore_needed:
                # recup qui a modifie le serveur
                async for entry in after.audit_logs(action=discord.AuditLogAction.guild_update, limit=1):
                    user = entry.user
                    
                    # if not a bot owner
                    if not self.is_bot_owner(user.id):
                        print(f"🚨 UNAUTHORIZED SERVER MODIFICATION by {user.display_name}")
                        
                        # enleve les roles administratifs
                        member = after.get_member(user.id)
                        if member:
                            await self.remove_admin_roles_from_user(member)
                        
                        # complete and aggressive server restoration
                        restoration_info = ""
                        restoration_details = []
                        
                        try:
                            print(f"🔄 STARTING COMPLETE SERVER RESTORATION...")
                            
                            # 1. restaure toutes les images du serveur depuis le cache
                            images_restored = []
                            guild_id = str(after.id)
                            cached_images = self.server_images_cache.get(guild_id, {})
                            
                            # server icon
                            if before.icon != after.icon:
                                try:
                                    # utilise le cache d'abord, puis before.icon en fallback
                                    cached_icon = cached_images.get('icon')
                                    if cached_icon is not None:
                                        await after.edit(icon=cached_icon, reason=t(after, "owner.348"))
                                        images_restored.append(t(get_language(after), "owner.319"))
                                        print(f"✅ Server icon restored from cache")
                                    elif before.icon:
                                        icon_bytes = await before.icon.read()
                                        await after.edit(icon=icon_bytes, reason=t(after, "owner.349"))
                                        images_restored.append(t(get_language(after), "owner.323"))
                                        print(f"✅ Server icon restored from before")
                                    else:
                                        await after.edit(icon=None, reason="🛡️ Unauthorized icon removal")
                                        images_restored.append(t(get_language(after), "owner.324"))
                                        print(f"✅ Icon removed (restored to empty state)")
                                except Exception as e:
                                    print(f"❌ Icon restoration failed: {e}")
                            
                            # server banner
                            if before.banner != after.banner:
                                try:
                                    # utilise le cache d'abord, puis before.banner en fallback
                                    cached_banner = cached_images.get('banner')
                                    if cached_banner is not None:
                                        await after.edit(banner=cached_banner, reason=t(after, "owner.350"))
                                        images_restored.append(t(get_language(after), "owner.320"))
                                        print(f"✅ Server banner restored from cache")
                                    elif before.banner:
                                        banner_bytes = await before.banner.read()
                                        await after.edit(banner=banner_bytes, reason=t(after, "owner.351"))
                                        images_restored.append(t(get_language(after), "owner.325"))
                                        print(f"✅ Server banner restored from before")
                                    else:
                                        await after.edit(banner=None, reason="🛡️ Unauthorized banner removal")
                                        images_restored.append(t(get_language(after), "owner.326"))
                                        print(f"✅ Banner removed (restored to empty state)")
                                except Exception as e:
                                    print(f"❌ Banner restoration failed: {e}")
                            
                            # invitation image (splash)
                            if before.splash != after.splash:
                                try:
                                    # utilise le cache d'abord, puis before.splash en fallback
                                    cached_splash = cached_images.get('splash')
                                    if cached_splash is not None:
                                        await after.edit(splash=cached_splash, reason="🛡️ Restore invitation image (cache)")
                                        images_restored.append(t(get_language(after), "owner.321"))
                                        print(f"✅ Invitation image restored from cache")
                                    elif before.splash:
                                        splash_bytes = await before.splash.read()
                                        await after.edit(splash=splash_bytes, reason="🛡️ Restore invitation image")
                                        images_restored.append(t(get_language(after), "owner.327"))
                                        print(f"✅ Invitation image restored from before")
                                    else:
                                        await after.edit(splash=None, reason="🛡️ Unauthorized invitation image removal")
                                        images_restored.append(t(get_language(after), "owner.328"))
                                        print(f"✅ Invitation image removed (restored to empty state)")
                                except Exception as e:
                                    print(f"❌ Invitation image restoration failed: {e}")
                            
                            # discovery image
                            if before.discovery_splash != after.discovery_splash:
                                try:
                                    # utilise le cache d'abord, puis before.discovery_splash en fallback
                                    cached_discovery = cached_images.get('discovery_splash')
                                    if cached_discovery is not None:
                                        await after.edit(discovery_splash=cached_discovery, reason="🛡️ Restore discovery image (cache)")
                                        images_restored.append(t(get_language(after), "owner.322"))
                                        print(f"✅ Discovery image restored from cache")
                                    elif before.discovery_splash:
                                        discovery_bytes = await before.discovery_splash.read()
                                        await after.edit(discovery_splash=discovery_bytes, reason="🛡️ Restore discovery image")
                                        images_restored.append(t(get_language(after), "owner.329"))
                                        print(f"✅ Discovery image restored from before")
                                    else:
                                        await after.edit(discovery_splash=None, reason="🛡️ Unauthorized discovery image removal")
                                        images_restored.append(t(get_language(after), "owner.330"))
                                        print(f"✅ Discovery image removed (restored to empty state)")
                                except Exception as e:
                                    print(f"❌ Discovery image restoration failed: {e}")
                            
                            if images_restored:
                                restoration_details.append(f"🖼️ Images restored: {', '.join(images_restored)}")
                                
                            # update the cache after successful restoration
                            if images_restored:
                                asyncio.create_task(self.cache_server_images(after))
                            
                            # 2. restaure toutes les proprietes du serveur
                            server_props_restored = []
                            
                            # server name
                            if before.name != after.name:
                                try:
                                    await after.edit(name=before.name, reason=t(after, "owner.352"))
                                    server_props_restored.append(t(get_language(after), "owner.306", v0=after.name, v1=before.name))
                                    print(f"✅ Server name restored: {before.name}")
                                except Exception as e:
                                    print(f"❌ Name restoration failed: {e}")
                            
                            # description du serveur
                            if before.description != after.description:
                                try:
                                    await after.edit(description=before.description, reason=t(after, "owner.353"))
                                    server_props_restored.append(t(get_language(after), "owner.307"))
                                    print(f"✅ Server description restored")
                                except Exception as e:
                                    print(f"❌ Description restoration failed: {e}")
                            
                            # verification level
                            if before.verification_level != after.verification_level:
                                try:
                                    await after.edit(verification_level=before.verification_level, reason="🛡️ Restore verification level")
                                    server_props_restored.append(t(get_language(after), "owner.308", v0=after.verification_level.name, v1=before.verification_level.name))
                                    print(f"✅ Verification level restored: {before.verification_level.name}")
                                except Exception as e:
                                    print(f"❌ Verification level restoration failed: {e}")
                            
                            # notifications par defaut
                            if before.default_notifications != after.default_notifications:
                                try:
                                    await after.edit(default_notifications=before.default_notifications, reason="🛡️ Restore notifications")
                                    server_props_restored.append(t(get_language(after), "owner.309", v0=after.default_notifications.name, v1=before.default_notifications.name))
                                    print(f"✅ Default notifications restored: {before.default_notifications.name}")
                                except Exception as e:
                                    print(f"❌ Notifications restoration failed: {e}")
                            
                            # explicit content filter
                            if before.explicit_content_filter != after.explicit_content_filter:
                                try:
                                    await after.edit(explicit_content_filter=before.explicit_content_filter, reason="🛡️ Restore content filter")
                                    server_props_restored.append(t(get_language(after), "owner.310", v0=after.explicit_content_filter.name, v1=before.explicit_content_filter.name))
                                    print(f"✅ Content filter restored: {before.explicit_content_filter.name}")
                                except Exception as e:
                                    print(f"❌ Content filter restoration failed: {e}")
                            
                            # niveau MFA
                            if before.mfa_level != after.mfa_level:
                                try:
                                    await after.edit(mfa_level=before.mfa_level, reason="🛡️ Restore MFA level")
                                    server_props_restored.append(t(get_language(after), "owner.311", v0=after.mfa_level.name, v1=before.mfa_level.name))
                                    print(f"✅ MFA level restored: {before.mfa_level.name}")
                                except Exception as e:
                                    print(f"❌ MFA restoration failed: {e}")
                            
                            # preferred locale
                            if before.preferred_locale != after.preferred_locale:
                                try:
                                    await after.edit(preferred_locale=before.preferred_locale, reason="🛡️ Restore locale")
                                    server_props_restored.append(t(get_language(after), "owner.312", v0=after.preferred_locale, v1=before.preferred_locale))
                                    print(f"✅ Preferred locale restored: {before.preferred_locale}")
                                except Exception as e:
                                    print(f"❌ Locale restoration failed: {e}")
                            
                            # niveau NSFW
                            if before.nsfw_level != after.nsfw_level:
                                try:
                                    await after.edit(nsfw_level=before.nsfw_level, reason="🛡️ Restore NSFW level")
                                    server_props_restored.append(t(get_language(after), "owner.313", v0=after.nsfw_level.name, v1=before.nsfw_level.name))
                                    print(f"✅ NSFW level restored: {before.nsfw_level.name}")
                                except Exception as e:
                                    print(f"❌ NSFW restoration failed: {e}")
                            
                            if server_props_restored:
                                restoration_details.append(f"⚙️ Properties restored: {', '.join(server_props_restored)}")
                            
                            # 3. restore all system channels
                            channels_restored = []
                            
                            # salon systeme
                            if before.system_channel != after.system_channel:
                                try:
                                    await after.edit(system_channel=before.system_channel, reason=t(after, "owner.354"))
                                    channels_restored.append(t(get_language(after), "owner.314"))
                                    print(f"✅ System channel restored")
                                except Exception as e:
                                    print(f"❌ System channel restoration failed: {e}")
                            
                            # rules channel
                            if before.rules_channel != after.rules_channel:
                                try:
                                    await after.edit(rules_channel=before.rules_channel, reason=t(after, "owner.355"))
                                    channels_restored.append(t(get_language(after), "owner.315"))
                                    print(f"✅ Rules channel restored")
                                except Exception as e:
                                    print(f"❌ Rules channel restoration failed: {e}")
                            
                            # salon des mises a jour publiques
                            if before.public_updates_channel != after.public_updates_channel:
                                try:
                                    await after.edit(public_updates_channel=before.public_updates_channel, reason="🛡️ Restauration canal updates")
                                    channels_restored.append(t(get_language(after), "owner.316"))
                                    print(f"✅ Public updates channel restored")
                                except Exception as e:
                                    print(f"❌ Updates channel restoration failed: {e}")
                            
                            # salon AFK
                            if before.afk_channel != after.afk_channel:
                                try:
                                    await after.edit(afk_channel=before.afk_channel, reason=t(after, "owner.356"))
                                    channels_restored.append(t(get_language(after), "owner.317"))
                                    print(f"✅ AFK channel restored")
                                except Exception as e:
                                    print(f"❌ AFK channel restoration failed: {e}")
                            
                            # timeout AFK
                            if before.afk_timeout != after.afk_timeout:
                                try:
                                    await after.edit(afk_timeout=before.afk_timeout, reason="🛡️ Restore AFK timeout")
                                    channels_restored.append(t(get_language(after), "owner.318", v0=after.afk_timeout, v1=before.afk_timeout))
                                    print(f"✅ AFK timeout restored: {before.afk_timeout}s")
                                except Exception as e:
                                    print(f"❌ AFK timeout restoration failed: {e}")
                            
                            if channels_restored:
                                restoration_details.append(t(get_language(after), "owner.261", v0=', '.join(channels_restored)))
                            
                            # 4. restore the vanity url
                            if before.vanity_url_code != after.vanity_url_code:
                                try:
                                    # note : l'URL perso ne peut pas etre restauree via l'API discord
                                    restoration_details.append(t(get_language(after), "owner.271", v0=before.vanity_url_code))
                                    print(f"⚠️ Vanity URL modified - manual restoration required")
                                except Exception as e:
                                    print(f"❌ Vanity URL: {e}")
                            
                            # restoration summary
                            if restoration_details:
                                restoration_info = t(get_language(after), "owner.262") + "\n".join([f"• {detail}" for detail in restoration_details])
                                print(f"🎉 COMPLETE RESTORATION FINISHED - {len(restoration_details)} elements restored")
                            else:
                                restoration_info = t(get_language(after), "owner.236")
                                print(f"ℹ️ No restoration needed")
                                
                        except discord.Forbidden:
                            restoration_info = t(get_language(after), "owner.237")
                            print(f"❌ Unable to restore the server - Insufficient permissions")
                        except Exception as restore_error:
                            restoration_info = t(get_language(after), "owner.238", v0=str(restore_error)[:200])
                            print(f"❌ Error during full restoration: {restore_error}")
                            import traceback
                            traceback.print_exc()
                        
                        # envoie la notif d'alerte
                        details = (f"**🚨 UNAUTHORIZED SERVER MODIFICATION DETECTED**\n\n"
                                 f"**Detected changes:**\n{chr(10).join([f'• {change}' for change in changes])}\n"
                                 f"**Offending user:** {user.mention} ({user.id})\n"
                                 f"**Actions prises:**\n"
                                 f"• Administrative roles removed\n"
                                 f"{restoration_info}")
                        
                        await self.send_admin_notification(
                            after,
                            user,
                            t(get_language(after), "owner.239"),
                            details
                        )
                    else:
                        print(f"✅ Server modification authorized by owner {user.display_name}")
                    break
            
            # update the image cache if changes were detected or restored
            if changes:
                asyncio.create_task(self.cache_server_images(after))
                    
        except Exception as e:
            print(f"❌ Error while monitoring server modifications: {e}")

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        """Monitor channel deletions and attempt to recreate them with their permissions"""
        if not self.protection_enabled:
            return
            
        try:
            # sauvegarde les infos du salon avant qu'il soit supprime
            channel_backup = {
                "name": channel.name,
                "type": str(channel.type),
                "category_id": channel.category_id,
                "position": channel.position,
                "overwrites": {}
            }
            
            # save the permissions
            for target, overwrite in channel.overwrites.items():
                target_type = "role" if isinstance(target, discord.Role) else "member"
                channel_backup["overwrites"][str(target.id)] = {
                    "type": target_type,
                    "allow": overwrite.pair()[0].value,
                    "deny": overwrite.pair()[1].value
                }
            
            # proprietes specifiques selon le type de salon
            if isinstance(channel, discord.TextChannel):
                channel_backup.update({
                    "topic": channel.topic,
                    "nsfw": channel.nsfw,
                    "slowmode_delay": channel.slowmode_delay
                })
            elif isinstance(channel, discord.VoiceChannel):
                channel_backup.update({
                    "bitrate": channel.bitrate,
                    "user_limit": channel.user_limit
                })
            
            # get who deleted the channel
            async for entry in channel.guild.audit_logs(action=discord.AuditLogAction.channel_delete, limit=1):
                if entry.target.id == channel.id:
                    user = entry.user
                    
                    # si pas owner du bot
                    if not self.is_bot_owner(user.id):
                        print(f"🚨 CHANNEL DELETED: #{channel.name} by {user.display_name}")
                        
                        # enleve les roles administratifs
                        member = channel.guild.get_member(user.id)
                        if member:
                            await self.remove_admin_roles_from_user(member)
                        
                        # RECREATION COMPLETE ET AGRESSIVE DU SALON
                        recreation_info = ""
                        try:
                            print(f"🔄 STARTING COMPLETE CHANNEL RECREATION: #{channel.name}")
                            
                            # save ALL channel information
                            channel_backup = {
                                "name": channel.name,
                                "type": str(channel.type),
                                "category": channel.category,
                                "category_id": channel.category_id,
                                "position": channel.position,
                                "overwrites": {},
                                "sync_permissions": channel.permissions_synced if hasattr(channel, 'permissions_synced') else False
                            }
                            
                            # sauvegarde TOUTES les perms (overwrites)
                            for target, overwrite in channel.overwrites.items():
                                target_type = "role" if isinstance(target, discord.Role) else "member"
                                channel_backup["overwrites"][str(target.id)] = {
                                    "type": target_type,
                                    "name": target.name if hasattr(target, 'name') else str(target),
                                    "allow": overwrite.pair()[0].value,
                                    "deny": overwrite.pair()[1].value
                                }
                            
                            # specific properties depending on the channel type
                            if isinstance(channel, discord.TextChannel):
                                channel_backup.update({
                                    "topic": channel.topic,
                                    "nsfw": channel.nsfw,
                                    "slowmode_delay": channel.slowmode_delay,
                                    "default_auto_archive_duration": getattr(channel, 'default_auto_archive_duration', 1440),
                                    "default_thread_slowmode_delay": getattr(channel, 'default_thread_slowmode_delay', 0)
                                })
                            elif isinstance(channel, discord.VoiceChannel):
                                channel_backup.update({
                                    "bitrate": channel.bitrate,
                                    "user_limit": channel.user_limit,
                                    "rtc_region": channel.rtc_region,
                                    "video_quality_mode": getattr(channel, 'video_quality_mode', discord.VideoQualityMode.auto)
                                })
                            elif isinstance(channel, discord.StageChannel):
                                channel_backup.update({
                                    "bitrate": channel.bitrate,
                                    "user_limit": channel.user_limit,
                                    "rtc_region": channel.rtc_region,
                                    "topic": getattr(channel, 'topic', None)
                                })
                            elif isinstance(channel, discord.CategoryChannel):
                                channel_backup.update({
                                    "nsfw": channel.nsfw
                                })
                            elif isinstance(channel, discord.ForumChannel):
                                channel_backup.update({
                                    "topic": channel.topic,
                                    "nsfw": channel.nsfw,
                                    "slowmode_delay": channel.slowmode_delay,
                                    "default_auto_archive_duration": getattr(channel, 'default_auto_archive_duration', 1440),
                                    "default_thread_slowmode_delay": getattr(channel, 'default_thread_slowmode_delay', 0),
                                    "default_sort_order": getattr(channel, 'default_sort_order', None),
                                    "default_layout": getattr(channel, 'default_layout', discord.ForumLayoutType.not_set)
                                })
                            
                            new_channel = None
                            
                            # recree le salon selon son type EXACT avec TOUTES ses proprietes
                            if isinstance(channel, discord.TextChannel):
                                new_channel = await channel.guild.create_text_channel(
                                    name=channel_backup["name"],
                                    topic=channel_backup.get("topic"),
                                    nsfw=channel_backup.get("nsfw", False),
                                    slowmode_delay=channel_backup.get("slowmode_delay", 0),
                                    category=channel_backup["category"],
                                    position=channel_backup["position"],
                                    sync_permissions=channel_backup.get("sync_permissions", False),
                                    reason=t(channel.guild, "owner.357")
                                )
                                print(f"✅ Text channel recreated: #{new_channel.name}")
                                
                            elif isinstance(channel, discord.VoiceChannel):
                                new_channel = await channel.guild.create_voice_channel(
                                    name=channel_backup["name"],
                                    bitrate=min(channel_backup.get("bitrate", 64000), channel.guild.bitrate_limit),
                                    user_limit=channel_backup.get("user_limit", 0),
                                    category=channel_backup["category"],
                                    position=channel_backup["position"],
                                    sync_permissions=channel_backup.get("sync_permissions", False),
                                    rtc_region=channel_backup.get("rtc_region"),
                                    video_quality_mode=channel_backup.get("video_quality_mode", discord.VideoQualityMode.auto),
                                    reason=t(channel.guild, "owner.358")
                                )
                                print(f"✅ Voice channel recreated: {new_channel.name}")
                                
                            elif isinstance(channel, discord.StageChannel):
                                new_channel = await channel.guild.create_stage_channel(
                                    name=channel_backup["name"],
                                    topic=channel_backup.get("topic"),
                                    bitrate=min(channel_backup.get("bitrate", 64000), channel.guild.bitrate_limit),
                                    user_limit=channel_backup.get("user_limit", 0),
                                    category=channel_backup["category"],
                                    position=channel_backup["position"],
                                    sync_permissions=channel_backup.get("sync_permissions", False),
                                    rtc_region=channel_backup.get("rtc_region"),
                                    reason=t(channel.guild, "owner.359")
                                )
                                print(f"✅ Stage channel recreated: {new_channel.name}")
                                
                            elif isinstance(channel, discord.CategoryChannel):
                                new_channel = await channel.guild.create_category(
                                    name=channel_backup["name"],
                                    position=channel_backup["position"],
                                    nsfw=channel_backup.get("nsfw", False),
                                    reason="🛡️ COMPLETE AUTOMATIC RECREATION - Category deleted without authorization"
                                )
                                print(f"✅ Category recreated: {new_channel.name}")
                                
                            elif isinstance(channel, discord.ForumChannel):
                                new_channel = await channel.guild.create_forum(
                                    name=channel_backup["name"],
                                    topic=channel_backup.get("topic"),
                                    nsfw=channel_backup.get("nsfw", False),
                                    slowmode_delay=channel_backup.get("slowmode_delay", 0),
                                    category=channel_backup["category"],
                                    position=channel_backup["position"],
                                    sync_permissions=channel_backup.get("sync_permissions", False),
                                    reason=t(channel.guild, "owner.360")
                                )
                                print(f"✅ Forum channel recreated: {new_channel.name}")
                            
                            if new_channel:
                                restoration_details = [
                                    f"📝 **Nouveau channel:** {new_channel.mention}",
                                    f"🏷️ **Type:** {channel_backup['type'].replace('Channel', '').title()}",
                                    f"📁 **Category:** {channel_backup['category'].name if channel_backup['category'] else 'None'}",
                                    f"📍 **Position:** {channel_backup['position']}"
                                ]
                                
                                # restaure toutes les perms exactement
                                permissions_restored = 0
                                permissions_failed = 0
                                
                                for target_id, perm_data in channel_backup["overwrites"].items():
                                    try:
                                        # trouve la cible (role ou membre)
                                        if perm_data["type"] == "role":
                                            target = channel.guild.get_role(int(target_id))
                                        else:
                                            target = channel.guild.get_member(int(target_id))
                                        
                                        if target:
                                            # rebuild the exact permissions
                                            allow = discord.Permissions(perm_data["allow"])
                                            deny = discord.Permissions(perm_data["deny"])
                                            overwrite = discord.PermissionOverwrite.from_pair(allow, deny)
                                            
                                            # applique les perms
                                            await new_channel.set_permissions(
                                                target, 
                                                overwrite=overwrite,
                                                reason="🛡️ Automatic permission restoration"
                                            )
                                            
                                            permissions_restored += 1
                                            print(f"✅ Permissions restored for {perm_data['name']}")
                                        else:
                                            permissions_failed += 1
                                            print(f"⚠️ Target not found to restore permissions: {perm_data['name']}")
                                    
                                    except Exception as perm_error:
                                        permissions_failed += 1
                                        print(f"❌ Permission restoration error for {target_id}: {perm_error}")
                                
                                restoration_details.append(f"🔐 **Permissions restored:** {permissions_restored}/{len(channel_backup['overwrites'])}")
                                
                                if permissions_failed > 0:
                                    restoration_details.append(f"⚠️ **Permission failures:** {permissions_failed}")
                                
                                # add type-specific details
                                if isinstance(channel, discord.TextChannel):
                                    if channel_backup.get("topic"):
                                        restoration_details.append(f"📄 **Topic:** {channel_backup['topic'][:50]}{'...' if len(channel_backup['topic']) > 50 else ''}")
                                    if channel_backup.get("slowmode_delay", 0) > 0:
                                        restoration_details.append(f"⏰ **Slow mode:** {channel_backup['slowmode_delay']}s")
                                    if channel_backup.get("nsfw", False):
                                        restoration_details.append(f"🔞 **NSFW:** Yes")
                                        
                                elif isinstance(channel, discord.VoiceChannel):
                                    restoration_details.append(f"🎵 **Bitrate:** {channel_backup.get('bitrate', 64000)} bps")
                                    if channel_backup.get("user_limit", 0) > 0:
                                        restoration_details.append(f"👥 **User limit:** {channel_backup['user_limit']}")
                                
                                recreation_info = t(get_language(channel.guild), "owner.263") + "\n".join([f"• {detail}" for detail in restoration_details])
                                
                                print(f"🎉 COMPLETE RECREATION FINISHED for #{channel.name}")
                            else:
                                recreation_info = t(get_language(channel.guild), "owner.240", v0=channel_backup['type'])
                                print(f"⚠️ Unsupported channel type: {channel_backup['type']}")
                                
                        except discord.Forbidden:
                            recreation_info = t(get_language(channel.guild), "owner.241")
                            print(f"❌ Unable to recreate the channel - Insufficient permissions")
                        except Exception as recreate_error:
                            recreation_info = t(get_language(channel.guild), "owner.242", v0=str(recreate_error)[:200])
                            print(f"❌ Error during full recreation: {recreate_error}")
                            import traceback
                            traceback.print_exc()
                        
                        # envoie l'alerte
                        _L = get_language(channel.guild)
                        details = t(_L, "owner.190", v0=channel.name, v1=channel.type, v2=user.mention, v3=user.id, v4=recreation_info)
                        
                        await self.send_admin_notification(
                            channel.guild,
                            user,
                            t(_L, "owner.243"),
                            details
                        )
                    break
                    
        except Exception as e:
            print(f"❌ Error while monitoring channel deletion: {e}")

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before, after):
        """Monitor channel modifications"""
        if not self.protection_enabled:
            return
            
        try:
            # create a unique identifier to avoid duplicates
            event_key = f"channel_update_{after.id}_{before.position}_{after.position}"
            
            if event_key in self.processed_events:
                return
            
            # attend un court delai pour eviter les conflits
            await asyncio.sleep(0.1)
            
            if event_key in self.processed_events:
                return
            
            # check whether there were significant changes
            significant_changes = []
            
            if before.name != after.name:
                significant_changes.append(f"Nom: {before.name} → {after.name}")
            
            if hasattr(before, 'topic') and hasattr(after, 'topic') and before.topic != after.topic:
                significant_changes.append(f"Topic modified")
            
            if hasattr(before, 'nsfw') and hasattr(after, 'nsfw') and before.nsfw != after.nsfw:
                significant_changes.append(f"NSFW: {before.nsfw} → {after.nsfw}")
            
            if before.position != after.position:
                significant_changes.append(f"Position: {before.position} → {after.position}")
            
            if before.category != after.category:
                before_cat = before.category.name if before.category else "None"
                after_cat = after.category.name if after.category else "None"
                significant_changes.append(f"Category: {before_cat} → {after_cat}")
            
            if before.overwrites != after.overwrites:
                significant_changes.append("Permissions modified")
            
            if significant_changes:
                # cree un identifiant unique pour cet event
                event_id = f"channel_update_{after.id}_{hash(str(significant_changes))}"
                
                if event_id in self.processed_events:
                    return
                
                # add to the list of processed events
                self.processed_events.add(event_id)
                asyncio.create_task(self._remove_processed_event(event_id, 10))
                
                print(f"🚨 CHANGES DETECTED on {after.name}: {significant_changes}")
                
                # recup les audit logs pour savoir qui a modifie le salon
                user_found = False
                
                for attempt in range(3):
                    try:
                        async for entry in after.guild.audit_logs(action=discord.AuditLogAction.channel_update, limit=5):
                            if entry.target and entry.target.id == after.id:
                                time_diff = (discord.utils.utcnow() - entry.created_at).total_seconds()
                                if time_diff <= 10:
                                    user = entry.user
                                    user_found = True
                                    print(f"👤 User who modified {after.name}: {user.name} (ID: {user.id})")
                                    
                                    # check if the user is a bot owner
                                    if not self.is_bot_owner(user.id):
                                        print(f"⚠️ User {user.name} IS NOT an owner - Security actions engaged")
                                        
                                        # enleve les roles admin du user
                                        member = after.guild.get_member(user.id)
                                        if member:
                                            await self.remove_admin_roles_from_user(member)
                                            print(f"🚫 Administrative roles removed from {user.name}")
                                        
                                        # attempt to restore the channel to its previous state
                                        restoration_info = ""
                                        try:
                                            if before.category != after.category:
                                                await after.edit(category=before.category, reason="🛡️ Automatic restoration - Unauthorized modification")
                                                restoration_info += "\n• Category restored"
                                                
                                            if before.name != after.name:
                                                await after.edit(name=before.name, reason="🛡️ Automatic restoration - Unauthorized modification")
                                                restoration_info += "\n• Name restored"
                                                
                                            if hasattr(before, 'topic') and before.topic != after.topic:
                                                await after.edit(topic=before.topic, reason="🛡️ Automatic restoration - Unauthorized modification")
                                                restoration_info += "\n• Topic restored"
                                                
                                        except Exception as restore_error:
                                            restoration_info = f"\n❌ Error during restoration: {restore_error}"
                                        
                                        # applique un timeout au user fautif
                                        try:
                                            if member:
                                                timeout_until = discord.utils.utcnow() + datetime.timedelta(minutes=10)
                                                await member.edit(timed_out_until=timeout_until, reason=t(member.guild, "owner.361"))
                                                print(f"⏰ 10-minute timeout applied to {user.name}")
                                        except Exception as timeout_error:
                                            print(f"❌ Error during timeout: {timeout_error}")
                                        
                                        # prepare the details for the notification
                                        _L = get_language(after.guild)
                                        details = t(_L, "owner.272", v0=after.mention, v1=', '.join(significant_changes), v2=restoration_info)
                                        
                                        # envoie une notif dans le salon admin
                                        await self.send_admin_notification(
                                            after.guild, 
                                            user, 
                                            t(_L, "owner.278"), 
                                            details
                                        )
                                    else:
                                        print(f"✅ User {user.name} IS an owner - Modification authorized")
                                    break
                        
                        if user_found:
                            break
                        else:
                            await asyncio.sleep(2)
                            
                    except Exception as audit_error:
                        print(f"❌ Error while retrieving audit logs: {audit_error}")
                        await asyncio.sleep(1)
                        
        except Exception as e:
            print(f"❌ Error while monitoring channel modification: {e}")
            import traceback
            traceback.print_exc()

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        """Monitor and restore unauthorized deleted roles"""
        if not self.protection_enabled:
            return
            
        try:
            # get who deleted the role
            async for entry in role.guild.audit_logs(action=discord.AuditLogAction.role_delete, limit=1):
                if entry.target.id == role.id:
                    user = entry.user
                    
                    # si pas owner du bot
                    if not self.is_bot_owner(user.id):
                        print(f"🚨 ROLE DELETED: {role.name} by {user.display_name}")
                        
                        # remove administrative roles
                        member = role.guild.get_member(user.id)
                        if member:
                            await self.remove_admin_roles_from_user(member)
                        
                        # RECREATION COMPLETE ET AGRESSIVE DU ROLE
                        recreation_info = ""
                        try:
                            print(f"🔄 STARTING COMPLETE ROLE RECREATION: {role.name}")
                            
                            # save all role information before recreation
                            role_data = {
                                "name": role.name,
                                "permissions": role.permissions,
                                "color": role.color,
                                "hoist": role.hoist,
                                "mentionable": role.mentionable,
                                "position": role.position,
                                "members": [member.id for member in role.members]  # sauvegarde qui avait ce role
                            }
                            
                            # recreate the role with ALL its properties
                            new_role = await role.guild.create_role(
                                name=role_data["name"],
                                permissions=role_data["permissions"],
                                color=role_data["color"],
                                hoist=role_data["hoist"],
                                mentionable=role_data["mentionable"],
                                reason=t(role.guild, "owner.362")
                            )
                            
                            print(f"✅ Role {role.name} recreated with ID: {new_role.id}")
                            
                            # REPOSITIONNE LE ROLE A SA POSITION D'ORIGINE
                            try:
                                # get all roles sorted by position
                                sorted_roles = sorted(role.guild.roles, key=lambda r: r.position, reverse=True)
                                
                                # trouve la position cible (pour garder la hierarchie)
                                target_position = min(role_data["position"], len(sorted_roles) - 1)
                                
                                if target_position > 0:
                                    await new_role.edit(position=target_position, reason="🛡️ Automatic repositioning")
                                    print(f"✅ Role repositioned to position {target_position}")
                                    recreation_info += f"\n• Position restored: {target_position}"
                                
                            except Exception as pos_error:
                                print(f"⚠️ Unable to reposition the role: {pos_error}")
                                recreation_info += f"\n• ⚠️ Position not restored"
                            
                            # rend le role a tous ses anciens membres
                            members_restored = 0
                            for member_id in role_data["members"]:
                                try:
                                    member = role.guild.get_member(member_id)
                                    if member:
                                        await member.add_roles(new_role, reason=t(member.guild, "owner.363"))
                                        members_restored += 1
                                        print(f"✅ Role restored to {member.display_name}")
                                except Exception as member_error:
                                    print(f"⚠️ Unable to restore the role to {member_id}: {member_error}")
                            
                            # CONSTRUIT LE RAPPORT DE RESTAURATION
                            recreation_details = [
                                t(get_language(role.guild), "owner.244", v0=new_role.mention),
                                t(get_language(role.guild), "owner.245", v0=role_data['name']),
                                t(get_language(role.guild), "owner.246", v0=role_data['color']),
                                t(get_language(role.guild), "owner.247", v0=members_restored, v1=len(role_data['members']))
                            ]
                            
                            # permission details
                            dangerous_perms = []
                            important_perms = []
                            
                            perm_names = {
                                'administrator': 'Administrator',
                                'manage_guild': 'Manage Server',
                                'manage_roles': 'Manage Roles',
                                'manage_channels': 'Manage Channels',
                                'ban_members': 'Ban Members',
                                'kick_members': 'Kick Members',
                                'manage_messages': 'Manage Messages',
                                'manage_webhooks': 'Manage Webhooks',
                                'manage_nicknames': 'Manage Nicknames',
                                'manage_emojis': 'Manage Emojis'
                            }
                            
                            for perm, english_name in perm_names.items():
                                if getattr(role_data["permissions"], perm, False):
                                    if perm in ['administrator', 'manage_guild', 'manage_roles', 'ban_members']:
                                        dangerous_perms.append(english_name)
                                    else:
                                        important_perms.append(english_name)
                            
                            if dangerous_perms:
                                recreation_details.append(t(get_language(role.guild), "owner.264", v0=', '.join(dangerous_perms)))
                            
                            if important_perms:
                                recreation_details.append(t(get_language(role.guild), "owner.265", v0=', '.join(important_perms)))
                            
                            recreation_details.append(t(get_language(role.guild), "owner.248", v0=role_data['position']))
                            recreation_details.append(t(get_language(role.guild), "owner.249", v0='Yes' if role_data['hoist'] else 'No', v1='oui' if role_data['hoist'] else 'non'))
                            recreation_details.append(t(get_language(role.guild), "owner.250", v0='Yes' if role_data['mentionable'] else 'No', v1='oui' if role_data['mentionable'] else 'non'))
                            
                            recreation_info = t(get_language(role.guild), "owner.251") + "\n".join([f"• {detail}" for detail in recreation_details])
                            
                            print(f"🎉 COMPLETE RECREATION FINISHED for {role.name}")
                            
                        except discord.Forbidden:
                            recreation_info = t(get_language(role.guild), "owner.252")
                            print(f"❌ Unable to recreate the role - Insufficient permissions")
                        except Exception as recreate_error:
                            recreation_info = t(get_language(role.guild), "owner.242", v0=str(recreate_error)[:200])
                            print(f"❌ Error during full recreation: {recreate_error}")
                            import traceback
                            traceback.print_exc()
                        
                        # envoie l'alerte
                        _L = get_language(role.guild)
                        details = t(_L, "owner.191", v0=role.name, v1=', '.join([perm[0].replace('_', ' ').title() for perm in role.permissions if perm[1]]), v2=role.color, v3=user.mention, v4=user.id, v5=recreation_info)
                        
                        await self.send_admin_notification(
                            role.guild,
                            user,
                            t(_L, "owner.253"),
                            details
                        )
                    break
                    
        except Exception as e:
            print(f"❌ Error while monitoring role deletion: {e}")

    @commands.Cog.listener()
    async def on_guild_role_update(self, before, after):
        """Monitor dangerous role modifications"""
        if not self.protection_enabled:
            return
            
        try:
            # check for dangerous changes
            dangerous_changes = []
            
            # perms dangereuses ajoutees
            dangerous_perms = ['administrator', 'manage_guild', 'manage_roles', 'manage_channels', 'ban_members', 'kick_members']
            
            for perm in dangerous_perms:
                if not getattr(before.permissions, perm, False) and getattr(after.permissions, perm, False):
                    dangerous_changes.append(f"Permission {perm.replace('_', ' ').title()} added")
            
            # other critical changes
            if before.name != after.name:
                dangerous_changes.append(f"Nom: {before.name} → {after.name}")
            
            if before.color != after.color:
                dangerous_changes.append(f"Color modified")
            
            if before.hoist != after.hoist:
                dangerous_changes.append(f"Displayed separately: {before.hoist} → {after.hoist}")
            
            if before.mentionable != after.mentionable:
                dangerous_changes.append(f"Mentionable: {before.mentionable} → {after.mentionable}")
            
            if dangerous_changes:
                # recup qui a modifie le role
                async for entry in after.guild.audit_logs(action=discord.AuditLogAction.role_update, limit=1):
                    if entry.target.id == after.id:
                        user = entry.user
                        
                        # if not a bot owner
                        if not self.is_bot_owner(user.id):
                            print(f"🚨 ROLE MODIFIED: {after.name} by {user.display_name}")
                            
                            # enleve les roles admin si des perms dangereuses ont ete ajoutees
                            member = after.guild.get_member(user.id)
                            if member and any("Permission" in change for change in dangerous_changes):
                                await self.remove_admin_roles_from_user(member)
                            
                            # send the alert
                            severity = "🚨 CRITICAL" if any("Permission" in change for change in dangerous_changes) else "⚠️ MODIFICATION"
                            _L = get_language(after.guild)
                            details = t(_L, "owner.220", v0=severity, v1=after.mention, v2=after.name, v3=chr(10).join([f'• {change}' for change in dangerous_changes]), v4=user.mention, v5=user.id, v6='Administrative roles removed' if any(('Permission' in change for change in dangerous_changes)) else 'Enhanced monitoring', v7='rôles administratifs retirés' if any(('Permission' in change for change in dangerous_changes)) else 'surveillance renforcée')
                            
                            await self.send_admin_notification(
                                after.guild,
                                user,
                                t(_L, "owner.266", v0=severity),
                                details
                            )
                        break
                        
        except Exception as e:
            print(f"❌ Error while monitoring role modification: {e}")

    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        """Monitor role changes on members"""
        if not self.protection_enabled:
            return
            
        try:
            # nettoie les autorisations expirees
            self.cleanup_expired_authorizations()
            
            # check role changes
            if before.roles != after.roles:
                added_roles = [role for role in after.roles if role not in before.roles]
                removed_roles = [role for role in before.roles if role not in after.roles]
                
                # surveille l'ajout de roles dangereux
                for role in added_roles:
                    # check if this change is authorized (temporary whitelist)
                    if self.is_role_change_authorized(after.guild.id, after.id, role.id):
                        print(f"✅ Role change authorized (whitelist): {role.name} for {after.display_name}")
                        continue  # ignore ce changement, il est legitime
                    
                    dangerous_perms = ['administrator', 'manage_guild', 'manage_roles', 'ban_members', 'kick_members']
                    if any(getattr(role.permissions, perm, False) for perm in dangerous_perms):
                        
                        # get who added the role
                        async for entry in after.guild.audit_logs(action=discord.AuditLogAction.member_role_update, limit=5):
                            if entry.target.id == after.id:
                                time_diff = (discord.utils.utcnow() - entry.created_at).total_seconds()
                                if time_diff <= 30:  # dans les 30 dernieres secondes
                                    user = entry.user
                                    
                                    # if not a bot owner
                                    if not self.is_bot_owner(user.id):
                                        print(f"🚨 DANGEROUS ROLE ADDED: {role.name} to {after.display_name} by {user.display_name}")
                                        
                                        # enleve automatiquement le role dangereux
                                        try:
                                            await after.remove_roles(role, reason=t(after.guild, "owner.364"))
                                            removal_status = t(get_language(after.guild), "owner.277")
                                        except:
                                            removal_status = t(get_language(after.guild), "owner.279")
                                        
                                        # remove administrative roles from the one who added it
                                        member = after.guild.get_member(user.id)
                                        if member:
                                            await self.remove_admin_roles_from_user(member)
                                        
                                        # envoie l'alerte
                                        perms_list = [perm.replace('_', ' ').title() for perm in dangerous_perms if getattr(role.permissions, perm, False)]
                                        _L = get_language(after.guild)
                                        details = t(_L, "owner.273", v0=role.mention, v1=role.name, v2=', '.join(perms_list), v3=after.mention, v4=after.id, v5=user.mention, v6=user.id, v7=removal_status)
                                        
                                        await self.send_admin_notification(
                                            after.guild,
                                            user,
                                            t(_L, "owner.280"),
                                            details
                                        )
                                    break
                                    
        except Exception as e:
            print(f"❌ Error while monitoring member changes: {e}")

    @commands.Cog.listener()
    async def on_guild_role_create(self, role):
        """Monitor the creation of new roles and remove unauthorized ones"""
        if not self.protection_enabled:
            return
            
        try:
            # wait a short delay for the audit logs to become available
            await asyncio.sleep(1)
            
            # recup qui a cree le role
            async for entry in role.guild.audit_logs(action=discord.AuditLogAction.role_create, limit=1):
                if entry.target.id == role.id:
                    user = entry.user
                    
                    # if not a bot owner
                    if not self.is_bot_owner(user.id):
                        print(f"🚨 UNAUTHORIZED ROLE CREATED: {role.name} by {user.display_name}")
                        
                        # sauvegarde les infos du role avant suppression
                        role_info = {
                            "name": role.name,
                            "permissions": [perm[0] for perm in role.permissions if perm[1]],
                            "color": role.color,
                            "members_count": len(role.members)
                        }
                        
                        # delete the role immediately
                        deletion_status = ""
                        try:
                            await role.delete(reason=t(role.guild, "owner.365"))
                            deletion_status = t(get_language(role.guild), "owner.221")
                            print(f"✅ Role {role.name} deleted automatically")
                        except discord.Forbidden:
                            deletion_status = t(get_language(role.guild), "owner.289")
                            print(f"❌ Unable to delete the role - Insufficient permissions")
                        except Exception as delete_error:
                            deletion_status = t(get_language(role.guild), "owner.290", v0=str(delete_error)[:100])
                            print(f"❌ Error during deletion: {delete_error}")
                        
                        # enleve les roles admin de celui qui l'a cree
                        member = role.guild.get_member(user.id)
                        if member:
                            await self.remove_admin_roles_from_user(member)
                        
                        # apply a kick if the role had dangerous permissions
                        kick_status = ""
                        dangerous_perms = ['administrator', 'manage_guild', 'manage_roles', 'ban_members', 'kick_members']
                        if any(perm in role_info["permissions"] for perm in dangerous_perms):
                            try:
                                if member:
                                    await member.kick(reason=t(member.guild, "owner.366"))
                                    kick_status = t(get_language(role.guild), "owner.267")
                                    print(f"👢 {user.display_name} kicked for creating a dangerous role")
                            except Exception as kick_error:
                                kick_status = t(get_language(role.guild), "owner.268", v0=str(kick_error)[:50])
                                print(f"❌ Error during kick: {kick_error}")
                        
                        # envoie une alerte detaillee
                        perms_list = ', '.join([perm.replace('_', ' ').title() for perm in role_info["permissions"]])
                        _L = get_language(role.guild)
                        details = t(_L, "owner.192", v0=role_info['name'], v1=perms_list if perms_list else 'None', v2=role_info['color'], v3=role_info['members_count'], v4=user.mention, v5=user.id, v6=deletion_status, v7=kick_status, v8=perms_list if perms_list else 'Aucune')
                        
                        await self.send_admin_notification(
                            role.guild,
                            user,
                            t(_L, "owner.254"),
                            details
                        )
                    else:
                        print(f"✅ Role creation authorized by owner {user.display_name}: {role.name}")
                    break
                    
        except Exception as e:
            print(f"❌ Error while monitoring role creation: {e}")

    @commands.Cog.listener()
    async def on_member_join(self, member):
        """Monitor the arrival of unauthorized bots and kick them"""
        if not self.protection_enabled:
            return
            
        try:
            # if it is a bot
            if member.bot:
                # attend un peu les audit logs
                await asyncio.sleep(2)
                
                # check who added the bot
                async for entry in member.guild.audit_logs(action=discord.AuditLogAction.bot_add, limit=5):
                    if entry.target.id == member.id:
                        time_diff = (discord.utils.utcnow() - entry.created_at).total_seconds()
                        if time_diff <= 30:  # dans les 30 dernieres secondes
                            user = entry.user
                            
                            # if not a bot owner
                            if not self.is_bot_owner(user.id):
                                print(f"🚨 UNAUTHORIZED BOT ADDED: {member.display_name} by {user.display_name}")
                                
                                # kick le bot tout de suite
                                kick_status = ""
                                try:
                                    await member.kick(reason=t(member.guild, "owner.367"))
                                    kick_status = t(get_language(member.guild), "owner.269")
                                    print(f"✅ Bot {member.display_name} kicked automatically")
                                except discord.Forbidden:
                                    kick_status = t(get_language(member.guild), "owner.274")
                                    print(f"❌ Unable to kick the bot - Insufficient permissions")
                                except Exception as kick_error:
                                    kick_status = t(get_language(member.guild), "owner.275", v0=str(kick_error)[:100])
                                    print(f"❌ Error during kick: {kick_error}")
                                
                                # remove administrative roles from the one who added the bot
                                member_who_added = member.guild.get_member(user.id)
                                if member_who_added:
                                    await self.remove_admin_roles_from_user(member_who_added)
                                
                                # envoie l'alerte
                                _L = get_language(member.guild)
                                details = t(_L, "owner.255", v0=member.mention, v1=member.display_name, v2=member.id, v3=int(member.created_at.timestamp()), v4=user.mention, v5=user.id, v6=kick_status)
                                
                                await self.send_admin_notification(
                                    member.guild,
                                    user,
                                    t(_L, "owner.276"),
                                    details
                                )
                            else:
                                print(f"✅ Bot addition authorized by owner {user.display_name}: {member.display_name}")
                            break
            else:
                # monitor suspicious arrivals of normal members (potential raid)
                recent_joins = 0
                cutoff_time = discord.utils.utcnow() - datetime.timedelta(seconds=60)
                
                for guild_member in member.guild.members:
                    if guild_member.joined_at and guild_member.joined_at > cutoff_time:
                        recent_joins += 1
                
                # alerte si plus de 5 membres rejoignent en 1 minute
                if recent_joins >= 5:
                    _L = get_language(member.guild)
                    details = t(_L, "owner.143", v0=recent_joins, v1=member.mention, v2=member.display_name, v3=int(member.created_at.timestamp()), v4=int(member.joined_at.timestamp()))
                    
                    await self.send_admin_notification(
                        member.guild,
                        None,
                        t(_L, "owner.222"),
                        details
                    )
                    
        except Exception as e:
            print(f"❌ Error while monitoring member arrival: {e}")

    @commands.Cog.listener()
    async def on_webhooks_update(self, channel):
        """Monitor the creation of unauthorized webhooks and delete them"""
        if not self.protection_enabled:
            return
            
        try:
            # wait a bit for the audit logs
            await asyncio.sleep(1)
            
            # recup les webhooks actuels du salon
            current_webhooks = await channel.webhooks()
            
            # check the audit logs for recent creations
            async for entry in channel.guild.audit_logs(action=discord.AuditLogAction.webhook_create, limit=5):
                time_diff = (discord.utils.utcnow() - entry.created_at).total_seconds()
                if time_diff <= 30:  # dans les 30 dernieres secondes
                    creator = entry.user
                    webhook = entry.target
                    
                    # if not a bot owner
                    if not self.is_bot_owner(creator.id):
                        print(f"🚨 UNAUTHORIZED WEBHOOK CREATED: {webhook.name} by {creator.display_name}")
                        
                        # trouve et supprime le webhook
                        deletion_status = ""
                        webhook_found = False
                        
                        for current_webhook in current_webhooks:
                            if current_webhook.id == webhook.id:
                                webhook_found = True
                                try:
                                    await current_webhook.delete(reason="🛡️ Automatic protection - Webhook created without authorization")
                                    deletion_status = t(get_language(channel.guild), "owner.270")
                                    print(f"✅ Webhook {webhook.name} deleted automatically")
                                except discord.Forbidden:
                                    deletion_status = t(get_language(channel.guild), "owner.289")
                                    print(f"❌ Unable to delete the webhook - Insufficient permissions")
                                except Exception as delete_error:
                                    deletion_status = t(get_language(channel.guild), "owner.290", v0=str(delete_error)[:100])
                                    print(f"❌ Error during deletion: {delete_error}")
                                break
                        
                        if not webhook_found:
                            deletion_status = t(get_language(channel.guild), "owner.223")
                        
                        # remove administrative roles from the one who created the webhook
                        member = channel.guild.get_member(creator.id)
                        if member:
                            await self.remove_admin_roles_from_user(member)
                        
                        # envoie l'alerte
                        _L = get_language(channel.guild)
                        details = t(_L, "owner.193", v0=webhook.name, v1=channel.mention, v2=channel.name, v3=creator.mention, v4=creator.id, v5=deletion_status)
                        
                        await self.send_admin_notification(
                            channel.guild,
                            creator,
                            t(_L, "owner.256"),
                            details
                        )
                    else:
                        print(f"✅ Webhook creation authorized by owner {creator.display_name}: {webhook.name}")
                    break
                    
        except Exception as e:
            print(f"❌ Error while monitoring webhooks: {e}")

    # =================================================================
    # COMMANDES DE CONFIGURATION ET DE NOTIFICATION
    # =================================================================
    
    @commands.hybrid_command(name="protection_config", description="Configure the protection system")
    @commands.has_permissions(administrator=True)
    async def protection_config(self, ctx):
        """Configure the server protection system"""
        if not self.is_bot_owner(ctx.author.id):
            await ctx.send(t(get_language(ctx.guild), "owner.144"), ephemeral=True)
            return
        L = get_language(ctx.guild)
        
        embed = discord.Embed(
            title=t(L, "owner.075"),
            description=t(L, "owner.076"),
            color=0x00ff00 if self.protection_enabled else 0xff0000
        )
        
        embed.add_field(
            name=t(L, "owner.077"),
            value=t(L, "owner.078", v0='🟢 Enabled' if self.protection_enabled else '🔴 Disabled', v1=len(self.processed_events), v2=self.last_backup.strftime('%d/%m/%Y %H:%M') if self.last_backup else 'Never', v3='🟢 Activée' if self.protection_enabled else '🔴 Désactivée', v4=self.last_backup.strftime('%d/%m/%Y %H:%M') if self.last_backup else 'Jamais'),
            inline=False
        )
        
        # backup information
        backup_files = [
            f"{ctx.guild.id}_server_backup.json",
            f"{ctx.guild.id}_roles_backup.json"
        ]
        
        backup_status = []
        for backup_file in backup_files:
            backup_path = os.path.join("data", backup_file)
            if os.path.exists(backup_path):
                try:
                    mod_time = datetime.fromtimestamp(os.path.getmtime(backup_path))
                    backup_status.append(f"✅ {backup_file}: {mod_time.strftime('%d/%m %H:%M')}")
                except:
                    backup_status.append(t(L, "owner.224", v0=backup_file))
            else:
                backup_status.append(t(L, "owner.145", v0=backup_file))
        
        embed.add_field(
            name=t(L, "owner.079"),
            value="\n".join(backup_status),
            inline=False
        )
        
        # stats des roles dangereux
        guild_id = str(ctx.guild.id)
        dangerous_roles = self.load_dangerous_roles(guild_id)
        
        embed.add_field(
            name=t(L, "owner.080"),
            value=t(L, "owner.081", v0=len(dangerous_roles.get('roles', [])), v1=dangerous_roles.get('last_scan', 'Never'), v2=dangerous_roles.get('last_scan', 'Jamais')),
            inline=True
        )
        
        embed.add_field(
            name=t(L, "owner.082"),
            value=t(L, "owner.083"),
            inline=True
        )
        
        embed.set_footer(text=t(L, "owner.084"))
        
        await ctx.send(embed=embed, ephemeral=True)

    @commands.hybrid_command(name="protection", description="Enable/disable protection")
    @commands.has_permissions(administrator=True)
    async def toggle_protection(self, ctx, action: str = None):
        """Enable or disable the protection system"""
        if not self.is_bot_owner(ctx.author.id):
            await ctx.send(t(get_language(ctx.guild), "owner.146"), ephemeral=True)
            return
        L = get_language(ctx.guild)
        
        if action is None:
            # display the current status
            status = t(L, "owner.085") if self.protection_enabled else t(L, "owner.086")
            embed = discord.Embed(
                title=t(L, "owner.147"),
                description=t(L, "owner.148", v0=status),
                color=0x00ff00 if self.protection_enabled else 0xff0000
            )
            await ctx.send(embed=embed, ephemeral=True)
            return
        
        if action.lower() in ['on', 'enable', 'activer', 'active']:
            if self.protection_enabled:
                await ctx.send(t(L, "owner.194"), ephemeral=True)
            else:
                self.protection_enabled = True
                # fait un backup au demarrage
                await self.backup_complete_server(ctx.guild)
                await self.detect_and_register_dangerous_roles(ctx.guild)
                
                embed = discord.Embed(
                    title=t(L, "owner.195"),
                    description=t(L, "owner.196"),
                    color=0x00ff00
                )
                embed.set_footer(text=t(L, "owner.197"))
                await ctx.send(embed=embed, ephemeral=True)
                print(f"🛡️ Protection ENABLED on {ctx.guild.name} by {ctx.author.name}")
        
        elif action.lower() in ['off', 'disable', 'désactiver', 'désactive']:
            if not self.protection_enabled:
                await ctx.send(t(L, "owner.225"), ephemeral=True)
            else:
                self.protection_enabled = False
                embed = discord.Embed(
                    title=t(L, "owner.226"),
                    description=t(L, "owner.227"),
                    color=0xff0000
                )
                embed.set_footer(text=t(L, "owner.228"))
                await ctx.send(embed=embed, ephemeral=True)
                print(f"🔴 Protection DISABLED on {ctx.guild.name} by {ctx.author.name}")
        
        else:
            await ctx.send(t(L, "owner.198"), ephemeral=True)

    @commands.hybrid_command(name="backup_server", description="Perform a complete server backup")
    @commands.has_permissions(administrator=True)
    async def backup_server_command(self, ctx):
        """Perform a complete manual server backup"""
        if not self.is_bot_owner(ctx.author.id):
            await ctx.send(t(get_language(ctx.guild), "owner.149"), ephemeral=True)
            return
        
        await ctx.defer(ephemeral=True)
        L = get_language(ctx.guild)
        
        try:
            # perform the full backup
            await self.backup_complete_server(ctx.guild)
            
            # compte les elements sauvegardes
            backup_path = os.path.join("data", f"{ctx.guild.id}_server_backup.json")
            if os.path.exists(backup_path):
                with open(backup_path, 'r', encoding='utf-8') as f:
                    backup_data = json.load(f)
                
                channels_count = len(backup_data.get('channels', []))
                roles_count = len(backup_data.get('roles', []))
                
                embed = discord.Embed(
                    title=t(L, "owner.199"),
                    description=t(L, "owner.200"),
                    color=0x00ff00
                )
                
                embed.add_field(
                    name=t(L, "owner.201"),
                    value=t(L, "owner.202", v0=ctx.guild.name, v1=channels_count, v2=roles_count),
                    inline=False
                )
                
                embed.add_field(
                    name=t(L, "owner.203"),
                    value=f"• `{ctx.guild.id}_server_backup.json`\n"
                          f"• `{ctx.guild.id}_roles_backup.json`",
                    inline=True
                )
                
                embed.add_field(
                    name=t(L, "owner.204"),
                    value=f"<t:{int(datetime.now().timestamp())}:F>",
                    inline=True
                )
                
                embed.set_footer(text=t(L, "owner.205"))
                await ctx.followup.send(embed=embed, ephemeral=True)
            else:
                await ctx.followup.send(t(L, "owner.206"), ephemeral=True)
                
        except Exception as e:
            embed = discord.Embed(
                title=t(L, "owner.207"),
                description=t(L, "owner.208", v0=str(e)[:500], v1=type(e).__name__),
                color=0xff0000
            )
            await ctx.followup.send(embed=embed, ephemeral=True)
            print(f"❌ Manual backup error: {e}")

    @commands.hybrid_command(name="scan_dangerous_roles", description="Scan and detect dangerous roles")
    @commands.has_permissions(administrator=True)
    async def scan_dangerous_roles_command(self, ctx):
        """Manually scan the server's dangerous roles"""
        if not self.is_bot_owner(ctx.author.id):
            await ctx.send(t(get_language(ctx.guild), "owner.150"), ephemeral=True)
            return
        
        await ctx.defer(ephemeral=True)
        L = get_language(ctx.guild)
        
        try:
            # perform the scan
            await self.detect_and_register_dangerous_roles(ctx.guild)
            
            # charge les resultats
            guild_id = str(ctx.guild.id)
            dangerous_roles = self.load_dangerous_roles(guild_id)
            
            embed = discord.Embed(
                title=t(L, "owner.151"),
                description=t(L, "owner.152"),
                color=0xff9900
            )
            
            if dangerous_roles.get('roles'):
                dangerous_list = []
                for role_id in dangerous_roles['roles']:
                    role = ctx.guild.get_role(role_id)
                    if role:
                        dangerous_perms = []
                        if role.permissions.administrator:
                            dangerous_perms.append(t(L, "owner.257"))
                        if role.permissions.manage_guild:
                            dangerous_perms.append(t(L, "owner.258"))
                        if role.permissions.manage_roles:
                            dangerous_perms.append(t(L, "owner.259"))
                        if role.permissions.ban_members:
                            dangerous_perms.append(t(L, "owner.260"))
                        
                        dangerous_list.append(f"🎭 **{role.name}** - {', '.join(dangerous_perms)}")
                
                embed.add_field(
                    name=t(L, "owner.080"),
                    value="\n".join(dangerous_list[:10]) + ("\n..." if len(dangerous_list) > 10 else ""),
                    inline=False
                )
                
                embed.add_field(
                    name=t(L, "levelroles.027"),
                    value=t(L, "owner.209", v0=len(dangerous_roles['roles']), v1=int(datetime.now().timestamp())),
                    inline=True
                )
            else:
                embed.add_field(
                    name=t(L, "owner.210"),
                    value=t(L, "owner.211"),
                    inline=False
                )
            
            embed.set_footer(text=t(L, "owner.153"))
            await ctx.followup.send(embed=embed, ephemeral=True)
            
        except Exception as e:
            await ctx.followup.send(t(L, "owner.212", v0=str(e)[:500]), ephemeral=True)
            print(f"❌ Dangerous role scan error: {e}")

    @commands.hybrid_command(name="protection_status", description="Show the detailed protection status")
    @commands.has_permissions(administrator=True)
    async def protection_status(self, ctx):
        """Show a detailed report of the protection status"""
        if not self.is_bot_owner(ctx.author.id):
            await ctx.send(t(get_language(ctx.guild), "owner.154"), ephemeral=True)
            return
        L = get_language(ctx.guild)
        
        embed = discord.Embed(
            title=t(L, "owner.087"),
            description=t(L, "owner.088", v0=ctx.guild.name, v1=int(datetime.now().timestamp())),
            color=0x0099ff
        )
        
        # general status
        status_icon = "🟢" if self.protection_enabled else "🔴"
        embed.add_field(
            name=f"{status_icon} " + t(L, "owner.155"),
            value=t(L, "owner.089", v0='Enabled' if self.protection_enabled else 'Disabled', v1='Running' if self.protection_enabled else 'Stopped', v2=len(self.processed_events), v3='activée' if self.protection_enabled else 'désactivée', v4='en cours' if self.protection_enabled else 'arrêtée'),
            inline=True
        )
        
        # backups
        backup_server = os.path.exists(os.path.join("data", f"{ctx.guild.id}_server_backup.json"))
        backup_roles = os.path.exists(os.path.join("data", f"{ctx.guild.id}_roles_backup.json"))
        
        embed.add_field(
            name=t(L, "owner.079"),
            value=t(L, "owner.090", v0='✅' if backup_server else '❌', v1='✅' if backup_roles else '❌', v2=self.last_backup.strftime('%d/%m %H:%M') if self.last_backup else 'Never', v3=self.last_backup.strftime('%d/%m %H:%M') if self.last_backup else 'Jamais'),
            inline=True
        )
        
        # dangerous roles
        guild_id = str(ctx.guild.id)
        dangerous_roles = self.load_dangerous_roles(guild_id)
        dangerous_count = len(dangerous_roles.get('roles', []))
        
        embed.add_field(
            name=t(L, "owner.091"),
            value=t(L, "owner.092", v0=dangerous_count, v1='Yes' if self.protection_enabled else 'No', v2='Active' if dangerous_count > 0 else 'No risk', v3='oui' if self.protection_enabled else 'non', v4='active' if dangerous_count > 0 else 'aucun risque'),
            inline=True
        )
        
        # capacites de protection detaillees
        embed.add_field(
            name=t(L, "owner.093"),
            value=t(L, "owner.094"),
            inline=False
        )
        
        # limitations and important information
        limitations = []
        if not self.protection_enabled:
            limitations.append(t(L, "owner.095"))
        if not backup_server or not backup_roles:
            limitations.append(t(L, "owner.096"))
        if dangerous_count > 10:
            limitations.append(t(L, "owner.097"))
        
        # ajoute les vraies limitations techniques
        limitations.extend(['🚫 **Not automatically restorable:**', '• Vanity URL - Discord API limitation', '• Deleted messages - Not accessible after deletion', '• Custom invitations - Must be recreated manually', '• Boost level - Depends on users', '', '✅ **100% guaranteed restoration:**', '• All server images (icon, banner, etc.)', '• All security settings and permissions', '• Complete roles with members and hierarchy', '• Channels with exact permissions and settings', '• Complete server structure'] if L == "en" else ['🚫 **Non restaurable automatiquement :**', "• URL personnalisée - limite de l'API Discord", '• Messages supprimés - inaccessibles après suppression', '• Invitations personnalisées - à recréer manuellement', '• Niveau de boost - dépend des membres', '', '✅ **Restauration garantie à 100 % :**', '• Toutes les images du serveur (icône, bannière, etc.)', '• Tous les paramètres de sécurité et permissions', '• Rôles complets avec membres et hiérarchie', '• Salons avec permissions et paramètres exacts', '• Structure complète du serveur'])
        
        embed.add_field(
            name=t(L, "owner.098"),
            value="\n".join(limitations),
            inline=False
        )
        
        embed.set_footer(text=t(L, "owner.099"))
        
        await ctx.send(embed=embed, ephemeral=True)

    @commands.hybrid_command(name="protection_ping", description="Configure the role to ping for protection alerts")
    @commands.has_permissions(administrator=True)
    async def configure_protection_ping(self, ctx, *, role_or_clear: str = None):
        """Configure the role to ping during protection alerts"""
        if not self.is_bot_owner(ctx.author.id):
            await ctx.send(t(get_language(ctx.guild), "owner.156"), ephemeral=True)
            return
        
        L = get_language(ctx.guild)
        guild_id = str(ctx.guild.id)
        
        # load the current configuration
        try:
            with open("data/protection_ping_config.json", "r", encoding="utf-8") as f:
                ping_config = json.load(f)
        except FileNotFoundError:
            ping_config = {}
        except Exception as e:
            await ctx.send(t(L, "owner.213", v0=e), ephemeral=True)
            return
        
        if role_or_clear is None:
            # affiche la config actuelle
            current_role_id = ping_config.get(guild_id)
            if current_role_id:
                current_role = ctx.guild.get_role(current_role_id)
                if current_role:
                    embed = discord.Embed(
                        title=t(L, "owner.214"),
                        description=t(L, "owner.229", v0=current_role.mention),
                        color=0x00ff00
                    )
                else:
                    embed = discord.Embed(
                        title=t(L, "owner.214"),
                        description=t(L, "owner.230", v0=current_role_id),
                        color=0xff9900
                    )
            else:
                embed = discord.Embed(
                    title=t(L, "owner.214"),
                    description=t(L, "owner.215"),
                    color=0xff0000
                )
            
            embed.add_field(
                name=t(L, "tempvc.024"),
                value=t(L, "owner.157"),
                inline=False
            )
            
            await ctx.send(embed=embed, ephemeral=True)
            return
        
        # check if it is the command to remove
        if role_or_clear.lower() == 'clear':
            if guild_id in ping_config:
                del ping_config[guild_id]
                
                # sauvegarde la config
                os.makedirs("data", exist_ok=True)
                with open("data/protection_ping_config.json", "w", encoding="utf-8") as f:
                    json.dump(ping_config, f, indent=2, ensure_ascii=False)
                
                embed = discord.Embed(
                    title=t(L, "owner.216"),
                    description=t(L, "owner.217"),
                    color=0x00ff00
                )
                await ctx.send(embed=embed, ephemeral=True)
            else:
                await ctx.send(t(L, "owner.218"), ephemeral=True)
            return
        
        # try to find the role from the provided text
        role = None
        
        # check si c'est une mention de role
        if role_or_clear.startswith('<@&') and role_or_clear.endswith('>'):
            role_id = int(role_or_clear[3:-1])
            role = ctx.guild.get_role(role_id)
        else:
            # search by name
            role = discord.utils.get(ctx.guild.roles, name=role_or_clear)
            if not role:
                # cherche par ID
                try:
                    role_id = int(role_or_clear)
                    role = ctx.guild.get_role(role_id)
                except ValueError:
                    pass
        
        if not role:
            await ctx.send(t(L, "owner.158", v0=role_or_clear), ephemeral=True)
            return
        
        # configure the new role
        ping_config[guild_id] = role.id
        
        # sauvegarde la config
        try:
            os.makedirs("data", exist_ok=True)
            with open("data/protection_ping_config.json", "w", encoding="utf-8") as f:
                json.dump(ping_config, f, indent=2, ensure_ascii=False)
            
            embed = discord.Embed(
                title=t(L, "owner.159"),
                description=t(L, "owner.160", v0=role.mention),
                color=0x00ff00
            )
            
            embed.add_field(
                name=t(L, "owner.161"),
                value=t(L, "owner.162"),
                inline=False
            )
            
            await ctx.send(embed=embed, ephemeral=True)
            print(f"🔔 Ping role configured for {ctx.guild.name}: {role.name}")
            
        except Exception as e:
            await ctx.send(t(L, "owner.219", v0=e), ephemeral=True)
            print(f"❌ Ping config save error: {e}")

async def setup(bot):
    await bot.add_cog(OwnerCommands(bot))
