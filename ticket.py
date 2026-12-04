from __future__ import annotations
import discord
from discord.ext import commands
from discord import app_commands
from discord.ui import View, Button, Select
import json
import os
import datetime
import asyncio
import io

from i18n import get_language, t
from config import MAIN_OWNER_ID

class TicketPanelView(View):
    def __init__(self, panel_data):
        super().__init__(timeout=None)
        for panel in panel_data.values():
            self.add_item(Button(
                style=discord.ButtonStyle.blurple,
                emoji=panel["emoji"],
                custom_id=f"ticket_create_{panel['custom_id']}"
            ))

class TicketCloseView(View):
    def __init__(self, lang="en"):
        super().__init__(timeout=None)
        self.add_item(Button(
            style=discord.ButtonStyle.red,
            emoji="🔒",
            label=t(lang, "ticket.058"),
            custom_id="close_ticket"
        ))
        self.add_item(Button(
            style=discord.ButtonStyle.green,
            emoji="🛡️",
            label=t(lang, "ticket.059"),
            custom_id="claim_ticket_button"
        ))

class PanelNavigationView(View):
    def __init__(self, lang="en"):
        super().__init__(timeout=None)
        self.add_item(Button(style=discord.ButtonStyle.secondary, emoji="⏮️", custom_id="first_page"))
        self.add_item(Button(style=discord.ButtonStyle.blurple, label=t(lang, "ticket.060"), custom_id="prev_page"))
        self.add_item(Button(style=discord.ButtonStyle.red, label=t(lang, "ticket.061"), custom_id="delete_panel"))
        self.add_item(Button(style=discord.ButtonStyle.blurple, label=t(lang, "ticket.062"), custom_id="next_page"))
        self.add_item(Button(style=discord.ButtonStyle.secondary, emoji="⏭️", custom_id="last_page"))

