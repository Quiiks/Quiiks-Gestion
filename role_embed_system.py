import discord
from discord.ext import commands
from discord import app_commands
from discord.ui import View, Button, Modal, TextInput
import json
import os
from typing import Optional

from i18n import get_language, t, translate_view_labels
from config import MAIN_OWNER_ID


async def _toggle_role(interaction: discord.Interaction, role_id: int):
    """Give or remove a role when a role button is clicked"""
    L = get_language(interaction)
    role = interaction.guild.get_role(role_id)

    if not role:
        await interaction.response.send_message(
            t(L, "role_embed_system.003"), ephemeral=True)
        return

    member = interaction.user

    try:
        if role in member.roles:
            await member.remove_roles(role)
            await interaction.response.send_message(
                t(L, "role_embed_system.036", v0=role.name), ephemeral=True)
        else:
            await member.add_roles(role)
            await interaction.response.send_message(
                t(L, "role_embed_system.037", v0=role.name), ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message(
            t(L, "role_embed_system.038"), ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(t(L, "role.008", v0=e), ephemeral=True)


class RoleButton(discord.ui.Button):
    def __init__(self, role_id: int, emoji: str, label: str):
        super().__init__(
            style=discord.ButtonStyle.secondary,
            label=label,
            emoji=emoji,
            custom_id=f"role_{role_id}"
        )
        self.role_id = role_id

    async def callback(self, interaction: discord.Interaction):
        """Handle role assignment/removal"""
        await _toggle_role(interaction, self.role_id)


class RoleEmbedView(View):
    def __init__(self, roles_data: list):
        super().__init__(timeout=None)

        # add buttons for each role
        for role_info in roles_data:
            button = RoleButton(
                role_id=role_info["role_id"],
                emoji=role_info.get("emoji", "🎭"),
                label=role_info["label"]
            )
            self.add_item(button)


class CreateEmbedModal(Modal):
    def __init__(self, cog, lang="en"):
        super().__init__(title=t(lang, "role_embed_system.004"))
        self.cog = cog
        self.lang = lang
        L = lang

        self.embed_id = TextInput(
            label=t(L, "role_embed_system.005"),
            placeholder=t(L, "role_embed_system.006"),
            required=True,
            max_length=50
        )

        self.titre = TextInput(
            label=t(L, "role_embed_system.007"),
            placeholder=t(L, "role_embed_system.008"),
            required=True,
            max_length=256
        )

        self.thumbnail_url = TextInput(
            label=t(L, "role_embed_system.009"),
            placeholder="https://...",
            required=True,
            style=discord.TextStyle.short
        )

        self.couleur = TextInput(
            label=t(L, "role_embed_system.010"),
            placeholder="#FF5733",
            required=False,
            default="#2b2d31",
            max_length=7
        )

        self.description = TextInput(
            label=t(L, "role_embed_system.011"),
            placeholder=t(L, "role_embed_system.012"),
            required=False,
            style=discord.TextStyle.paragraph,
            max_length=1024
        )

        self.add_item(self.embed_id)
        self.add_item(self.titre)
        self.add_item(self.thumbnail_url)
        self.add_item(self.couleur)
        self.add_item(self.description)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()
        guild_id = str(interaction.guild.id)

        if guild_id not in config:
            config[guild_id] = {}

        embed_id = self.embed_id.value.strip()

        if embed_id in config[guild_id]:
            await interaction.response.send_message(
                t(L, "role_embed_system.039", v0=embed_id), ephemeral=True)
            return

        # convertit la couleur
        try:
            color_hex = self.couleur.value.strip().replace("#", "")
            color_int = int(color_hex, 16)
        except:
            color_int = 0x2b2d31

        # create the config
        config[guild_id][embed_id] = {
            "titre": self.titre.value.strip(),
            "description": self.description.value.strip() if self.description.value else "",
            "thumbnail_url": self.thumbnail_url.value.strip(),
            "couleur": color_int,
            "roles": []
        }

        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "role_embed_system.013"),
            description=t(L, "role_embed_system.014", v0=embed_id, v1=self.titre.value),
            color=color_int
        )
        embed.set_thumbnail(url=self.thumbnail_url.value.strip())

        view = EmbedManagementView(self.cog, embed_id, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


class AddRoleModal(Modal):
    def __init__(self, cog, embed_id: str, lang="en"):
        super().__init__(title=t(lang, "role_embed_system.015"))
        self.cog = cog
        self.embed_id = embed_id
        self.lang = lang
        L = lang

        self.role_id = TextInput(
            label=t(L, "role_embed_system.016"),
            placeholder=t(L, "role_embed_system.017"),
            required=True,
            max_length=20
        )

        self.label = TextInput(
            label=t(L, "role_embed_system.018"),
            placeholder=t(L, "role_embed_system.019"),
            required=True,
            max_length=80
        )

        self.emoji = TextInput(
            label=t(L, "role_embed_system.020"),
            placeholder="Ex: 👩, 👨, ⚧️",
            required=False,
            default="🎭",
            max_length=10
        )

        self.add_item(self.role_id)
        self.add_item(self.label)
        self.add_item(self.emoji)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()
        guild_id = str(interaction.guild.id)

        try:
            role_id = int(self.role_id.value.strip())
            role = interaction.guild.get_role(role_id)

            if not role:
                await interaction.response.send_message(
                    t(L, "role_embed_system.055"), ephemeral=True)
                return

            # check si deja ajoute
            for role_info in config[guild_id][self.embed_id]["roles"]:
                if role_info["role_id"] == role_id:
                    await interaction.response.send_message(
                        t(L, "role_embed_system.062", v0=role.mention), ephemeral=True)
                    return

            # add the role
            config[guild_id][self.embed_id]["roles"].append({
                "role_id": role_id,
                "label": self.label.value.strip(),
                "emoji": self.emoji.value.strip() or "🎭"
            })

            self.cog.save_config(config)
            total = len(config[guild_id][self.embed_id]['roles'])

            embed = discord.Embed(
                title=t(L, "role_embed_system.040"),
                description=t(L, "role_embed_system.041", v0=role.mention, v1=self.label.value, v2=self.emoji.value or '🎭', v3=total),
                color=config[guild_id][self.embed_id]["couleur"]
            )

            view = EmbedManagementView(self.cog, self.embed_id, L)
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

        except ValueError:
            await interaction.response.send_message(
                t(L, "role_embed_system.056"), ephemeral=True)


class MainManagementView(View):
    def __init__(self, cog, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.lang = lang
        translate_view_labels(self, lang, {
            "➕ Create Embed": "role_embed_system.063",
            "✏️ Manage Embed": "role_embed_system.064",
            "📋 List Embeds": "role_embed_system.065",
        })

    @discord.ui.button(label="➕ Create Embed", style=discord.ButtonStyle.green, row=0)
    async def create_embed(self, interaction: discord.Interaction, button: Button):
        modal = CreateEmbedModal(self.cog, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="✏️ Manage Embed", style=discord.ButtonStyle.blurple, row=0)
    async def manage_embed(self, interaction: discord.Interaction, button: Button):
        L = self.lang
        config = self.cog.load_config()
        guild_id = str(interaction.guild.id)

        if not config.get(guild_id):
            await interaction.response.send_message(
                t(L, "role_embed_system.042"), ephemeral=True)
            return

        # cree un select menu avec tous les embeds
        options = []
        for embed_id, embed_data in config[guild_id].items():
            options.append(discord.SelectOption(
                label=embed_data["titre"],
                value=embed_id,
                description=t(L, "role_embed_system.057", v0=embed_id, v1=len(embed_data['roles']))
            ))

        if not options:
            await interaction.response.send_message(
                t(L, "role_embed_system.042"), ephemeral=True)
            return

        select = discord.ui.Select(
            placeholder=t(L, "role_embed_system.021"),
            options=options[:25]  # max 25
        )

        async def select_callback(select_interaction: discord.Interaction):
            embed_id = select.values[0]
            view = EmbedManagementView(self.cog, embed_id, L)

            embed_data = config[guild_id][embed_id]
            embed = discord.Embed(
                title=t(L, "role_embed_system.043", v0=embed_data['titre']),
                description=t(L, "role_embed_system.044", v0=embed_id, v1=len(embed_data['roles'])),
                color=embed_data["couleur"]
            )
            embed.set_thumbnail(url=embed_data["thumbnail_url"])

            await select_interaction.response.send_message(embed=embed, view=view, ephemeral=True)

        select.callback = select_callback

        view = View(timeout=60)
        view.add_item(select)
        await interaction.response.send_message(t(L, "role_embed_system.022"), view=view, ephemeral=True)

    @discord.ui.button(label="📋 List Embeds", style=discord.ButtonStyle.secondary, row=1)
    async def list_embeds(self, interaction: discord.Interaction, button: Button):
        L = self.lang
        config = self.cog.load_config()
        guild_id = str(interaction.guild.id)

        embed = discord.Embed(
            title=t(L, "role_embed_system.023"),
            description=t(L, "role_embed_system.024"),
            color=0x2b2d31
        )

        if guild_id in config and config[guild_id]:
            for embed_id, embed_data in config[guild_id].items():
                roles_count = len(embed_data.get("roles", []))
                color_hex = hex(embed_data['couleur'])[2:].upper()
                embed.add_field(
                    name=f"🎭 {embed_data['titre']}",
                    value=t(L, "role_embed_system.058", v0=embed_id, v1=roles_count, v2=color_hex),
                    inline=True
                )
        else:
            embed.description = t(L, "role_embed_system.002")

        await interaction.response.send_message(embed=embed, ephemeral=True)


class EmbedManagementView(View):
    def __init__(self, cog, embed_id: str, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.embed_id = embed_id
        self.lang = lang
        translate_view_labels(self, lang, {
            "➕ Add Role": "role_embed_system.072",
            "➖ Remove Role": "role_embed_system.071",
            "➕ Add Role": "role_embed_system.066",
            "➖ Remove Role": "role_embed_system.067",
            "👁️ Preview": "role_embed_system.068",
            "📋 List Roles": "role_embed_system.069",
            "🗑️ Delete Embed": "role_embed_system.070",
        })

    @discord.ui.button(label="➕ Add Role", style=discord.ButtonStyle.green, row=0)
    async def add_role(self, interaction: discord.Interaction, button: Button):
        modal = AddRoleModal(self.cog, self.embed_id, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="➖ Remove Role", style=discord.ButtonStyle.red, row=0)
    async def remove_role(self, interaction: discord.Interaction, button: Button):
        L = self.lang
        config = self.cog.load_config()
        guild_id = str(interaction.guild.id)
        roles = config[guild_id][self.embed_id]["roles"]

        if not roles:
            await interaction.response.send_message(
                t(L, "role_embed_system.045"), ephemeral=True)
            return

        # cree un select menu
        options = []
        for role_info in roles[:25]:  # max 25 options
            role = interaction.guild.get_role(role_info["role_id"])
            if role:
                options.append(discord.SelectOption(
                    label=role_info["label"],
                    value=str(role_info["role_id"]),
                    emoji=role_info["emoji"],
                    description=t(L, "role_embed_system.060", v0=role.name)
                ))

        if not options:
            await interaction.response.send_message(
                t(L, "role_embed_system.046"), ephemeral=True)
            return

        select = discord.ui.Select(
            placeholder=t(L, "role_embed_system.025"),
            options=options
        )

        async def select_callback(select_interaction: discord.Interaction):
            role_id = int(select.values[0])

            # enleve le role
            config[guild_id][self.embed_id]["roles"] = [
                r for r in config[guild_id][self.embed_id]["roles"]
                if r["role_id"] != role_id
            ]
            self.cog.save_config(config)

            role = interaction.guild.get_role(role_id)
            role_text = role.mention if role else t(L, "role_embed_system.026")
            await select_interaction.response.send_message(
                t(L, "role_embed_system.047", v0=role_text), ephemeral=True)

        select.callback = select_callback

        view = View(timeout=60)
        view.add_item(select)
        await interaction.response.send_message(t(L, "role_embed_system.027"), view=view, ephemeral=True)

    @discord.ui.button(label="👁️ Preview", style=discord.ButtonStyle.blurple, row=1)
    async def preview(self, interaction: discord.Interaction, button: Button):
        L = self.lang
        config = self.cog.load_config()
        guild_id = str(interaction.guild.id)
        embed_data = config[guild_id][self.embed_id]

        # create the preview embed with underlined title
        embed = discord.Embed(
            title=f"__**{embed_data['titre']}**__",
            description=embed_data.get("description", ""),
            color=embed_data["couleur"]
        )

        if embed_data.get("thumbnail_url"):
            embed.set_thumbnail(url=embed_data["thumbnail_url"])

        no_role = t(L, "role_embed_system.001")
        # ajoute seulement les mentions de roles (sans titre ni emoji/label)
        if embed_data["roles"]:
            roles_mentions = []
            for role_info in embed_data["roles"]:
                role = interaction.guild.get_role(role_info["role_id"])
                if role:
                    roles_mentions.append(role.mention)
                else:
                    roles_mentions.append(t(L, "role_embed_system.059", v0=role_info['label']))

            # add directly into the description
            if embed.description:
                embed.description += "\n\n" + "\n".join(roles_mentions)
            else:
                embed.description = "\n".join(roles_mentions)
        else:
            if embed.description:
                embed.description += "\n\n" + no_role
            else:
                embed.description = no_role

        embed.set_footer(text=t(L, "role_embed_system.028", v0=self.embed_id))
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="📋 List Roles", style=discord.ButtonStyle.secondary, row=1)
    async def list_roles(self, interaction: discord.Interaction, button: Button):
        L = self.lang
        config = self.cog.load_config()
        guild_id = str(interaction.guild.id)
        embed_data = config[guild_id][self.embed_id]

        embed = discord.Embed(
            title=t(L, "role_embed_system.029", v0=embed_data['titre']),
            description=f"**ID:** `{self.embed_id}`",
            color=embed_data["couleur"]
        )

        if embed_data["roles"]:
            for i, role_info in enumerate(embed_data["roles"], 1):
                role = interaction.guild.get_role(role_info["role_id"])
                role_text = role.mention if role else t(L, "role_embed_system.048")
                embed.add_field(
                    name=f"{i}. {role_info['emoji']} {role_info['label']}",
                    value=t(L, "role_embed_system.060", v0=role_text),
                    inline=False
                )
        else:
            embed.description += "\n\n" + t(L, "role_embed_system.030")

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🗑️ Delete Embed", style=discord.ButtonStyle.danger, row=2)
    async def delete_embed(self, interaction: discord.Interaction, button: Button):
        L = self.lang
        config = self.cog.load_config()
        guild_id = str(interaction.guild.id)

        embed_data = config[guild_id][self.embed_id]
        del config[guild_id][self.embed_id]
        self.cog.save_config(config)

        await interaction.response.send_message(
            t(L, "role_embed_system.031", v0=embed_data['titre'], v1=self.embed_id),
            ephemeral=True
        )
        self.stop()


class RoleEmbedSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/role_embed_config.json"
        self.ensure_config_exists()

    def ensure_config_exists(self):
        """Create the configuration file if it doesn't exist"""
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(self.config_file):
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump({}, f)

    def load_config(self):
        """Load the configuration"""
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}

    def save_config(self, config):
        """Save the configuration"""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)

    async def is_owner(self, user_id: int):
        """Check if the user is a bot owner"""
        try:
            if user_id == MAIN_OWNER_ID:
                return True

            with open("data/bot_owners.json", "r") as f:
                data = json.load(f)
                return (user_id in data.get("principal_owners", []) or
                        user_id in data.get("owners", []))
        except:
            return False

    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        """Handle role button interactions after a restart"""
        if not interaction.type == discord.InteractionType.component:
            return

        try:
            custom_id = interaction.data.get("custom_id", "")

            # check si c'est un bouton de role
            if custom_id.startswith("role_"):
                role_id = int(custom_id.replace("role_", ""))
                await _toggle_role(interaction, role_id)
        except Exception as e:
            print(f"Error in on_interaction (role_embed_system): {e}")

    @app_commands.command(name="roleembed", description="Role embed management interface")
    async def roleembed(self, interaction: discord.Interaction):
        """Interactive interface to create and manage role embeds"""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        config = self.load_config()
        guild_id = str(interaction.guild.id)

        if guild_id not in config:
            config[guild_id] = {}

        # create the main embed
        embed = discord.Embed(
            title=t(L, "role_embed_system.032"),
            description=t(L, "role_embed_system.033"),
            color=0x2b2d31,
            timestamp=discord.utils.utcnow()
        )

        # affiche les embeds existants
        if config[guild_id]:
            embeds_list = []
            for embed_id, embed_data in config[guild_id].items():
                roles_count = len(embed_data.get("roles", []))
                embeds_list.append(t(L, "role_embed_system.050", v0=embed_id, v1=embed_data['titre'], v2=roles_count))

            embed.add_field(
                name=t(L, "role_embed_system.051"),
                value="\n".join(embeds_list[:10]) if embeds_list else t(L, "annonce.001"),
                inline=False
            )
        else:
            embed.add_field(
                name=t(L, "role_embed_system.051"),
                value=t(L, "role_embed_system.052"),
                inline=False
            )

        embed.set_footer(text=t(L, "role_embed_system.034"))

        # create the view
        view = MainManagementView(self, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @app_commands.command(name="roleembed-send", description="Send a role embed in the current channel")
    @app_commands.describe(embed_id="ID of the embed to send")
    async def roleembed_send(self, interaction: discord.Interaction, embed_id: str):
        """Send a role embed"""
        L = get_language(interaction)
        if not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_embed_system.049"), ephemeral=True)
            return

        config = self.load_config()
        guild_id = str(interaction.guild.id)

        if guild_id not in config or embed_id not in config[guild_id]:
            await interaction.response.send_message(
                t(L, "role_embed_system.053", v0=embed_id),
                ephemeral=True)
            return

        embed_data = config[guild_id][embed_id]

        if not embed_data.get("roles"):
            await interaction.response.send_message(
                t(L, "role_embed_system.054"),
                ephemeral=True)
            return

        # cree l'embed avec titre souligne
        embed = discord.Embed(
            title=f"__**{embed_data['titre']}**__",
            description=embed_data.get("description", ""),
            color=embed_data["couleur"]
        )

        if embed_data.get("thumbnail_url"):
            embed.set_thumbnail(url=embed_data["thumbnail_url"])

        # add only the role mentions (without title or emoji/label)
        roles_mentions = []
        for role_info in embed_data["roles"]:
            role = interaction.guild.get_role(role_info["role_id"])
            if role:
                roles_mentions.append(role.mention)

        if roles_mentions:
            # ajoute directement dans la description
            if embed.description:
                embed.description += "\n\n" + "\n".join(roles_mentions)
            else:
                embed.description = "\n".join(roles_mentions)

        # create the view with the buttons
        view = RoleEmbedView(embed_data["roles"])

        # envoie l'embed
        await interaction.channel.send(embed=embed, view=view)
        await interaction.response.send_message(
            t(L, "role_embed_system.035", v0=embed_id),
            ephemeral=True)

        # logging
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="roleembed_send",
                target=embed_id,
                details=t(L, "role_embed_system.061", v0=embed_data['titre'], v1=len(embed_data['roles']))
            )
        except:
            pass


async def setup(bot):
    await bot.add_cog(RoleEmbedSystem(bot))
    print("✅ Extension role_embed_system.py loaded successfully!")
