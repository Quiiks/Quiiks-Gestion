import json
import os
import time
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from i18n import get_language, t


class AnnoncePanelView(discord.ui.View):
    def __init__(
        self,
        cog,
        author_id: int,
        guild: discord.Guild,
        channel: discord.TextChannel,
        title: str,
        description: str
    ):
        super().__init__(timeout=300)
        self.cog = cog
        self.author_id = author_id
        self.guild = guild
        self.channel = channel
        self.title = title
        self.description = description
        self.selected_role_id: Optional[int] = None
        self.selected_special_ping: Optional[str] = None
        self.role_select = AnnonceRoleSelect(self)
        self.add_item(self.role_select)
        # translate the static button labels, the ones declared with decorators
        self._apply_button_labels()

    def _lang(self) -> str:
        return get_language(self.guild)

    def _apply_button_labels(self):
        if self._lang() != "fr":
            return
        labels = {
            "✏️ Edit message": t("fr", "annonce.051"),
            "👀 Preview": t("fr", "annonce.052"),
            "✅ Send": t("fr", "annonce.053"),
            "❌ Cancel": t("fr", "annonce.054"),
        }
        for item in self.children:
            if isinstance(item, discord.ui.Button) and item.label in labels:
                item.label = labels[item.label]

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                t(self._lang(), "annonce.019"),
                ephemeral=True)
            return False
        return True

    def get_available_role_ids(self) -> list:
        config = self.cog.load_config()
        guild_data = config.get(str(self.guild.id), {})
        role_ids = guild_data.get("roles", [])

        if role_ids:
            return [int(rid) for rid in role_ids if isinstance(rid, int)]

        categories = guild_data.get("categories", [])
        fallback_role_ids = []
        for category in categories:
            for role_id in category.get("roles", []):
                if isinstance(role_id, int) and role_id not in fallback_role_ids:
                    fallback_role_ids.append(role_id)
        return fallback_role_ids

    def get_available_special_pings(self) -> list[str]:
        return ["here", "everyone"]

    def get_selected_role(self) -> Optional[discord.Role]:
        if not self.selected_role_id:
            return None
        return self.guild.get_role(self.selected_role_id)

    def get_selected_ping_text(self) -> str:
        role = self.get_selected_role()
        if role:
            return role.mention
        if self.selected_special_ping == "here":
            return "@here"
        if self.selected_special_ping == "everyone":
            return "@everyone"
        return t(self._lang(), "annonce.001")

    def build_embed(self, include_ping_field: bool = False) -> discord.Embed:
        L = self._lang()
        embed = discord.Embed(
            title=self.title,
            description=self.description,
            color=discord.Color.red()
        )

        if include_ping_field:
            ping_text = self.get_selected_ping_text()
            if ping_text == t(L, "annonce.001"):
                embed.add_field(name=t(L, "annonce.042"),
                                value=t(L, "annonce.043"), inline=False)
            else:
                embed.add_field(name=t(L, "annonce.042"), value=ping_text, inline=False)

        embed.set_footer(text=t(L, "annonce.003", v0=self.guild.me.display_name))
        return embed

    async def refresh_role_select(self, interaction: discord.Interaction, edited_content: Optional[str] = None):
        new_role_select = AnnonceRoleSelect(self)
        self.remove_item(self.role_select)
        self.role_select = new_role_select
        self.add_item(self.role_select)
        kwargs = {"view": self}
        if edited_content is not None:
            kwargs["content"] = edited_content
        await interaction.response.edit_message(**kwargs)

    def build_panel_text(self) -> str:
        L = self._lang()
        role_text = self.get_selected_ping_text()
        title_text = self.title if self.title else t(L, "annonce.002")
        message_text = (self.description[:180] + "...") if len(self.description) > 180 else self.description
        if not message_text:
            message_text = t(L, "annonce.002")

        if L == "fr":
            return (
                f"📢 **Panneau d'annonce**\n"
                f"Salon cible: {self.channel.mention}\n"
                f"Ping: {role_text}\n"
                f"Titre: {title_text}\n"
                f"Message: {message_text}\n\n"
                "1) Choisis un rôle (optionnel)\n"
                "2) Clique **✏️ Éditer le message**\n"
                "3) Clique **👀 Aperçu** puis **✅ Envoyer**"
            )
        return (
            f"📢 **Announcement panel**\n"
            f"Target channel: {self.channel.mention}\n"
            f"Ping: {role_text}\n"
            f"Title: {title_text}\n"
            f"Message: {message_text}\n\n"
            "1) Pick a role (optional)\n"
            "2) Click **✏️ Edit message**\n"
            "3) Click **👀 Preview** then **✅ Send**"
        )

    @discord.ui.button(label="✏️ Edit message", style=discord.ButtonStyle.primary, row=0)
    async def edit_message(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = AnnonceMessageModal(self)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="👀 Preview", style=discord.ButtonStyle.secondary, row=2)
    async def preview(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self._lang()
        role = self.get_selected_role()
        if role:
            preview_content = role.mention
        elif self.selected_special_ping == "here":
            preview_content = "@here"
        elif self.selected_special_ping == "everyone":
            preview_content = "@everyone"
        else:
            preview_content = t(L, "annonce.020")

        await interaction.response.send_message(
            content=preview_content,
            embed=self.build_embed(include_ping_field=True),
            ephemeral=True
        )

    @discord.ui.button(label="✅ Send", style=discord.ButtonStyle.success, row=2)
    async def send(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self._lang()
        remaining = self.cog.get_remaining_cooldown_seconds(self.guild.id)
        if remaining > 0:
            await interaction.response.send_message(
                t(L, "annonce.021", v0=remaining),
                ephemeral=True
            )
            return

        role = self.get_selected_role()
        content = None
        if role:
            content = role.mention
        elif self.selected_special_ping == "here":
            content = "@here"
        elif self.selected_special_ping == "everyone":
            content = "@everyone"

        role_was_mentionable = False
        if role and not role.mentionable:
            role_was_mentionable = True
            try:
                await role.edit(
                    mentionable=True,
                    reason=f"Temporary announcement by {interaction.user}"
                )
            except Exception:
                role_was_mentionable = False

        sent_message = await self.channel.send(content=content, embed=self.build_embed(include_ping_field=False))
        self.cog.register_announcement_send(self.guild.id)

        if role and role_was_mentionable:
            try:
                await role.edit(
                    mentionable=False,
                    reason=t(L, "annonce.055", v0=interaction.user)
                )
            except Exception:
                pass

        try:
            selected_ping_label = (
                role.name if role else
                "@here" if self.selected_special_ping == "here" else
                "@everyone" if self.selected_special_ping == "everyone" else
                t(L, "annonce.044")
            )
            preview_text = self.description[:100] + ('...' if len(self.description) > 100 else '')
            await self.cog.bot.log_bot_action(
                interaction.guild,
                interaction.user,
                "annonce",
                self.channel,
                t(L, "annonce.022", v0=self.channel.name, v1=selected_ping_label, v2=preview_text)
            )
        except Exception:
            pass

        self.stop()
        for child in self.children:
            child.disabled = True

        await interaction.response.edit_message(
            content=t(L, "annonce.023", v0=self.channel.mention, v1=sent_message.jump_url),
            view=self
        )

    @discord.ui.button(label="❌ Cancel", style=discord.ButtonStyle.danger, row=2)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self._lang()
        self.stop()
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(
            content=t(L, "annonce.024"), view=self)

class AnnonceRoleSelect(discord.ui.Select):
    def __init__(self, panel: AnnoncePanelView):
        self.panel = panel
        options = self._build_options()

        super().__init__(
            placeholder=t(panel._lang(), "annonce.004"),
            min_values=1,
            max_values=1,
            options=options,
            row=1,
            disabled=(len(options) == 1 and options[0].value == "none")
        )

    def _build_options(self) -> list[discord.SelectOption]:
        L = self.panel._lang()
        role_ids = self.panel.get_available_role_ids()
        special_pings = self.panel.get_available_special_pings()
        role_options = []

        if "here" in special_pings:
            role_options.append(discord.SelectOption(label="@here", value="special:here"))
        if "everyone" in special_pings:
            role_options.append(discord.SelectOption(label="@everyone", value="special:everyone"))

        for role_id in role_ids[:25]:
            role = self.panel.guild.get_role(role_id)
            if role:
                role_options.append(
                    discord.SelectOption(label=role.name[:100], value=str(role.id))
                )

        if not role_options:
            return [discord.SelectOption(
                label=t(L, "annonce.045"),
                value="none")]

        return role_options

    async def callback(self, interaction: discord.Interaction):
        L = self.panel._lang()
        value = self.values[0]
        if value == "none":
            await interaction.response.send_message(
                t(L, "annonce.025"), ephemeral=True)
            return

        if value.startswith("special:"):
            self.panel.selected_role_id = None
            self.panel.selected_special_ping = value.split(":", 1)[1]
            await self.panel.refresh_role_select(interaction, edited_content=self.panel.build_panel_text())
            return

        self.panel.selected_role_id = int(value)
        self.panel.selected_special_ping = None
        role = self.panel.get_selected_role()
        if role:
            await self.panel.refresh_role_select(interaction, edited_content=self.panel.build_panel_text())
        else:
            await interaction.response.send_message(
                t(L, "annonce.026"), ephemeral=True)


class AnnonceMessageModal(discord.ui.Modal):
    def __init__(self, panel: AnnoncePanelView):
        L = panel._lang()
        super().__init__(title=t(L, "annonce.005"))
        self.panel = panel

        self.annonce_title = discord.ui.TextInput(
            label=t(L, "annonce.006"),
            placeholder=t(L, "annonce.007"),
            default=panel.title,
            required=True,
            max_length=256
        )

        self.annonce_message = discord.ui.TextInput(
            label=t(L, "annonce.008"),
            placeholder=t(L, "annonce.009"),
            default=panel.description,
            required=True,
            style=discord.TextStyle.paragraph,
            max_length=4000
        )

        self.add_item(self.annonce_title)
        self.add_item(self.annonce_message)

    async def on_submit(self, interaction: discord.Interaction):
        self.panel.title = self.annonce_title.value.strip()
        self.panel.description = self.annonce_message.value.strip()
        await interaction.response.edit_message(content=self.panel.build_panel_text(), view=self.panel)


class AnnonceCommand(commands.Cog):
    annonce_group = app_commands.Group(name="annonce", description="Interactive announcement system")

    def __init__(self, bot):
        self.bot = bot
        self.config_file = os.path.join("data", "annonce_config.json")
        self.last_send_timestamps = {}

    def load_config(self) -> dict:
        try:
            if not os.path.exists(self.config_file):
                return {}
            with open(self.config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}

    def save_config(self, config: dict):
        os.makedirs("data", exist_ok=True)
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)

    def get_or_init_guild_data(self, guild_id: str) -> dict:
        config = self.load_config()
        if guild_id not in config:
            config[guild_id] = {}
        guild_data = config[guild_id]

        if "roles" not in guild_data:
            role_ids = []
            for category in guild_data.get("categories", []):
                for role_id in category.get("roles", []):
                    if isinstance(role_id, int) and role_id not in role_ids:
                        role_ids.append(role_id)
            guild_data["roles"] = role_ids

        if "allowed_roles" not in guild_data:
            guild_data["allowed_roles"] = []

        if "cooldown_seconds" not in guild_data:
            guild_data["cooldown_seconds"] = 0

        return config

    def get_remaining_cooldown_seconds(self, guild_id: int) -> int:
        config = self.get_or_init_guild_data(str(guild_id))
        guild_data = config.get(str(guild_id), {})
        cooldown_seconds = max(0, int(guild_data.get("cooldown_seconds", 0) or 0))
        if cooldown_seconds <= 0:
            return 0

        last_ts = self.last_send_timestamps.get(guild_id)
        if last_ts is None:
            return 0

        elapsed = int(time.time() - last_ts)
        remaining = cooldown_seconds - elapsed
        return remaining if remaining > 0 else 0

    def register_announcement_send(self, guild_id: int):
        self.last_send_timestamps[guild_id] = time.time()

    def has_annonce_access(self, member: discord.Member, guild_data: dict) -> bool:
        if member.guild_permissions.administrator or member.guild_permissions.manage_guild:
            return True

        allowed_roles = guild_data.get("allowed_roles", [])
        if not allowed_roles:
            return False

        member_role_ids = {role.id for role in member.roles}
        return any(role_id in member_role_ids for role_id in allowed_roles if isinstance(role_id, int))

    @annonce_group.command(name="setup", description="Configure the ping roles and the roles allowed to use /annonce")
    @app_commands.describe(
        action="Action to perform",
        role="Role to add/remove",
        cooldown_seconds="Cooldown between two announcements (in seconds, cooldown_set action)"
    )
    @app_commands.choices(
        action=[
            app_commands.Choice(name="Ping • Add", value="add"),
            app_commands.Choice(name="Ping • Remove", value="remove"),
            app_commands.Choice(name="Access • Add", value="access_add"),
            app_commands.Choice(name="Access • Remove", value="access_remove"),
            app_commands.Choice(name="Cooldown • Set", value="cooldown_set")
        ]
    )
    async def annonce_setup(
        self,
        interaction: discord.Interaction,
        action: app_commands.Choice[str],
        role: Optional[discord.Role] = None,
        cooldown_seconds: Optional[int] = None
    ):
        L = get_language(interaction)
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message(
                t(L, "annonce.027"),
                ephemeral=True)
            return

        guild_id = str(interaction.guild.id)
        config = self.get_or_init_guild_data(guild_id)
        guild_data = config[guild_id]
        role_ids = guild_data.setdefault("roles", [])
        allowed_roles = guild_data.setdefault("allowed_roles", [])

        if action.value == "cooldown_set":
            if cooldown_seconds is None:
                await interaction.response.send_message(
                    t(L, "annonce.046"),
                    ephemeral=True
                )
                return

            if cooldown_seconds < 0 or cooldown_seconds > 86400:
                await interaction.response.send_message(
                    t(L, "annonce.047"),
                    ephemeral=True
                )
                return

            guild_data["cooldown_seconds"] = int(cooldown_seconds)
            self.save_config(config)
            await interaction.response.send_message(
                t(L, "annonce.028", v0=int(cooldown_seconds)),
                ephemeral=True
            )
            return

        if role is None:
            await interaction.response.send_message(
                t(L, "annonce.029"),
                ephemeral=True
            )
            return

        if action.value == "access_add":
            if role.id in allowed_roles:
                await interaction.response.send_message(
                    t(L, "annonce.048", v0=role.mention),
                    ephemeral=True
                )
                return

            allowed_roles.append(role.id)
            self.save_config(config)
            await interaction.response.send_message(
                t(L, "annonce.030", v0=role.mention),
                ephemeral=True
            )
            return

        if action.value == "access_remove":
            if role.id not in allowed_roles:
                await interaction.response.send_message(
                    t(L, "annonce.049", v0=role.mention),
                    ephemeral=True
                )
                return

            allowed_roles.remove(role.id)
            self.save_config(config)
            await interaction.response.send_message(
                t(L, "annonce.031", v0=role.mention),
                ephemeral=True
            )
            return

        if action.value == "add":
            if role.id in role_ids:
                await interaction.response.send_message(
                    t(L, "annonce.050", v0=role.mention),
                    ephemeral=True
                )
                return

            role_ids.append(role.id)
            self.save_config(config)
            await interaction.response.send_message(
                t(L, "annonce.032", v0=role.mention),
                ephemeral=True
            )
            return

        if role.id not in role_ids:
            await interaction.response.send_message(
                t(L, "annonce.033", v0=role.mention),
                ephemeral=True
            )
            return

        role_ids.remove(role.id)

        self.save_config(config)
        await interaction.response.send_message(
            t(L, "annonce.010", v0=role.mention),
            ephemeral=True
        )

    @annonce_group.command(name="send", description="Open the interactive announcement panel")
    @app_commands.describe(
        channel="Channel where to send the announcement (default: this channel)"
    )
    async def annonce_send(
        self,
        interaction: discord.Interaction,
        channel: Optional[discord.TextChannel] = None
    ):
        L = get_language(interaction)
        target_channel = channel or interaction.channel
        if not isinstance(target_channel, discord.TextChannel):
            await interaction.response.send_message(
                t(L, "annonce.034"),
                ephemeral=True)
            return

        if not target_channel.permissions_for(interaction.guild.me).send_messages:
            await interaction.response.send_message(
                t(L, "annonce.035", v0=target_channel.mention),
                ephemeral=True
            )
            return

        config = self.get_or_init_guild_data(str(interaction.guild.id))
        self.save_config(config)
        guild_data = config.get(str(interaction.guild.id), {})
        role_ids = guild_data.get("roles", [])

        if not self.has_annonce_access(interaction.user, guild_data):
            await interaction.response.send_message(
                t(L, "annonce.036"),
                ephemeral=True
            )
            return

        if not role_ids:
            await interaction.response.send_message(
                t(L, "annonce.037"),
                ephemeral=True
            )
            return

        panel = AnnoncePanelView(
            cog=self,
            author_id=interaction.user.id,
            guild=interaction.guild,
            channel=target_channel,
            title=t(L, "annonce.011"),
            description=""
        )

        await interaction.response.send_message(content=panel.build_panel_text(), view=panel, ephemeral=True)

    @annonce_group.command(name="list", description="Show the configured ping roles and categories")
    async def annonce_list(self, interaction: discord.Interaction):
        L = get_language(interaction)
        config = self.get_or_init_guild_data(str(interaction.guild.id))
        self.save_config(config)
        guild_data = config.get(str(interaction.guild.id), {})
        role_ids = guild_data.get("roles", [])
        cooldown_seconds = int(guild_data.get("cooldown_seconds", 0) or 0)

        if not self.has_annonce_access(interaction.user, guild_data):
            await interaction.response.send_message(
                t(L, "annonce.038"),
                ephemeral=True
            )
            return

        if not role_ids:
            await interaction.response.send_message(
                t(L, "annonce.039"),
                ephemeral=True
            )
            return

        embed = discord.Embed(
            title=t(L, "annonce.012"),
            description=t(L, "annonce.013"),
            color=0x1e90ff
        )

        valid_roles = []
        for role_id in role_ids:
            role = interaction.guild.get_role(role_id)
            if role:
                valid_roles.append(role.mention)

        valid_access_roles = []
        for role_id in guild_data.get("allowed_roles", []):
            role = interaction.guild.get_role(role_id)
            if role:
                valid_access_roles.append(role.mention)

        if not valid_roles:
            await interaction.response.send_message(
                t(L, "annonce.040"),
                ephemeral=True
            )
            return

        embed.add_field(name=t(L, "annonce.014"), value="\n".join(valid_roles[:25]), inline=False)
        embed.add_field(
            name=t(L, "annonce.015"),
            value="@here\n@everyone",
            inline=False
        )
        embed.add_field(
            name=t(L, "annonce.016"),
            value="\n".join(valid_access_roles[:25]) if valid_access_roles
                  else t(L, "annonce.041"),
            inline=False
        )
        embed.add_field(name=t(L, "annonce.017"), value=f"{cooldown_seconds}s", inline=False)
        embed.set_footer(text=t(L, "annonce.018", v0=len(valid_roles)))
        await interaction.response.send_message(embed=embed, ephemeral=True)

async def setup(bot):
    await bot.add_cog(AnnonceCommand(bot))