class Ticket(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = 'data/tickets_config.json'
        self.load_config()

    def load_config(self):
        """Load the configuration from the JSON file."""
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
        else:
            self.config = {
                "enabled": True,
                "ticket_counter": 0,
                "tickets": {},
                "transcripts_channel": None,
                "staff_mentions": [],  # list of staff roles instead of a single one
                "ticket_category": None,
                "panels": {}
            }
            self.save_config()

    def save_config(self):
        """Save the configuration to the JSON file."""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=4)

    def calculate_time_elapsed(self, created_at_str, lang="en"):
        """Calculate the time elapsed since the ticket was created."""
        try:
            created_at = datetime.datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=datetime.timezone.utc)

            now = datetime.datetime.now(datetime.timezone.utc)
            elapsed = now - created_at

            days = elapsed.days
            hours, remainder = divmod(elapsed.seconds, 3600)
            minutes, seconds = divmod(remainder, 60)

            if days > 0:
                return f"{days}d {hours}h {minutes}min"
            elif hours > 0:
                return f"{hours}h {minutes}min {seconds}s"
            elif minutes > 0:
                return f"{minutes}min {seconds}s"
            else:
                return f"{seconds}s"
        except Exception as e:
            print(f"Elapsed time calculation error: {e}")
            return t(lang, "remove_sanctions.040")

    def load_owner_config(self):
        """Load the owner configuration."""
        try:
            with open("data/bot_owners.json", "r") as f:
                return json.load(f)
        except:
            return {"owners": [], "principal_owners": []}

    async def is_owner(self, user_id: int):
        """Check whether the user is a bot owner."""
        try:
            # if this is the permanent main owner
            if user_id == MAIN_OWNER_ID:
                return True

            data = self.load_owner_config()
            # check principal_owners et les owners classiques
            return (user_id in data.get("principal_owners", []) or
                    user_id in data.get("owners", []))
        except Exception as e:
            print(f"Owner check error: {e}")
            return False

    async def has_staff_role(self, member: discord.Member):
        """Check whether the user has one of the configured staff roles."""
        # migrate the old format
        if "staff_mention" in self.config and "staff_mentions" not in self.config:
            self.config["staff_mentions"] = [self.config["staff_mention"]] if self.config["staff_mention"] else []
            del self.config["staff_mention"]
            self.save_config()

        if not self.config.get("staff_mentions"):
            return False

        # check si le membre a au moins un role staff
        for role_id in self.config["staff_mentions"]:
            staff_role = member.guild.get_role(role_id)
            if staff_role and staff_role in member.roles:
                return True

        return False

    def get_ticket_staff_role_ids(self, ticket_info: dict):
        """Return staff role IDs allowed to manage this ticket (panel roles first, then global roles)."""
        # migrate the old format
        if "staff_mention" in self.config and "staff_mentions" not in self.config:
            self.config["staff_mentions"] = [self.config["staff_mention"]] if self.config["staff_mention"] else []
            del self.config["staff_mention"]
            self.save_config()

        panel_id = ticket_info.get("panel_id")
        panel = self.config.get("panels", {}).get(panel_id, {})
        panel_roles = panel.get("mention_roles", []) if isinstance(panel, dict) else []

        if panel_roles:
            return panel_roles
        return self.config.get("staff_mentions", [])

    async def can_manage_ticket(self, member: discord.Member, ticket_info: dict):
        """Check whether a member can manage a ticket (owner or configured ticket staff role)."""
        if await self.is_owner(member.id):
            return True

        allowed_role_ids = self.get_ticket_staff_role_ids(ticket_info)
        if not allowed_role_ids:
            return False

        member_role_ids = {role.id for role in member.roles}
        return any(role_id in member_role_ids for role_id in allowed_role_ids)

    @app_commands.command(name="ticket-manage-setup", description="Configure a ticket panel")
    @app_commands.describe(
        custom_id="Unique panel ID",
        name="Name shown in the embed",
        emoji="Panel emoji",
        ticket_name="Name used to create tickets (e.g. Question -> Ticket-Question-0001)",
        banner_url="Banner image URL for the embed (optional)",
        thumbnail_url="Thumbnail URL for the embed (optional)",
        description="Custom description for this panel (optional)"
    )
    async def ticket_manage_setup(
        self,
        interaction: discord.Interaction,
        custom_id: str,
        name: str,
        emoji: str,
        ticket_name: str,
        banner_url: str = None,
        thumbnail_url: str = None,
        description: str = None
    ):
        """Configure a ticket panel."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        # check si le custom_id existe deja
        if custom_id in self.config["panels"]:
            await interaction.response.send_message(
                t(L, "ticket.063"), ephemeral=True)
            return

        # create the panel with the new options
        panel_config = {
            "name": name,
            "emoji": emoji,
            "ticket_name": ticket_name,
            "custom_id": custom_id,
            "mention_roles": []  # liste vide par defaut pour plusieurs roles
        }
        # add urls if provided
        if banner_url:
            panel_config["banner_url"] = banner_url
        if thumbnail_url:
            panel_config["thumbnail_url"] = thumbnail_url
        if description:
            panel_config["description"] = description

        self.config["panels"][custom_id] = panel_config

        self.save_config()
        # log l'action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="ticket_panel_create",
                target=name,
                details=t(L, "ticket.113", v0=custom_id, v1=name, v2=ticket_name)
            )
        except:
            pass

        # confirmation message with details
        confirmation_msg = t(L, "ticket.001", v0=name)
        confirmation_msg += t(L, "ticket.002")

        if banner_url or thumbnail_url:
            confirmation_msg += t(L, "ticket.009")
            if banner_url:
                confirmation_msg += f"\n🖼️ Banner: {banner_url}" if L == "en" else f"\n🖼️ Bannière : {banner_url}"
            if thumbnail_url:
                confirmation_msg += f"\n🎯 Thumbnail: {thumbnail_url}" if L == "en" else f"\n🎯 Miniature : {thumbnail_url}"

        await interaction.response.send_message(confirmation_msg, ephemeral=True)

    async def check_required_roles(self, interaction: discord.Interaction, panel_id: str):
        """Check whether the user has the required roles to use the panel."""
        L = get_language(interaction)
        panel = self.config["panels"].get(panel_id)
        if not panel or not panel.get("required_roles"):
            return True

        for role_id in panel["required_roles"]:
            role = interaction.guild.get_role(role_id)
            if role and role not in interaction.user.roles:
                await interaction.response.send_message(
                    t(L, "ticket.114", v0=role.mention),
                    ephemeral=True
                )
                return False
        return True


    @app_commands.command(name="ticket-manage-list", description="List all ticket panels")
    async def ticket_manage_list(self, interaction: discord.Interaction):
        """List all configured ticket panels."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        if not self.config["panels"]:
            await interaction.response.send_message(
                t(L, "ticket.064"), ephemeral=True)
            return

        embed = discord.Embed(
            title=t(L, "ticket.187"),
            description=t(L, "ticket.020"),
            color=0x2F3136
        )

        for panel_id, panel in self.config["panels"].items():
            # migre l'ancien mention_role vers mention_roles
            if "mention_roles" not in panel:
                if "mention_role" in panel:
                    panel["mention_roles"] = [panel["mention_role"]]
                    del panel["mention_role"]
                else:
                    panel["mention_roles"] = []
                # save after migration
                self.save_config()

            # affiche mention_roles
            mention_roles_text = t(L, "ticket.021") if not panel.get("mention_roles") else ", ".join([f"<@&{role}>" for role in panel["mention_roles"]])

            # image information
            images_info = []
            if panel.get("banner_url"):
                images_info.append(t(L, "ticket.029"))
            if panel.get("thumbnail_url"):
                images_info.append(t(L, "ticket.030"))
            images_text = ", ".join(images_info) if images_info else t(L, "role_management.024")

            embed.description += t(L, "ticket.010", v0=panel_id, v1=panel['name'], v2=panel['emoji'], v3=panel['ticket_name'], v4=mention_roles_text, v5=images_text)

        embed.set_footer(text=t(L, "ticket.022"))

        view = discord.ui.View()
        view.add_item(discord.ui.Button(style=discord.ButtonStyle.secondary, emoji="⏮️", custom_id="first_page", row=0))
        view.add_item(discord.ui.Button(style=discord.ButtonStyle.blurple, label=t(L, "ticket.060"), custom_id="prev_page", row=0))
        view.add_item(discord.ui.Button(style=discord.ButtonStyle.red, label=t(L, "ticket.061"), custom_id="delete_panel", row=0))
        view.add_item(discord.ui.Button(style=discord.ButtonStyle.blurple, label=t(L, "ticket.062"), custom_id="next_page", row=0))
        view.add_item(discord.ui.Button(style=discord.ButtonStyle.secondary, emoji="⏭️", custom_id="last_page", row=0))

        await interaction.response.send_message(embed=embed, view=view)

    @app_commands.command(name="ticket-manage-send", description="Send a ticket panel")
    async def ticket_manage_send(self, interaction: discord.Interaction):
        """Send a ticket panel."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        # config du style custom
        panel_style = self.config.get("panel_style", {})

        # custom or default title
        title = panel_style.get("title", t(L, "ticket.011"))

        # description custom ou par defaut
        if panel_style.get("description"):
            description = panel_style["description"]
        else:
            description = t(L, "ticket.012", v0='\n'.join((f"{i}. {panel['name']} {panel['emoji']}" for i, panel in enumerate(self.config['panels'].values(), 1))))

        # custom or default color
        color = panel_style.get("color", 0x2F3136)

        embed = discord.Embed(
            title=title,
            description=description,
            color=color
        )

        # ajoute la banniere si configuree
        if panel_style.get("banner_url"):
            embed.set_image(url=panel_style["banner_url"])

        # add the thumbnail if configured
        if panel_style.get("thumbnail_url"):
            embed.set_thumbnail(url=panel_style["thumbnail_url"])

        await interaction.channel.send(embed=embed, view=TicketPanelView(self.config["panels"]))
        await interaction.response.send_message(t(L, "ticket.023"), ephemeral=True)


    @app_commands.command(name="ticket-manage-delete", description="Delete a ticket panel")
    async def ticket_manage_delete(self, interaction: discord.Interaction, custom_id: str):
        """Delete a ticket panel."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        if custom_id in self.config["panels"]:
            del self.config["panels"][custom_id]
            self.save_config()

            # log l'action
            try:
                await self.bot.log_bot_action(
                    guild=interaction.guild,
                    user=interaction.user,
                    action="ticket_panel_delete",
                    target=f"Panel #{custom_id}",
                    details=t(L, "ticket.159", v0=custom_id)
                )
            except:
                pass

            await interaction.response.send_message(
                t(L, "ticket.065", v0=custom_id),
                ephemeral=True)
        else:
            await interaction.response.send_message(
                t(L, "ticket.066"), ephemeral=True)

    @app_commands.command(name="ticket-manage-edit", description="Edit a ticket panel's customization")
    @app_commands.describe(
        custom_id="Panel ID to modify",
        banner_url="Banner image URL for the embed (leave empty to remove)",
        thumbnail_url="Thumbnail URL for the embed (leave empty to remove)",
        description="Custom description for this panel (leave empty to remove)",
        add_mention_role="Role to ADD to the mention roles list",
        remove_mention_role="Role to REMOVE from the mention roles list"
    )
    async def ticket_manage_edit(
        self,
        interaction: discord.Interaction,
        custom_id: str,
        banner_url: str = None,
        thumbnail_url: str = None,
        description: str = None,
        add_mention_role: discord.Role = None,
        remove_mention_role: discord.Role = None
    ):
        """Edit a ticket panel's customization."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        if custom_id not in self.config["panels"]:
            await interaction.response.send_message(
                t(L, "ticket.066"), ephemeral=True)
            return

        panel = self.config["panels"][custom_id]
        changes = []

        # ensure mention_roles exists (migration from the old mention_role)
        if "mention_roles" not in panel:
            if "mention_role" in panel:
                # migre l'ancien format
                panel["mention_roles"] = [panel["mention_role"]]
                del panel["mention_role"]
            else:
                panel["mention_roles"] = []

        # handle the banner
        if banner_url is not None:
            if banner_url.strip() == "":
                # enleve la banniere
                if "banner_url" in panel:
                    del panel["banner_url"]
                    changes.append(t(L, "ticket.115"))
            else:
                # add/update the banner
                panel["banner_url"] = banner_url.strip()
                changes.append(t(L, "ticket.067", v0=banner_url.strip()))

        # gere la thumbnail
        if thumbnail_url is not None:
            if thumbnail_url.strip() == "":
                # remove the thumbnail
                if "thumbnail_url" in panel:
                    del panel["thumbnail_url"]
                    changes.append(t(L, "ticket.116"))
            else:
                # ajoute/met a jour la thumbnail
                panel["thumbnail_url"] = thumbnail_url.strip()
                changes.append(t(L, "ticket.068", v0=thumbnail_url.strip()))

        # handle the custom description
        if description is not None:
            if description.strip() == "":
                if "description" in panel:
                    del panel["description"]
                    changes.append(t(L, "ticket.117"))
            else:
                panel["description"] = description.strip()
                changes.append(t(L, "ticket.069"))

        # gere l'ajout d'un role a mentionner
        if add_mention_role is not None:
            if add_mention_role.id not in panel["mention_roles"]:
                panel["mention_roles"].append(add_mention_role.id)
                changes.append(t(L, "ticket.070", v0=add_mention_role.mention))
            else:
                changes.append(t(L, "ticket.071", v0=add_mention_role.mention))

        # handle removing a role to mention
        if remove_mention_role is not None:
            if remove_mention_role.id in panel["mention_roles"]:
                panel["mention_roles"].remove(remove_mention_role.id)
                changes.append(t(L, "ticket.072", v0=remove_mention_role.mention))
            else:
                changes.append(t(L, "ticket.073", v0=remove_mention_role.mention))

        if not changes:
            await interaction.response.send_message(
                t(L, "ticket.074"), ephemeral=True)
            return

        self.save_config()

        # log l'action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="ticket_panel_edit",
                target=f"Panel {panel['name']}",
                details=t(L, "ticket.160", v0=panel['name']) + ", ".join(changes)
            )
        except:
            pass

        # show the currently configured roles
        if panel["mention_roles"]:
            role_mentions = [f"<@&{role_id}>" for role_id in panel["mention_roles"]]
            roles_info = t(L, "ticket.024", v0=len(panel['mention_roles'])) + "\n".join(role_mentions)
        else:
            roles_info = t(L, "ticket.013")

        confirmation_msg = t(L, "ticket.025", v0=panel['name']) + "\n".join(changes) + roles_info
        await interaction.response.send_message(confirmation_msg, ephemeral=True)

    @app_commands.command(name="ticket-panel-style", description="Configure the appearance of the main ticket panel")
    @app_commands.describe(
        banner_url="Banner image URL for the main embed (leave empty to remove)",
        thumbnail_url="Thumbnail URL for the main embed (leave empty to remove)",
        title="Main embed title (optional)",
        description="Custom main embed description (optional)",
        color="Embed color in hex (e.g. #2F3136)"
    )
    async def ticket_panel_style(
        self,
        interaction: discord.Interaction,
        banner_url: str = None,
        thumbnail_url: str = None,
        title: str = None,
        description: str = None,
        color: str = None
    ):
        """Configure the appearance of the main ticket panel."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        # init la config du panel principal si elle existe pas
        if "panel_style" not in self.config:
            self.config["panel_style"] = {}

        changes = []
        panel_style = self.config["panel_style"]

        # handle the banner
        if banner_url is not None:
            if banner_url.strip() == "":
                if "banner_url" in panel_style:
                    del panel_style["banner_url"]
                    changes.append(t(L, "ticket.115"))
            else:
                panel_style["banner_url"] = banner_url.strip()
                changes.append(t(L, "ticket.075"))

        # gere la thumbnail
        if thumbnail_url is not None:
            if thumbnail_url.strip() == "":
                if "thumbnail_url" in panel_style:
                    del panel_style["thumbnail_url"]
                    changes.append(t(L, "ticket.116"))
            else:
                panel_style["thumbnail_url"] = thumbnail_url.strip()
                changes.append(t(L, "ticket.076"))

        # handle the title
        if title is not None:
            if title.strip() == "":
                if "title" in panel_style:
                    del panel_style["title"]
                    changes.append(t(L, "ticket.118"))
            else:
                panel_style["title"] = title.strip()
                changes.append(t(L, "ticket.077", v0=title.strip()))

        # gere la description
        if description is not None:
            if description.strip() == "":
                if "description" in panel_style:
                    del panel_style["description"]
                    changes.append(t(L, "ticket.117"))
            else:
                panel_style["description"] = description.strip()
                changes.append(t(L, "ticket.069"))

        # handle the color
        if color is not None:
            if color.strip() == "":
                if "color" in panel_style:
                    del panel_style["color"]
                    changes.append(t(L, "ticket.119"))
            else:
                # convertit la couleur hex en int
                try:
                    color_hex = color.strip().replace("#", "")
                    color_int = int(color_hex, 16)
                    panel_style["color"] = color_int
                    changes.append(t(L, "ticket.120", v0=color_hex))
                except ValueError:
                    await interaction.response.send_message(
                        t(L, "ticket.166"), ephemeral=True)
                    return

        if not changes:
            await interaction.response.send_message(
                t(L, "ticket.074"), ephemeral=True)
            return

        self.save_config()

        # log the action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="ticket_panel_style",
                target="Panel Style",
                details=t(L, "ticket.161") + ", ".join(changes)
            )
        except:
            pass

        confirmation_msg = t(L, "ticket.014") + "\n".join(changes)
        await interaction.response.send_message(confirmation_msg, ephemeral=True)


    @app_commands.command(name="ticket-panel-preview", description="Preview the current main panel style")
    async def ticket_panel_preview(self, interaction: discord.Interaction):
        """Preview the current main panel style."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        # config du style custom
        panel_style = self.config.get("panel_style", {})

        # create the information embed
        info_embed = discord.Embed(
            title=t(L, "ticket.026"),
            color=panel_style.get('color', 0x0099ff)
        )

        yes_set = t(L, "ticket.003")
        no_set = t(L, "ticket.004")

        # affiche les configs en texte
        info_embed.add_field(
            name=t(L, "ticket.027"),
            value=f"`{panel_style.get('title', t(L, "ticket.162"))}`",
            inline=False
        )
        info_embed.add_field(
            name=t(L, "ticket.028"),
            value=t(L, "ticket.078") if panel_style.get("description") else t(L, "ticket.079"),
            inline=True
        )
        info_embed.add_field(
            name=t(L, "role_management.003"),
            value=f"#{hex(panel_style.get('color', 0x2F3136))[2:].upper()}" if panel_style.get('color') else t(L, "ticket.080"),
            inline=True
        )
        info_embed.add_field(
            name=t(L, "ticket.029"),
            value=yes_set if panel_style.get("banner_url") else no_set,
            inline=True
        )
        info_embed.add_field(
            name=t(L, "ticket.030"),
            value=yes_set if panel_style.get("thumbnail_url") else no_set,
            inline=True
        )

        # visual display of the banner and thumbnail
        if panel_style.get("banner_url"):
            info_embed.set_image(url=panel_style["banner_url"])
        if panel_style.get("thumbnail_url"):
            info_embed.set_thumbnail(url=panel_style["thumbnail_url"])

        await interaction.response.send_message(embed=info_embed, ephemeral=True)

    async def cleanup_invalid_tickets(self, guild):
        """Clean up tickets that no longer exist in the configuration."""
        tickets_to_remove = []

        for channel_id, ticket_info in self.config["tickets"].items():
            if not ticket_info.get("closed", False):
                channel = guild.get_channel(int(channel_id))
                if not channel:
                    tickets_to_remove.append(channel_id)
                    print(f"Ticket {ticket_info['number']} removed from config because the channel no longer exists")

        for channel_id in tickets_to_remove:
            del self.config["tickets"][channel_id]

        if tickets_to_remove:
            self.save_config()
            print(f"✅ Cleaned up {len(tickets_to_remove)} invalid tickets")

    async def has_open_ticket(self, guild, user_id: int):
        """Check whether a user has an open and valid ticket."""
        await self.cleanup_invalid_tickets(guild)

        for ticket_info in self.config["tickets"].values():
            if (ticket_info["user_id"] == user_id and
                not ticket_info.get("closed", False)):
                channel = guild.get_channel(ticket_info["channel_id"])
                if channel:
                    return True
        return False

    async def create_ticket(self, interaction: discord.Interaction, panel_id: str):
        """Create a new ticket."""
        L = get_language(interaction)
        try:
            # extrait le panel_id du custom_id
            if panel_id.startswith("ticket_create_"):
                panel_id = panel_id.replace("ticket_create_", "")

            # check whether the user already has an open ticket
            if await self.has_open_ticket(interaction.guild, interaction.user.id):
                await interaction.response.send_message(
                    t(L, "ticket.121"), ephemeral=True)
                return

            # incremente le compteur
            self.config["ticket_counter"] += 1
            ticket_number = str(self.config["ticket_counter"]).zfill(4)

            # get the panel info
            panel = self.config["panels"][panel_id]

            # assure que mention_roles existe (migration de l'ancien mention_role)
            if "mention_roles" not in panel:
                if "mention_role" in panel:
                    # migrate the old format
                    panel["mention_roles"] = [panel["mention_role"]]
                    del panel["mention_role"]
                    self.save_config()
                else:
                    panel["mention_roles"] = []

            # cree le nom du ticket
            channel_name = f"ticket-{panel['ticket_name']}-{ticket_number}"

            # create the channel
            category = None
            if self.config.get("ticket_category"):
                category = interaction.guild.get_channel(self.config["ticket_category"])

            overwrites = {
                interaction.guild.default_role: discord.PermissionOverwrite(read_messages=False),
                interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
                interaction.guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_channels=True)
            }

            # ajoute les perms pour les owners
            config = self.load_owner_config()
            owners = config.get("owners", []) + config.get("principal_owners", [])
            for owner_id in owners:
                owner = interaction.guild.get_member(owner_id)
                if owner:
                    overwrites[owner] = discord.PermissionOverwrite(read_messages=True, send_messages=True)

            # migrate the old staff_mention format
            if "staff_mention" in self.config and "staff_mentions" not in self.config:
                self.config["staff_mentions"] = [self.config["staff_mention"]] if self.config["staff_mention"] else []
                del self.config["staff_mention"]
                self.save_config()

            # gere les perms selon mention_roles
            if panel["mention_roles"]:
                # if mention_roles is configured, grant access ONLY to those roles (not global staff)
                for role_id in panel["mention_roles"]:
                    role = interaction.guild.get_role(role_id)
                    if role:
                        overwrites[role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
            else:
                # sinon, on utilise les roles staff globaux si configures
                if self.config.get("staff_mentions"):
                    for staff_role_id in self.config["staff_mentions"]:
                        staff_role = interaction.guild.get_role(staff_role_id)
                        if staff_role:
                            overwrites[staff_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)

            channel = await interaction.guild.create_text_channel(
                name=channel_name,
                category=category,
                overwrites=overwrites
            )

            # generate the creation timestamp (now)
            created_at = datetime.datetime.utcnow()

            # cree l'embed initial avec la customisation
            ticket_description = panel.get("description")
            if not ticket_description:
                ticket_description = t(L, "ticket.031", v0=interaction.user.display_name)
            embed = discord.Embed(
                title=t(L, "ticket.081", v0=interaction.user.display_name),
                description=ticket_description,
                color=0x2ecc71
            )

            # add the banner if configured
            if panel.get("banner_url"):
                embed.set_image(url=panel["banner_url"])

            # ajoute la thumbnail si configuree
            if panel.get("thumbnail_url"):
                embed.set_thumbnail(url=panel["thumbnail_url"])

            embed.add_field(
                name=t(L, "logs.040"),
                value=f"{panel['emoji']} {panel['name']}",
                inline=True
            )
            embed.add_field(
                name=t(L, "ticket.082"),
                value=t(L, "ticket.083"),
                inline=True
            )
            embed.add_field(
                name="ID",
                value=f"#{ticket_number}",
                inline=True
            )

            embed.set_footer(text=t(L, "ticket.084", v0=interaction.user.display_name))

            # mention the configured roles or the global staff
            mention_content = ""
            if panel["mention_roles"]:
                # mentionne tous les roles configures pour ce panel
                role_mentions = []
                for role_id in panel["mention_roles"]:
                    role = interaction.guild.get_role(role_id)
                    if role:
                        role_mentions.append(role.mention)
                if role_mentions:
                    mention_content = " ".join(role_mentions) + t(L, "ticket.122", v0=interaction.user.mention)
            elif self.config.get("staff_mentions"):
                # if no specific role, use the global staff roles
                role_mentions = []
                for staff_role_id in self.config["staff_mentions"]:
                    role = interaction.guild.get_role(staff_role_id)
                    if role:
                        role_mentions.append(role.mention)
                if role_mentions:
                    mention_content = " ".join(role_mentions) + t(L, "ticket.122", v0=interaction.user.mention)

            view = TicketCloseView(L)
            message = await channel.send(content=mention_content, embed=embed, view=view)

            # met a jour l'embed avec le vrai timestamp du message
            embed.set_field_at(1, name=t(L, "ticket.082"), value=f"<t:{int(message.created_at.timestamp())}:R>", inline=True)
            await message.edit(embed=embed)

            # save the ticket info with the message's real timestamp
            self.config["tickets"][str(channel.id)] = {
                "channel_id": channel.id,
                "message_id": message.id,
                "panel_id": panel_id,
                "number": ticket_number,
                "user_id": interaction.user.id,
                "created_at": str(message.created_at),
                "closed": False,
                "claimed_by": None
            }

            self.save_config()

            await interaction.response.send_message(
                t(L, "ticket.085", v0=channel.mention), ephemeral=True)

        except Exception as e:
            print(f"Error while creating the ticket: {e}")
            await interaction.response.send_message(
                t(L, "ticket.123"), ephemeral=True)

    @app_commands.command(name="close", description="Close the current ticket")
    async def close_ticket_command(self, interaction: discord.Interaction, reason: str = None):
        """Close the current ticket with an optional reason."""
        await self.close_ticket_with_reason(interaction, reason)


    async def close_ticket_with_reason(self, interaction: discord.Interaction, reason: str = None):
        """Close a ticket with an optional reason and archive its transcript."""
        L = get_language(interaction)
        channel_id = str(interaction.channel.id)
        if channel_id not in self.config["tickets"]:
            if interaction.response.is_done():
                await interaction.followup.send(
                    t(L, "ticket.017"), ephemeral=True)
            else:
                await interaction.response.send_message(
                    t(L, "ticket.017"), ephemeral=True)
            return

        ticket_info = self.config["tickets"][channel_id]
        if ticket_info["closed"]:
            if interaction.response.is_done():
                await interaction.followup.send(
                    t(L, "ticket.018"), ephemeral=True)
            else:
                await interaction.response.send_message(
                    t(L, "ticket.018"), ephemeral=True)
            return

        # check si le user peut fermer ce ticket
        if not await self.can_manage_ticket(interaction.user, ticket_info):
            denied = t(L, "ticket.015")
            if interaction.response.is_done():
                await interaction.followup.send(denied, ephemeral=True)
            else:
                await interaction.response.send_message(denied, ephemeral=True)
            return

        # mark the ticket as closed
        self.config["tickets"][channel_id]["closed"] = True
        self.save_config()

        # cree le transcript si un salon est configure
        if self.config["transcripts_channel"]:
            transcript_channel = interaction.guild.get_channel(self.config["transcripts_channel"])
            if transcript_channel:
                messages = []
                async for message in interaction.channel.history(limit=None, oldest_first=True):
                    timestamp = message.created_at.strftime("%Y-%m-%d %H:%M:%S")
                    content = message.content if message.content else ""
                    for embed in message.embeds:
                        content += f"\n[Embed] {embed.title}: {embed.description}"
                    messages.append(f"[{timestamp}] {message.author.name}: {content}")

                transcript = "\n".join(messages)
                transcript_io = io.StringIO()
                transcript_io.write(transcript)
                transcript_io.seek(0)

                file = discord.File(
                    fp=transcript_io,
                    filename=f"transcript-{ticket_info['number']}.txt"
                )

                embed = discord.Embed(
                    title=t(L, "ticket.124", v0=ticket_info['number']),
                    color=0xe74c3c,
                    timestamp=datetime.datetime.utcnow()
                )
                embed.add_field(name=t(L, "ticket.125"), value=f"#{ticket_info['number']}")
                embed.add_field(name=t(L, "ticket.126"), value=f"<@{ticket_info['user_id']}>")
                embed.add_field(name=t(L, "ticket.127"), value=interaction.user.mention)
                if reason:
                    embed.add_field(name=t(L, "message_cleanup.010"), value=reason, inline=False)

                await transcript_channel.send(embed=embed, file=file)

        # delete the channel after 5 seconds
        if reason:
            reason_text = t(L, "ticket.016", v0=reason)
        else:
            reason_text = ""
        closing_msg = t(L, "ticket.005", v0=reason_text)
        if interaction.response.is_done():
            await interaction.followup.send(closing_msg)
        else:
            await interaction.response.send_message(closing_msg)
        await asyncio.sleep(5)
        await interaction.channel.delete()

    @app_commands.command(name="add", description="Add a user to the ticket")
    async def add_user(self, interaction: discord.Interaction, user: discord.Member):
        """Add a user to the current ticket."""
        L = get_language(interaction)
        channel_id = str(interaction.channel.id)
        if channel_id not in self.config["tickets"]:
            await interaction.response.send_message(
                t(L, "ticket.017"), ephemeral=True)
            return

        # check les perms
        ticket_info = self.config["tickets"][channel_id]
        if not await self.can_manage_ticket(interaction.user, ticket_info):
            await interaction.response.send_message(
                t(L, "ticket.086"), ephemeral=True)
            return

        # add the user
        await interaction.channel.set_permissions(user, read_messages=True, send_messages=True)
        await interaction.response.send_message(
            t(L, "ticket.032", v0=user.mention), ephemeral=True)

        # notifie le user par DM
        try:
            ticket_channel = interaction.channel
            guild_name = interaction.guild.name if interaction.guild else t(L, "ticket.033")
            await user.send(t(L, "ticket.087", v0=user.mention, v1=ticket_channel.mention, v2=guild_name))
        except Exception:
            pass  # ignore if the user has DMs closed

    @app_commands.command(name="remove", description="Remove a user from the ticket")
    async def remove_user(self, interaction: discord.Interaction, user: discord.Member):
        """Remove a user from the current ticket."""
        L = get_language(interaction)
        channel_id = str(interaction.channel.id)
        if channel_id not in self.config["tickets"]:
            await interaction.response.send_message(
                t(L, "ticket.017"), ephemeral=True)
            return

        # check les perms
        ticket_info = self.config["tickets"][channel_id]
        if not await self.can_manage_ticket(interaction.user, ticket_info):
            await interaction.response.send_message(
                t(L, "ticket.088"), ephemeral=True)
            return

        # prevent removing the ticket creator or an owner
        if user.id == ticket_info["user_id"] or await self.is_owner(user.id):
            await interaction.response.send_message(
                t(L, "ticket.089"), ephemeral=True)
            return

        # enleve le user
        await interaction.channel.set_permissions(user, overwrite=None)
        await interaction.response.send_message(
            t(L, "ticket.034", v0=user.mention), ephemeral=True)

    @app_commands.command(name="rename", description="Rename the ticket")
    async def rename_ticket(self, interaction: discord.Interaction, new_name: str):
        """Rename the current ticket."""
        L = get_language(interaction)
        channel_id = str(interaction.channel.id)
        if channel_id not in self.config["tickets"]:
            await interaction.response.send_message(
                t(L, "ticket.017"), ephemeral=True)
            return

        # check permissions
        ticket_info = self.config["tickets"][channel_id]
        if not await self.can_manage_ticket(interaction.user, ticket_info):
            await interaction.response.send_message(
                t(L, "ticket.090"), ephemeral=True)
            return

        # renomme le ticket
        await interaction.channel.edit(name=f"ticket-{ticket_info['number']}-{new_name}")
        await interaction.response.send_message(
            t(L, "ticket.035", v0=ticket_info['number'], v1=new_name), ephemeral=True)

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

    @app_commands.command(name="claim", description="Claim the ticket")
    async def claim_ticket(self, interaction: discord.Interaction):
        """Claim the ticket (staff assigns it to themselves)."""
        await self.claim_ticket_core(interaction)



    async def claim_ticket_core(self, interaction: discord.Interaction):
        """Shared claim logic used by both the command and the button."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            # check limited roles - ONLY users with limited roles can claim
            if not self.has_limited_role(interaction.user):
                denied = t(L, "ticket.036")
                if interaction.response.is_done():
                    await interaction.followup.send(denied, ephemeral=True)
                else:
                    await interaction.response.send_message(denied, ephemeral=True)
                return

        channel_id = str(interaction.channel.id)
        if channel_id not in self.config["tickets"]:
            msg = t(L, "ticket.017")
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
            return

        ticket_info = self.config["tickets"][channel_id]
        if ticket_info.get("claimed_by"):
            if ticket_info["claimed_by"] == interaction.user.id:
                msg = t(L, "ticket.037")
            else:
                claimer = interaction.guild.get_member(ticket_info["claimed_by"])
                who = claimer.mention if claimer else t(L, "ticket.091")
                msg = t(L, "ticket.038", v0=who)
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
            return

        # claim le ticket
        self.config["tickets"][channel_id]["claimed_by"] = interaction.user.id
        self.save_config()

        embed = discord.Embed(
            title=t(L, "ticket.039"),
            description=t(L, "ticket.040", v0=interaction.user.mention),
            color=0x2F3136
        )
        await interaction.channel.send(embed=embed)

        # private notification to the ticket creator
        try:
            ticket_creator = interaction.guild.get_member(ticket_info["user_id"])
            if ticket_creator:  # previent toujours le createur, meme s'il a claim
                dm_embed = discord.Embed(
                    title=t(L, "ticket.128"),
                    description=t(L, "ticket.129", v0=interaction.user.mention),
                    color=0x00ff00
                )
                dm_embed.add_field(
                    name=t(L, "ticket.130"),
                    value=t(L, "ticket.131", v0=interaction.guild.id, v1=interaction.channel.id),
                    inline=False
                )
                dm_embed.add_field(
                    name=t(L, "ticket.132"),
                    value=f"#{ticket_info['number']}",
                    inline=True
                )
                dm_embed.set_footer(text=t(L, "ticket.133", v0=interaction.guild.name))

                await ticket_creator.send(embed=dm_embed)
        except discord.Forbidden:
            # the user blocked DMs
            print(f"Unable to send a DM to the ticket creator (ID: {ticket_info['user_id']}) - DMs blocked")
        except Exception as e:
            print(f"Claim notification error: {e}")

        # notif privee pour la personne qui a claim le ticket
        try:
            if interaction.user.id != ticket_info["user_id"]:  # do not notify if it is the creator
                dm_embed_claimer = discord.Embed(
                    title=t(L, "ticket.134"),
                    description=t(L, "ticket.135", v0=ticket_info['number']),
                    color=0x00ff00
                )
                dm_embed_claimer.add_field(
                    name=t(L, "ticket.130"),
                    value=t(L, "ticket.131", v0=interaction.guild.id, v1=interaction.channel.id),
                    inline=False
                )
                dm_embed_claimer.add_field(
                    name=t(L, "ticket.136"),
                    value=f"<@{ticket_info['user_id']}>",
                    inline=True
                )
                dm_embed_claimer.set_footer(text=t(L, "ticket.133", v0=interaction.guild.name))

                await interaction.user.send(embed=dm_embed_claimer)
        except discord.Forbidden:
            # le user a bloque les DM
            print(f"Unable to send a DM to {interaction.user} - DMs blocked")
        except Exception as e:
            print(f"Claim notification error to user: {e}")

        msg = t(L, "ticket.006")
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)

    @app_commands.command(name="giveto", description="Give ticket management to another user")
    async def giveto_ticket(self, interaction: discord.Interaction, user: discord.Member):
        """Transfer ticket management to another user."""
        L = get_language(interaction)
        channel_id = str(interaction.channel.id)
        if channel_id not in self.config["tickets"]:
            await interaction.response.send_message(
                t(L, "ticket.017"), ephemeral=True)
            return

        ticket_info = self.config["tickets"][channel_id]

        # check whether the user has permissions (owner or user with limited role handling the ticket)
        is_owner = await self.is_owner(interaction.user.id)
        is_claimed_by_user = interaction.user.id == ticket_info.get("claimed_by")
        has_limited_role = self.has_limited_role(interaction.user)

        if not (is_owner or (has_limited_role and is_claimed_by_user)):
            await interaction.response.send_message(
                t(L, "ticket.092"), ephemeral=True)
            return

        # check les roles limites pour le user cible : il doit avoir un role limite ou etre owner
        target_is_owner = await self.is_owner(user.id)
        target_has_limited_role = self.has_limited_role(user)

        if not (target_is_owner or target_has_limited_role):
            await interaction.response.send_message(
                t(L, "ticket.093"), ephemeral=True)
            return

        # transfer management
        self.config["tickets"][channel_id]["claimed_by"] = user.id
        self.save_config()

        embed = discord.Embed(
            title=t(L, "ticket.041"),
            description=t(L, "ticket.042", v0=user.mention),
            color=0x2F3136
        )
        await interaction.channel.send(embed=embed)

        # notif privee pour le createur du ticket
        try:
            ticket_creator = interaction.guild.get_member(ticket_info["user_id"])
            if ticket_creator:  # always notify the ticket creator
                dm_embed = discord.Embed(
                    title=t(L, "ticket.137"),
                    description=t(L, "ticket.138", v0=user.mention),
                    color=0x3498db
                )
                dm_embed.add_field(
                    name=t(L, "ticket.130"),
                    value=t(L, "ticket.131", v0=interaction.guild.id, v1=interaction.channel.id),
                    inline=False
                )
                dm_embed.add_field(
                    name=t(L, "ticket.132"),
                    value=f"#{ticket_info['number']}",
                    inline=True
                )
                dm_embed.add_field(
                    name=t(L, "ticket.139"),
                    value=interaction.user.mention,
                    inline=True
                )
                dm_embed.set_footer(text=t(L, "ticket.133", v0=interaction.guild.name))

                await ticket_creator.send(embed=dm_embed)
        except discord.Forbidden:
            # le user a bloque les DM
            pass
        except Exception as e:
            print(f"Giveto notification error to creator: {e}")

        # notification to the person receiving the ticket
        try:
            if user.id != ticket_info["user_id"]:  # si c'est pas le createur du ticket
                user_dm_embed = discord.Embed(
                    title=t(L, "ticket.140"),
                    description=t(L, "ticket.141", v0=ticket_info['number']),
                    color=0x00ff00
                )
                user_dm_embed.add_field(
                    name=t(L, "ticket.130"),
                    value=t(L, "ticket.131", v0=interaction.guild.id, v1=interaction.channel.id),
                    inline=False
                )
                user_dm_embed.add_field(
                    name=t(L, "ticket.136"),
                    value=f"<@{ticket_info['user_id']}>",
                    inline=True
                )
                user_dm_embed.add_field(
                    name=t(L, "ticket.139"),
                    value=interaction.user.mention,
                    inline=True
                )
                user_dm_embed.set_footer(text=t(L, "ticket.133", v0=interaction.guild.name))

                await user.send(embed=user_dm_embed)
        except discord.Forbidden:
            # the user blocked DMs
            pass
        except Exception as e:
            print(f"Error while sending the giveto notification to the user: {e}")

        await interaction.response.send_message(
            t(L, "ticket.043", v0=user.mention),
            ephemeral=True)

    @app_commands.command(name="alert", description="Send an alert in the ticket")
    @app_commands.describe(
        mode="Choose the alert type",
        role="Role to mention (if mode = ping_role)"
    )
    @app_commands.choices(mode=[
        app_commands.Choice(name="💬 Ping a role in the ticket", value="ping_role"),
        app_commands.Choice(name="📧 DM the ticket creator", value="dm_creator")
    ])
    async def alert_ticket(self, interaction: discord.Interaction, mode: app_commands.Choice[str], role: discord.Role = None):
        """Send an alert in the ticket (role ping or creator DM)."""
        L = get_language(interaction)
        channel_id = str(interaction.channel.id)
        if channel_id not in self.config["tickets"]:
            await interaction.response.send_message(
                t(L, "ticket.017"), ephemeral=True)
            return

        # migre l'ancien format
        if "staff_mention" in self.config and "staff_mentions" not in self.config:
            self.config["staff_mentions"] = [self.config["staff_mention"]] if self.config["staff_mention"] else []
            del self.config["staff_mention"]
            self.save_config()

        ticket_info = self.config["tickets"][channel_id]

        if not await self.can_manage_ticket(interaction.user, ticket_info):
            await interaction.response.send_message(
                t(L, "ticket.094"), ephemeral=True)
            return

        creator_id = ticket_info.get("user_id")
        allowed_role_ids = self.get_ticket_staff_role_ids(ticket_info)

        if mode.value == "dm_creator":
            # mode DM au createur
            if not creator_id:
                await interaction.response.send_message(
                    t(L, "ticket.142"), ephemeral=True)
                return

            creator = interaction.guild.get_member(int(creator_id))
            if not creator:
                await interaction.response.send_message(
                    t(L, "ticket.143"), ephemeral=True)
                return

            try:
                dm_embed = discord.Embed(
                    title=t(L, "ticket.144"),
                    description=t(L, "ticket.145", v0=interaction.user.mention, v1=interaction.channel.mention, v2=interaction.guild.name),
                    color=0xff9900,
                    timestamp=discord.utils.utcnow()
                )
                dm_embed.set_footer(text=t(L, "ticket.146", v0=creator.id), icon_url=creator.display_avatar.url)

                await creator.send(embed=dm_embed)

                # confirmation dans le ticket
                confirm_embed = discord.Embed(
                    title=t(L, "ticket.147"),
                    description=t(L, "ticket.148", v0=interaction.user.mention, v1=creator.mention),
                    color=0x00ff00
                )
                await interaction.channel.send(embed=confirm_embed)
                await interaction.response.send_message(
                    t(L, "ticket.149"), ephemeral=True)

            except discord.Forbidden:
                await interaction.response.send_message(
                    t(L, "ticket.163"), ephemeral=True)
            except Exception as e:
                await interaction.response.send_message(
                    t(L, "ticket.164", v0=e), ephemeral=True)

        elif mode.value == "ping_role":
            # role ping mode (legacy behavior)
            if role:
                # si un role precis est donne
                mention_content = role.mention
            elif allowed_role_ids:
                # otherwise, use staff roles configured for this ticket (or global fallback)
                role_mentions = []
                for staff_role_id in allowed_role_ids:
                    staff_role = interaction.guild.get_role(staff_role_id)
                    if staff_role:
                        role_mentions.append(staff_role.mention)
                if role_mentions:
                    mention_content = " ".join(role_mentions)
                else:
                    await interaction.response.send_message(
                        t(L, "ticket.176"), ephemeral=True)
                    return
            else:
                await interaction.response.send_message(
                    t(L, "ticket.167"),
                    ephemeral=True)
                return

            embed = discord.Embed(
                title=t(L, "ticket.150"),
                description=t(L, "ticket.151", v0=interaction.user.mention),
                color=0x2F3136
            )
            await interaction.channel.send(
                content=mention_content,
                embed=embed,
                allowed_mentions=discord.AllowedMentions(roles=True, users=False, everyone=False)
            )
            await interaction.response.send_message(t(L, "ticket.152"), ephemeral=True)


    @app_commands.command(name="config", description="Configure the ticket system")
    async def config(self, interaction: discord.Interaction):
        """Configure the ticket system."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "ticket.095"), ephemeral=True)
            return

        embed = discord.Embed(
            title=t(L, "ticket.044"),
            description=t(L, "ticket.045"),
            color=0x2F3136
        )

        embed.add_field(
            name=t(L, "ticket.046"),
            value=t(L, "ticket.047"),
            inline=False
        )

        embed.add_field(
            name=t(L, "ticket.048"),
            value=t(L, "ticket.049"),
            inline=False
        )

        embed.add_field(
            name=t(L, "ticket.050"),
            value=t(L, "ticket.051"),
            inline=False
        )

        # migre l'ancien format
        if "staff_mention" in self.config and "staff_mentions" not in self.config:
            self.config["staff_mentions"] = [self.config["staff_mention"]] if self.config["staff_mention"] else []
            del self.config["staff_mention"]
            self.save_config()

        # display the current configurations
        if self.config.get("transcripts_channel"):
            channel = interaction.guild.get_channel(self.config["transcripts_channel"])
            if channel:
                embed.add_field(name=t(L, "ticket.153"),
                                value=channel.mention, inline=False)

        if self.config.get("staff_mentions"):
            role_mentions = []
            for staff_role_id in self.config["staff_mentions"]:
                role = interaction.guild.get_role(staff_role_id)
                if role:
                    role_mentions.append(role.mention)
            if role_mentions:
                embed.add_field(
                    name=t(L, "ticket.154", v0=len(role_mentions)),
                    value="\n".join(role_mentions), inline=False)

        if self.config.get("ticket_category"):
            category = interaction.guild.get_channel(self.config["ticket_category"])
            if category:
                embed.add_field(name=t(L, "ticket.155"), value=category.name, inline=False)

        class ConfigView(discord.ui.View):
            def __init__(self, cog):
                super().__init__(timeout=None)
                self.cog = cog

            @discord.ui.button(label=t(L, "ticket.046"), style=discord.ButtonStyle.blurple, custom_id="set_transcript")
            async def set_transcript(self, interaction: discord.Interaction, button: discord.ui.Button):
                class TranscriptModal(discord.ui.Modal, title=t(L, "ticket.096")):
                    def __init__(self, cog):
                        super().__init__()
                        self.cog = cog
                        self.channel_id = discord.ui.TextInput(
                            label=t(L, "records_system.017"),
                            placeholder=t(L, "ticket.168"),
                            required=True
                        )
                        self.add_item(self.channel_id)

                    async def on_submit(self, interaction: discord.Interaction):
                        try:
                            channel_id = int(self.channel_id.value)
                            channel = interaction.guild.get_channel(channel_id)

                            if not channel:
                                await interaction.response.send_message(
                                    t(L, "records_system.047"), ephemeral=True)
                                return

                            self.cog.config["transcripts_channel"] = channel_id
                            self.cog.save_config()
                            await interaction.response.send_message(
                                t(L, "ticket.177", v0=channel.mention), ephemeral=True)
                        except ValueError:
                            await interaction.response.send_message(
                                t(L, "ticket.180"), ephemeral=True)
                        except Exception as e:
                            print(f"Error while configuring the channel: {e}")
                            await interaction.response.send_message(
                                t(L, "ticket.175"), ephemeral=True)

                try:
                    await interaction.response.send_modal(TranscriptModal(cog=self.cog))
                except Exception as e:
                    print(f"Error while showing the modal: {e}")

            @discord.ui.button(label=t(L, "ticket.098"), style=discord.ButtonStyle.green, custom_id="add_staff")
            async def add_staff(self, interaction: discord.Interaction, button: discord.ui.Button):
                class AddStaffModal(discord.ui.Modal, title=t(L, "ticket.097")):
                    def __init__(self, cog):
                        super().__init__()
                        self.cog = cog
                        self.role_id = discord.ui.TextInput(
                            label=t(L, "ticket.169"),
                            placeholder=t(L, "ticket.170"),
                            required=True
                        )
                        self.add_item(self.role_id)

                    async def on_submit(self, interaction: discord.Interaction):
                        try:
                            # migre l'ancien format
                            if "staff_mention" in self.cog.config and "staff_mentions" not in self.cog.config:
                                self.cog.config["staff_mentions"] = [self.cog.config["staff_mention"]] if self.cog.config["staff_mention"] else []
                                del self.cog.config["staff_mention"]

                            if "staff_mentions" not in self.cog.config:
                                self.cog.config["staff_mentions"] = []

                            role_id = int(self.role_id.value)
                            role = interaction.guild.get_role(role_id)

                            if not role:
                                await interaction.response.send_message(
                                    t(L, "records_system.051"), ephemeral=True)
                                return

                            if role_id in self.cog.config["staff_mentions"]:
                                await interaction.response.send_message(
                                    t(L, "ticket.181", v0=role.mention), ephemeral=True)
                                return

                            self.cog.config["staff_mentions"].append(role_id)
                            self.cog.save_config()

                            # display the updated list
                            role_list = []
                            for staff_role_id in self.cog.config["staff_mentions"]:
                                staff_role = interaction.guild.get_role(staff_role_id)
                                if staff_role:
                                    role_list.append(staff_role.mention)

                            await interaction.response.send_message(
                                t(L, "ticket.178", v0=role.mention, v1=len(self.cog.config['staff_mentions']), v2='\n'.join(role_list)),
                                ephemeral=True
                            )
                        except ValueError:
                            await interaction.response.send_message(
                                t(L, "role_embed_system.056"), ephemeral=True)
                        except Exception as e:
                            print(f"Error while adding the role: {e}")
                            await interaction.response.send_message(
                                t(L, "ticket.175"), ephemeral=True)

                try:
                    await interaction.response.send_modal(AddStaffModal(cog=self.cog))
                except Exception as e:
                    print(f"Error while showing the modal: {e}")

            @discord.ui.button(label=t(L, "ticket.100"), style=discord.ButtonStyle.red, custom_id="remove_staff")
            async def remove_staff(self, interaction: discord.Interaction, button: discord.ui.Button):
                class RemoveStaffModal(discord.ui.Modal, title=t(L, "ticket.099")):
                    def __init__(self, cog):
                        super().__init__()
                        self.cog = cog
                        self.role_id = discord.ui.TextInput(
                            label=t(L, "ticket.171"),
                            placeholder=t(L, "ticket.172"),
                            required=True
                        )
                        self.add_item(self.role_id)

                    async def on_submit(self, interaction: discord.Interaction):
                        try:
                            # migre l'ancien format
                            if "staff_mention" in self.cog.config and "staff_mentions" not in self.cog.config:
                                self.cog.config["staff_mentions"] = [self.cog.config["staff_mention"]] if self.cog.config["staff_mention"] else []
                                del self.cog.config["staff_mention"]

                            if "staff_mentions" not in self.cog.config:
                                self.cog.config["staff_mentions"] = []

                            role_id = int(self.role_id.value)
                            role = interaction.guild.get_role(role_id)

                            if not role:
                                await interaction.response.send_message(
                                    t(L, "records_system.051"), ephemeral=True)
                                return

                            if role_id not in self.cog.config["staff_mentions"]:
                                await interaction.response.send_message(
                                    t(L, "ticket.182", v0=role.mention), ephemeral=True)
                                return

                            self.cog.config["staff_mentions"].remove(role_id)
                            self.cog.save_config()

                            # display the updated list
                            if self.cog.config["staff_mentions"]:
                                role_list = []
                                for staff_role_id in self.cog.config["staff_mentions"]:
                                    staff_role = interaction.guild.get_role(staff_role_id)
                                    if staff_role:
                                        role_list.append(staff_role.mention)
                                await interaction.response.send_message(
                                    t(L, "ticket.183", v0=role.mention, v1=len(self.cog.config['staff_mentions']), v2='\n'.join(role_list)),
                                    ephemeral=True
                                )
                            else:
                                await interaction.response.send_message(
                                    t(L, "ticket.184", v0=role.mention),
                                    ephemeral=True
                                )
                        except ValueError:
                            await interaction.response.send_message(
                                t(L, "role_embed_system.056"), ephemeral=True)
                        except Exception as e:
                            print(f"Error while removing the role: {e}")
                            await interaction.response.send_message(
                                t(L, "ticket.175"), ephemeral=True)

                try:
                    await interaction.response.send_modal(RemoveStaffModal(cog=self.cog))
                except Exception as e:
                    print(f"Error while showing the modal: {e}")

            @discord.ui.button(label=t(L, "ticket.050"), style=discord.ButtonStyle.blurple, custom_id="set_category")
            async def set_category(self, interaction: discord.Interaction, button: discord.ui.Button):
                class CategoryModal(discord.ui.Modal, title=t(L, "ticket.101")):
                    def __init__(self, cog):
                        super().__init__()
                        self.cog = cog
                        self.category_id = discord.ui.TextInput(
                            label=t(L, "ticket.173"),
                            placeholder=t(L, "ticket.174"),
                            required=True
                        )
                        self.add_item(self.category_id)

                    async def on_submit(self, interaction: discord.Interaction):
                        try:
                            category_id = int(self.category_id.value)
                            category = interaction.guild.get_channel(category_id)

                            if not category or not isinstance(category, discord.CategoryChannel):
                                await interaction.response.send_message(
                                    t(L, "ticket.185"), ephemeral=True)
                                return

                            self.cog.config["ticket_category"] = category_id
                            self.cog.save_config()
                            await interaction.response.send_message(
                                t(L, "ticket.179", v0=category.name), ephemeral=True)
                        except ValueError:
                            await interaction.response.send_message(
                                t(L, "ticket.186"), ephemeral=True)
                        except Exception as e:
                            print(f"Error while configuring the category: {e}")
                            await interaction.response.send_message(
                                t(L, "ticket.175"), ephemeral=True)

                try:
                    await interaction.response.send_modal(CategoryModal(cog=self.cog))
                except Exception as e:
                    print(f"Error while showing the modal: {e}")

            @discord.ui.button(emoji="👀", style=discord.ButtonStyle.secondary, custom_id="show_config")
            async def show_config(self, interaction: discord.Interaction, button: discord.ui.Button):
                try:
                    await self.cog.show_current_config(interaction)
                except Exception as e:
                    print(f"Error while showing the configuration: {e}")
                    await interaction.response.send_message(
                        t(L, "ticket.175"), ephemeral=True)

            @discord.ui.button(label="❌", style=discord.ButtonStyle.red, custom_id="close_config")
            async def close_config(self, interaction: discord.Interaction, button: discord.ui.Button):
                try:
                    await interaction.message.delete()
                    await interaction.response.send_message(
                        t(L, "ticket.165"), ephemeral=True)
                except Exception as e:
                    print(f"Error while closing the configuration: {e}")

        try:
            view = ConfigView(self)
            await interaction.response.send_message(embed=embed, view=view)
        except Exception as e:
            print(f"Error while showing the configuration menu: {e}")
            await interaction.response.send_message(
                t(L, "ticket.156"), ephemeral=True)

    async def show_current_config(self, interaction: discord.Interaction):
        """Show the current configuration."""
        L = get_language(interaction)
        try:
            embed = discord.Embed(
                title=t(L, "ticket.187"),
                description=t(L, "ticket.102"),
                color=0x2F3136
            )

            # salon des transcripts
            if self.config["transcripts_channel"]:
                transcript_channel = interaction.guild.get_channel(self.config["transcripts_channel"])
                channel_value = (f"{transcript_channel.mention} ✅" if transcript_channel
                                 else t(L, "ticket.103"))
            else:
                channel_value = t(L, "tempvc.003")

            embed.add_field(
                name=t(L, "ticket.104"),
                value=channel_value,
                inline=False
            )

            # staff mentions - migrate the old format
            if "staff_mention" in self.config and "staff_mentions" not in self.config:
                self.config["staff_mentions"] = [self.config["staff_mention"]] if self.config["staff_mention"] else []
                del self.config["staff_mention"]
                self.save_config()

            # mentions staff
            if self.config.get("staff_mentions"):
                role_mentions = []
                for staff_role_id in self.config["staff_mentions"]:
                    staff_role = interaction.guild.get_role(staff_role_id)
                    if staff_role:
                        role_mentions.append(f"🔔 {staff_role.mention}")
                role_value = "\n".join(role_mentions) if role_mentions else t(L, "ticket.105")
            else:
                role_value = t(L, "tempvc.003")

            embed.add_field(
                name=t(L, "ticket.106", v0=len(self.config.get('staff_mentions', []))),
                value=role_value,
                inline=False
            )

            # ticket category
            if self.config.get("ticket_category"):
                ticket_category = interaction.guild.get_channel(self.config["ticket_category"])
                category_value = (f"📁 | {ticket_category.name}" if ticket_category
                                  else t(L, "ticket.107"))
            else:
                category_value = t(L, "tempvc.003")

            embed.add_field(
                name=t(L, "ticket.108"),
                value=category_value,
                inline=False
            )

            await interaction.response.send_message(embed=embed, ephemeral=True)

        except Exception as e:
            print(f"Error while preparing the configuration: {e}")
            await interaction.response.send_message(
                t(L, "ticket.157"), ephemeral=True)


    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        """Handle button interactions."""
        if not interaction.type == discord.InteractionType.component:
            return

        try:
            custom_id = interaction.data["custom_id"]

            # gestion des tickets
            if custom_id.startswith("ticket_create_"):
                await self.create_ticket(interaction, custom_id)
                return

            # ticket close handling
            if custom_id == "close_ticket":
                await self.handle_close_ticket(interaction)
                return

            # gestion du claim
            if custom_id == "claim_ticket_button":
                await self.handle_claim_ticket_button(interaction)
                return

            # ticket reopen handling
            if custom_id == "reopen_ticket":
                await self.handle_reopen_ticket(interaction)
                return

            # gestion du delete
            if custom_id == "delete_ticket":
                await self.handle_delete_ticket(interaction)
                return

        except Exception as e:
            print(f"Error while handling the interaction: {e}")

    async def handle_close_ticket(self, interaction: discord.Interaction):
        """Handle ticket closing via the button with optional reason."""
        L = get_language(interaction)
        channel_id = str(interaction.channel.id)

        not_ticket = t(L, "ticket.007")
        if channel_id not in self.config["tickets"]:
            try:
                await interaction.response.send_message(not_ticket, ephemeral=True)
            except:
                await interaction.followup.send(not_ticket, ephemeral=True)
            return

        ticket_info = self.config["tickets"][channel_id]
        if ticket_info["closed"]:
            closed_msg = t(L, "ticket.018")
            try:
                await interaction.response.send_message(closed_msg, ephemeral=True)
            except:
                await interaction.followup.send(closed_msg, ephemeral=True)
            return

        # check whether the user can close the ticket
        if not await self.can_manage_ticket(interaction.user, ticket_info):
            denied = t(L, "ticket.015")
            try:
                await interaction.response.send_message(denied, ephemeral=True)
            except:
                await interaction.followup.send(denied, ephemeral=True)
            return

        cog = self
        author_id = interaction.user.id
        only_author = t(L, "ticket.008")

        class CloseReasonModal(discord.ui.Modal, title=t(L, "ticket.019")):
            def __init__(self):
                super().__init__()
                self.reason = discord.ui.TextInput(
                    label=t(L, "message_cleanup.010"),
                    placeholder=t(L, "ticket.158"),
                    required=True,
                    max_length=300
                )
                self.add_item(self.reason)

            async def on_submit(self, modal_interaction: discord.Interaction):
                if modal_interaction.user.id != author_id:
                    await modal_interaction.response.send_message(only_author, ephemeral=True)
                    return
                await cog.close_ticket_with_reason(modal_interaction, str(self.reason))

        class CloseChoiceView(discord.ui.View):
            def __init__(self):
                super().__init__(timeout=120)

            @discord.ui.button(label=t(L, "ticket.109"), emoji="🔒", style=discord.ButtonStyle.red)
            async def close_now(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                if btn_interaction.user.id != author_id:
                    await btn_interaction.response.send_message(only_author, ephemeral=True)
                    return
                await cog.close_ticket_with_reason(btn_interaction)

            @discord.ui.button(label=t(L, "message_cleanup.010"), emoji="📝", style=discord.ButtonStyle.blurple)
            async def close_with_reason(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                if btn_interaction.user.id != author_id:
                    await btn_interaction.response.send_message(only_author, ephemeral=True)
                    return
                await btn_interaction.response.send_modal(CloseReasonModal())

        await interaction.response.send_message(
            t(L, "ticket.052"),
            view=CloseChoiceView(),
            ephemeral=True
        )

    async def handle_claim_ticket_button(self, interaction: discord.Interaction):
        """Handle ticket claiming via the claim button."""
        await self.claim_ticket_core(interaction)

    async def handle_reopen_ticket(self, interaction: discord.Interaction):
        """Handle ticket reopening via the button."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "ticket.110"), ephemeral=True)
            return

        channel_id = str(interaction.channel.id)
        if channel_id not in self.config["tickets"]:
            await interaction.response.send_message(
                t(L, "ticket.007"), ephemeral=True)
            return

        ticket_info = self.config["tickets"][channel_id]
        if not ticket_info.get("closed", False):
            await interaction.response.send_message(
                t(L, "ticket.111"), ephemeral=True)
            return

        # reouvre le ticket
        self.config["tickets"][channel_id]["closed"] = False
        self.config["tickets"][channel_id]["reopened_at"] = str(datetime.datetime.utcnow())
        self.save_config()

        embed = discord.Embed(
            title=t(L, "ticket.053"),
            description=t(L, "ticket.054", v0=interaction.user.mention),
            color=0x2ecc71
        )
        await interaction.channel.send(embed=embed)

        # restore the close button
        view = TicketCloseView(L)
        await interaction.channel.send(t(L, "ticket.055"), view=view)

        await interaction.response.send_message(
            t(L, "ticket.056"), ephemeral=True)

    async def handle_delete_ticket(self, interaction: discord.Interaction):
        """Handle ticket deletion via the button."""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "ticket.112"), ephemeral=True)
            return

        await interaction.response.send_message(
            t(L, "ticket.057"))
        await asyncio.sleep(3)
        await interaction.channel.delete()

async def setup(bot):
    await bot.add_cog(Ticket(bot))

