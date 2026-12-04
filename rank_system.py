import discord
from discord import app_commands
from discord.ext import commands
import json
import os
from typing import Optional

from i18n import get_language, t, translate_view_labels


def _default_rank_message(L):
    return t(L, "rank_system.001")


def _default_rankup_message(L):
    return t(L, "rank_system.002")


def _default_derank_message(L):
    return t(L, "rank_system.003")


class CategoryNameModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, category_id=None, lang="en"):
        super().__init__(title=t(lang, "rank_system.010"))
        self.cog = cog
        self.guild_id = guild_id
        self.category_id = category_id
        self.lang = lang

        self.category_name = discord.ui.TextInput(
            label=t(lang, "rank_system.011"),
            placeholder=t(lang, "rank_system.012"),
            required=True,
            max_length=50
        )
        self.add_item(self.category_name)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()

        if self.guild_id not in config:
            config[self.guild_id] = {"categories": []}

        if self.category_id is None:
            # new category
            config[self.guild_id]["categories"].append({
                "name": self.category_name.value,
                "ranks": [],
                "allowed_roles": []
            })
            message = t(L, "rank_system.006", v0=self.category_name.value)
        else:
            # modifie une categorie existante
            config[self.guild_id]["categories"][self.category_id]["name"] = self.category_name.value
            message = t(L, "rank_system.007", v0=self.category_name.value)

        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.013"),
            description=message,
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class RankMessageModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, lang="en"):
        super().__init__(title=t(lang, "rank_system.014"))
        self.cog = cog
        self.guild_id = guild_id
        self.lang = lang

        self.message_input = discord.ui.TextInput(
            label=t(lang, "rank_system.015"),
            placeholder=t(lang, "rank_system.016"),
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=1000
        )
        self.add_item(self.message_input)

        # load the existing message
        config = self.cog.load_config()
        self.message_input.default = config.get(self.guild_id, {}).get("rank_message", _default_rank_message(lang))

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()

        if self.guild_id not in config:
            config[self.guild_id] = {"categories": []}

        config[self.guild_id]["rank_message"] = self.message_input.value
        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.017"),
            description=t(L, "rank_system.018", v0=self.message_input.value),
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class DerankMessageModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, lang="en"):
        super().__init__(title=t(lang, "rank_system.019"))
        self.cog = cog
        self.guild_id = guild_id
        self.lang = lang

        self.message_input = discord.ui.TextInput(
            label=t(lang, "rank_system.015"),
            placeholder=t(lang, "rank_system.020"),
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=1000
        )
        self.add_item(self.message_input)

        # charge le message existant
        config = self.cog.load_config()
        self.message_input.default = config.get(self.guild_id, {}).get("derank_message", _default_derank_message(lang))

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()

        if self.guild_id not in config:
            config[self.guild_id] = {"categories": []}

        config[self.guild_id]["derank_message"] = self.message_input.value
        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.021"),
            description=t(L, "rank_system.022", v0=self.message_input.value),
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class RankupMessageModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, lang="en"):
        super().__init__(title=t(lang, "rank_system.023"))
        self.cog = cog
        self.guild_id = guild_id
        self.lang = lang

        self.message_input = discord.ui.TextInput(
            label=t(lang, "rank_system.024"),
            placeholder=t(lang, "rank_system.025"),
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=1000
        )
        self.add_item(self.message_input)

        # load the existing message
        config = self.cog.load_config()
        self.message_input.default = config.get(self.guild_id, {}).get("rankup_message", _default_rankup_message(lang))

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()

        if self.guild_id not in config:
            config[self.guild_id] = {"categories": []}

        config[self.guild_id]["rankup_message"] = self.message_input.value
        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.026"),
            description=t(L, "rank_system.027", v0=self.message_input.value),
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class RankNameModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, category_id, rank_id=None, lang="en"):
        super().__init__(title=t(lang, "rank_system.028"))
        self.cog = cog
        self.guild_id = guild_id
        self.category_id = category_id
        self.rank_id = rank_id
        self.lang = lang

        self.rank_name = discord.ui.TextInput(
            label=t(lang, "rank_system.029"),
            placeholder=t(lang, "rank_system.030"),
            required=True,
            max_length=50
        )
        self.add_item(self.rank_name)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()

        if self.rank_id is None:
            # nouveau rank
            config[self.guild_id]["categories"][self.category_id]["ranks"].append({
                "name": self.rank_name.value,
                "roles": []
            })
            message = t(L, "rank_system.008", v0=self.rank_name.value)
        else:
            # modify existing rank
            config[self.guild_id]["categories"][self.category_id]["ranks"][self.rank_id]["name"] = self.rank_name.value
            message = t(L, "rank_system.009", v0=self.rank_name.value)

        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.031"),
            description=message,
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class AddRoleModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, category_id, rank_id, lang="en"):
        super().__init__(title=t(lang, "rank_system.032"))
        self.cog = cog
        self.guild_id = guild_id
        self.category_id = category_id
        self.rank_id = rank_id
        self.lang = lang

        self.role_ids = discord.ui.TextInput(
            label=t(lang, "rank_system.033"),
            placeholder="123456789 987654321 456789123",
            required=True,
            style=discord.TextStyle.paragraph
        )
        self.add_item(self.role_ids)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()

        role_ids = self.role_ids.value.split()
        added_roles = []
        invalid_roles = []

        for role_id in role_ids:
            try:
                role = interaction.guild.get_role(int(role_id))
                if role:
                    if role_id not in config[self.guild_id]["categories"][self.category_id]["ranks"][self.rank_id]["roles"]:
                        config[self.guild_id]["categories"][self.category_id]["ranks"][self.rank_id]["roles"].append(role_id)
                        added_roles.append(role.mention)
                else:
                    invalid_roles.append(role_id)
            except:
                invalid_roles.append(role_id)

        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.034"),
            color=0x00ff00
        )

        if added_roles:
            embed.add_field(name=t(L, "rank_system.068"), value="\n".join(added_roles), inline=False)

        if invalid_roles:
            embed.add_field(name=t(L, "rank_system.069"), value=", ".join(invalid_roles), inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)


class AllowedRolesModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, category_id, lang="en"):
        super().__init__(title=t(lang, "rank_system.035"))
        self.cog = cog
        self.guild_id = guild_id
        self.category_id = category_id
        self.lang = lang

        self.role_ids = discord.ui.TextInput(
            label=t(lang, "rank_system.036"),
            placeholder="123456789 987654321",
            required=True,
            style=discord.TextStyle.paragraph
        )
        self.add_item(self.role_ids)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()

        role_ids = self.role_ids.value.split()
        allowed_roles = []
        invalid_roles = []

        config[self.guild_id]["categories"][self.category_id]["allowed_roles"] = []

        for role_id in role_ids:
            try:
                role = interaction.guild.get_role(int(role_id))
                if role:
                    config[self.guild_id]["categories"][self.category_id]["allowed_roles"].append(role_id)
                    allowed_roles.append(role.mention)
                else:
                    invalid_roles.append(role_id)
            except:
                invalid_roles.append(role_id)

        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.037"),
            color=0x00ff00
        )

        if allowed_roles:
            embed.add_field(name=t(L, "rank_system.070"), value="\n".join(allowed_roles), inline=False)

        if invalid_roles:
            embed.add_field(name=t(L, "rank_system.069"), value=", ".join(invalid_roles), inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)


class RankSelectView(discord.ui.View):
    def __init__(self, cog, guild_id, category_id, rank_id, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.guild_id = guild_id
        self.category_id = category_id
        self.rank_id = rank_id
        self.lang = lang
        translate_view_labels(self, lang, {
            "🗑️ Remove Role": "rank_system.123",
            "✏️ Rename": "tempvc.048",
            "➕ Add Roles": "rank_system.032",
            "🗑️ Remove Role": "rank_system.111",
            "❌ Delete Rank": "rank_system.112",
        })

    @discord.ui.button(label="✏️ Rename", style=discord.ButtonStyle.secondary, row=0)
    async def rename_rank(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = RankNameModal(self.cog, self.guild_id, self.category_id, self.rank_id, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="➕ Add Roles", style=discord.ButtonStyle.green, row=0)
    async def add_roles(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = AddRoleModal(self.cog, self.guild_id, self.category_id, self.rank_id, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🗑️ Remove Role", style=discord.ButtonStyle.danger, row=0)
    async def remove_role(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog.load_config()
        rank = config[self.guild_id]["categories"][self.category_id]["ranks"][self.rank_id]

        if not rank["roles"]:
            await interaction.response.send_message(
                t(L, "role_embed_system.045"), ephemeral=True)
            return

        # cree un select menu avec les roles
        options = []
        for role_id in rank["roles"]:
            role = interaction.guild.get_role(int(role_id))
            if role:
                options.append(discord.SelectOption(label=role.name, value=role_id))

        if not options:
            await interaction.response.send_message(
                t(L, "rank_system.071"), ephemeral=True)
            return

        select = discord.ui.Select(
            placeholder=t(L, "rank_system.038"), options=options)

        async def select_callback(select_interaction: discord.Interaction):
            role_id = select.values[0]
            config[self.guild_id]["categories"][self.category_id]["ranks"][self.rank_id]["roles"].remove(role_id)
            self.cog.save_config(config)

            role = interaction.guild.get_role(int(role_id))
            role_text = role.mention if role else role_id
            embed = discord.Embed(
                title=t(L, "rank_system.072"),
                description=t(L, "rank_system.073", v0=role_text),
                color=0xff9900
            )
            await select_interaction.response.send_message(embed=embed, ephemeral=True)

        select.callback = select_callback
        view = discord.ui.View()
        view.add_item(select)

        await interaction.response.send_message(
            t(L, "rank_system.039"), view=view, ephemeral=True)

    @discord.ui.button(label="❌ Delete Rank", style=discord.ButtonStyle.danger, row=1)
    async def delete_rank(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog.load_config()
        rank_name = config[self.guild_id]["categories"][self.category_id]["ranks"][self.rank_id]["name"]

        del config[self.guild_id]["categories"][self.category_id]["ranks"][self.rank_id]
        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.040"),
            description=t(L, "rank_system.041", v0=rank_name),
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class AllowedRolesManageModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, lang="en"):
        super().__init__(title=t(lang, "rank_system.042"))
        self.cog = cog
        self.guild_id = guild_id
        self.lang = lang

        self.role_ids = discord.ui.TextInput(
            label=t(lang, "rank_system.036"),
            placeholder=t(lang, "rank_system.043"),
            required=False,
            style=discord.TextStyle.paragraph
        )
        self.add_item(self.role_ids)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        config = self.cog.load_config()

        if "global_allowed_roles" not in config[self.guild_id]:
            config[self.guild_id]["global_allowed_roles"] = []

        if not self.role_ids.value.strip():
            config[self.guild_id]["global_allowed_roles"] = []
            await interaction.response.send_message(
                t(L, "rank_system.074"),
                ephemeral=True)
            self.cog.save_config(config)
            return

        role_ids = self.role_ids.value.split()
        allowed_roles = []
        invalid_roles = []

        config[self.guild_id]["global_allowed_roles"] = []

        for role_id in role_ids:
            try:
                role = interaction.guild.get_role(int(role_id))
                if role:
                    config[self.guild_id]["global_allowed_roles"].append(role_id)
                    allowed_roles.append(role.mention)
                else:
                    invalid_roles.append(role_id)
            except:
                invalid_roles.append(role_id)

        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.037"),
            color=0x00ff00
        )

        if allowed_roles:
            embed.add_field(name=t(L, "rank_system.070"), value="\n".join(allowed_roles), inline=False)

        if invalid_roles:
            embed.add_field(name=t(L, "rank_system.069"), value=", ".join(invalid_roles), inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)


class CategoryManageView(discord.ui.View):
    def __init__(self, cog, guild_id, category_id, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.guild_id = guild_id
        self.category_id = category_id
        self.lang = lang
        translate_view_labels(self, lang, {
            "✏️ Rename": "tempvc.048",
            "🎖️ New Rank": "rank_system.113",
            "📝 Manage Ranks": "rank_system.114",
            "⬆️ Move Up": "rank_system.115",
            "⬇️ Move Down": "rank_system.116",
            "🗑️ Delete Category": "rank_system.117",
        })

    @discord.ui.button(label="✏️ Rename", style=discord.ButtonStyle.secondary, row=0)
    async def rename_category(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = CategoryNameModal(self.cog, self.guild_id, self.category_id, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🎖️ New Rank", style=discord.ButtonStyle.green, row=0)
    async def new_rank(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = RankNameModal(self.cog, self.guild_id, self.category_id, lang=self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="📝 Manage Ranks", style=discord.ButtonStyle.primary, row=0)
    async def manage_ranks(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog.load_config()
        ranks = config[self.guild_id]["categories"][self.category_id]["ranks"]

        if not ranks:
            await interaction.response.send_message(
                t(L, "rank_system.075"), ephemeral=True)
            return

        options = []
        for idx, rank in enumerate(ranks):
            role_count = len(rank["roles"])
            options.append(discord.SelectOption(
                label=rank["name"],
                description=t(L, "rank_system.097", v0=role_count),
                value=str(idx)
            ))

        select = discord.ui.Select(
            placeholder=t(L, "rank_system.044"), options=options)

        async def select_callback(select_interaction: discord.Interaction):
            rank_id = int(select.values[0])
            rank = ranks[rank_id]

            embed = discord.Embed(
                title=t(L, "rank_system.076", v0=rank['name']),
                color=0x3498db
            )

            if rank["roles"]:
                role_mentions = []
                for role_id in rank["roles"]:
                    role = interaction.guild.get_role(int(role_id))
                    if role:
                        role_mentions.append(role.mention)
                embed.add_field(name=t(L, "rank_system.098"),
                                value="\n".join(role_mentions), inline=False)
            else:
                embed.add_field(name=t(L, "rank_system.098"),
                                value=t(L, "rank_system.099"), inline=False)

            view = RankSelectView(self.cog, self.guild_id, self.category_id, rank_id, L)
            await select_interaction.response.send_message(embed=embed, view=view, ephemeral=True)

        select.callback = select_callback
        view = discord.ui.View()
        view.add_item(select)

        await interaction.response.send_message(
            t(L, "rank_system.045"), view=view, ephemeral=True)

    @discord.ui.button(label="⬆️ Move Up", style=discord.ButtonStyle.secondary, row=1)
    async def move_up(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog.load_config()
        categories = config[self.guild_id]["categories"]

        if self.category_id == 0:
            await interaction.response.send_message(
                t(L, "rank_system.077"), ephemeral=True)
            return

        # swap with the previous category
        categories[self.category_id], categories[self.category_id - 1] = categories[self.category_id - 1], categories[self.category_id]
        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.046"),
            description=t(L, "rank_system.047"),
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="⬇️ Move Down", style=discord.ButtonStyle.secondary, row=1)
    async def move_down(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog.load_config()
        categories = config[self.guild_id]["categories"]

        if self.category_id >= len(categories) - 1:
            await interaction.response.send_message(
                t(L, "rank_system.078"), ephemeral=True)
            return

        # echange avec la categorie suivante
        categories[self.category_id], categories[self.category_id + 1] = categories[self.category_id + 1], categories[self.category_id]
        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.046"),
            description=t(L, "rank_system.048"),
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🗑️ Delete Category", style=discord.ButtonStyle.danger, row=2)
    async def delete_category(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog.load_config()
        category_name = config[self.guild_id]["categories"][self.category_id]["name"]

        del config[self.guild_id]["categories"][self.category_id]
        self.cog.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.049"),
            description=t(L, "rank_system.050", v0=category_name),
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class RankSetupView(discord.ui.View):
    def __init__(self, cog, guild_id, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.guild_id = guild_id
        self.lang = lang
        translate_view_labels(self, lang, {
            "➕ New Category": "rank_system.118",
            "📁 Manage Categories": "rank_system.119",
            "👁️ Preview": "role_embed_system.068",
            "📝 Rank Message": "rank_system.120",
            "📝 Derank Message": "rank_system.121",
            "📝 Rankup Message": "rank_system.122",
            "🔐 Allowed Roles": "rank_system.035",
        })

    @discord.ui.button(label="➕ New Category", style=discord.ButtonStyle.green, row=0)
    async def new_category(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = CategoryNameModal(self.cog, self.guild_id, lang=self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="📁 Manage Categories", style=discord.ButtonStyle.primary, row=0)
    async def manage_categories(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog.load_config()

        if self.guild_id not in config or not config[self.guild_id]["categories"]:
            await interaction.response.send_message(
                t(L, "rank_system.079"), ephemeral=True)
            return

        categories = config[self.guild_id]["categories"]
        options = []

        for idx, category in enumerate(categories):
            rank_count = len(category["ranks"])
            options.append(discord.SelectOption(
                label=f"{idx + 1}. {category['name']}",
                description=t(L, "rank_system.100", v0=rank_count),
                value=str(idx)
            ))

        select = discord.ui.Select(
            placeholder=t(L, "rank_system.051"), options=options)

        async def select_callback(select_interaction: discord.Interaction):
            category_id = int(select.values[0])
            category = categories[category_id]

            embed = discord.Embed(
                title=t(L, "rank_system.080", v0=category['name']),
                description=t(L, "rank_system.081", v0=category_id + 1, v1=len(categories)),
                color=0x3498db
            )

            if category["ranks"]:
                ranks_list = [t(L, "rank_system.082", v0=rank['name'], v1=len(rank['roles'])) for rank in category["ranks"]]
                embed.add_field(name=t(L, "help_optimized.006"), value="\n".join(ranks_list), inline=False)
            else:
                embed.add_field(name=t(L, "help_optimized.006"), value=t(L, "rank_system.055"), inline=False)

            if category["allowed_roles"]:
                role_mentions = []
                for role_id in category["allowed_roles"]:
                    role = interaction.guild.get_role(int(role_id))
                    if role:
                        role_mentions.append(role.mention)
                embed.add_field(name=t(L, "rank_system.101"),
                                value="\n".join(role_mentions), inline=False)
            else:
                embed.add_field(name=t(L, "rank_system.101"),
                                value=t(L, "rank_system.102"), inline=False)

            view = CategoryManageView(self.cog, self.guild_id, category_id, L)
            await select_interaction.response.send_message(embed=embed, view=view, ephemeral=True)

        select.callback = select_callback
        view = discord.ui.View()
        view.add_item(select)

        await interaction.response.send_message(
            t(L, "rank_system.052"), view=view, ephemeral=True)

    @discord.ui.button(label="👁️ Preview", style=discord.ButtonStyle.secondary, row=0)
    async def preview(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog.load_config()

        if self.guild_id not in config or not config[self.guild_id]["categories"]:
            await interaction.response.send_message(
                t(L, "rank_system.079"), ephemeral=True)
            return

        embed = discord.Embed(
            title=t(L, "rank_system.053"),
            description=t(L, "rank_system.054"),
            color=0x9b59b6
        )

        for idx, category in enumerate(config[self.guild_id]["categories"]):
            ranks_text = []
            for rank in category["ranks"]:
                ranks_text.append(t(L, "rank_system.083", v0=rank['name'], v1=len(rank['roles'])))

            field_value = "\n".join(ranks_text) if ranks_text else t(L, "rank_system.055")
            embed.add_field(
                name=f"{idx + 1}. 📁 {category['name']}",
                value=field_value,
                inline=False
            )

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="📝 Rank Message", style=discord.ButtonStyle.secondary, row=1)
    async def rank_message_config(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = RankMessageModal(self.cog, self.guild_id, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="📝 Derank Message", style=discord.ButtonStyle.secondary, row=1)
    async def derank_message_config(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = DerankMessageModal(self.cog, self.guild_id, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="📝 Rankup Message", style=discord.ButtonStyle.secondary, row=2)
    async def rankup_message_config(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = RankupMessageModal(self.cog, self.guild_id, self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🔐 Allowed Roles", style=discord.ButtonStyle.secondary, row=1)
    async def allowed_roles(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = AllowedRolesManageModal(self.cog, self.guild_id, self.lang)
        await interaction.response.send_modal(modal)


class RankSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/rank_config.json"
        self.ensure_config_exists()
        print("🎖️ Rank system initialized")

    def ensure_config_exists(self):
        """Create the configuration file if it does not exist"""
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(self.config_file):
            with open(self.config_file, 'w') as f:
                json.dump({}, f, indent=2)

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

    @app_commands.command(name="ranksetup", description="🎖️ Interactive configuration of the rank system")
    async def ranksetup(self, interaction: discord.Interaction):
        """Interactive configuration of the rank system"""
        L = get_language(interaction)

        if not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message(
                t(L, "rank_system.084"), ephemeral=True)
            return

        guild_id = str(interaction.guild.id)
        config = self.load_config()

        if guild_id not in config:
            config[guild_id] = {"categories": []}
            self.save_config(config)

        embed = discord.Embed(
            title=t(L, "rank_system.056"),
            description=t(L, "rank_system.057"),
            color=0x3498db
        )

        categories = config[guild_id]["categories"]
        if categories:
            embed.add_field(
                name=t(L, "levelroles.027"),
                value=t(L, "rank_system.085", v0=len(categories), v1=sum((len(cat['ranks']) for cat in categories))),
                inline=False
            )

        view = RankSetupView(self, guild_id, L)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @app_commands.command(name="rank", description="🎖️ Assign a rank to a user")
    @app_commands.describe(user="The user to assign the rank to")
    async def rank(self, interaction: discord.Interaction, user: discord.Member):
        """Assign a rank to a user with a step-by-step interface"""
        L = get_language(interaction)

        guild_id = str(interaction.guild.id)
        config = self.load_config()

        if guild_id not in config or not config[guild_id]["categories"]:
            await interaction.response.send_message(
                t(L, "rank_system.086"), ephemeral=True)
            return

        # check permissions (globally allowed roles)
        user_roles = [str(role.id) for role in interaction.user.roles]
        allowed_roles = config[guild_id].get("global_allowed_roles", [])

        # si des roles sont configures, check si le user en a un
        if allowed_roles:
            has_permission = any(role_id in user_roles for role_id in allowed_roles)
            if not has_permission:
                await interaction.response.send_message(
                    t(L, "rank_system.103"), ephemeral=True)
                return

        # check that there are categories with ranks
        categories_with_ranks = [cat for cat in config[guild_id]["categories"] if cat.get("ranks")]
        if not categories_with_ranks:
            await interaction.response.send_message(
                t(L, "rank_system.087"), ephemeral=True)
            return

        # cree la view avec les etapes
        view = RankAttributionView(self, config, guild_id, user, interaction.user, L)

        embed = discord.Embed(
            title=t(L, "rank_system.058"),
            description=t(L, "rank_system.059", v0=user.mention),
            color=0x3498db
        )

        await interaction.response.send_message(embed=embed, view=view, ephemeral=False)

    @app_commands.command(name="derank", description="❌ Remove all ranks from a user")
    @app_commands.describe(user="The user to remove the ranks from")
    async def derank(self, interaction: discord.Interaction, user: discord.Member):
        """Remove all ranks from a user"""
        L = get_language(interaction)

        guild_id = str(interaction.guild.id)
        config = self.load_config()

        if guild_id not in config or not config[guild_id]["categories"]:
            await interaction.response.send_message(
                t(L, "rank_system.088"), ephemeral=True)
            return

        # check permissions (globally allowed roles)
        user_roles = [str(role.id) for role in interaction.user.roles]
        allowed_roles = config[guild_id].get("global_allowed_roles", [])

        # si des roles sont configures, check si le user en a un
        if allowed_roles:
            has_permission = any(role_id in user_roles for role_id in allowed_roles)
            if not has_permission:
                await interaction.response.send_message(
                    t(L, "rank_system.103"), ephemeral=True)
                return

        await interaction.response.defer()

        # get the owner cog to authorize modifications
        owner_cog = self.bot.get_cog("OwnerCommands")

        # recup tous les roles du systeme de rank
        all_rank_role_ids = set()
        for category in config[guild_id]["categories"]:
            for rank in category["ranks"]:
                all_rank_role_ids.update(rank["roles"])

        # identify the roles to remove and collect the rank names
        removed_roles = []
        failed_roles = []
        removed_rank_names = []

        for role in user.roles:
            if str(role.id) in all_rank_role_ids:
                # trouve le nom du rank correspondant
                for category in config[guild_id]["categories"]:
                    for rank in category["ranks"]:
                        if str(role.id) in rank["roles"]:
                            if rank['name'] not in removed_rank_names:
                                removed_rank_names.append(rank['name'])
                            break

                try:
                    # authorize this modification in the protection system
                    if owner_cog:
                        owner_cog.authorize_role_change(interaction.guild.id, user.id, role.id, duration=10)

                    await user.remove_roles(role, reason=f"Derank by {interaction.user}")
                    removed_roles.append(role.mention)
                except discord.Forbidden:
                    failed_roles.append(role.mention)
                except Exception as e:
                    print(f"Error removing role {role.name}: {e}")
                    failed_roles.append(role.mention)

        # cree l'embed de resultat
        if not removed_roles and not failed_roles:
            result_embed = discord.Embed(
                title=t(L, "rank_system.089"),
                description=t(L, "rank_system.090", v0=user.mention),
                color=0x95a5a6
            )
        else:
            result_embed = discord.Embed(
                title=t(L, "rank_system.091"),
                description=t(L, "rank_system.092", v0=user.mention),
                color=0xe74c3c
            )

            if removed_roles:
                result_embed.add_field(
                    name=t(L, "rank_system.104"),
                    value="\n".join(removed_roles),
                    inline=False
                )

            if failed_roles:
                result_embed.add_field(
                    name=t(L, "rank_system.096"),
                    value="\n".join(failed_roles),
                    inline=False
                )

        result_embed.set_footer(text=t(L, "clearuser.017", v0=interaction.user))
        result_embed.timestamp = discord.utils.utcnow()

        # send the custom message to the user if ranks were removed
        if removed_roles and removed_rank_names:
            try:
                derank_message = config[guild_id].get("derank_message", _default_derank_message(L))
                # join tous les noms de ranks enleves
                ranks_text = ", ".join(removed_rank_names)
                personalized_message = derank_message.replace("{rank}", ranks_text)

                await user.send(personalized_message)
            except discord.Forbidden:
                result_embed.add_field(
                    name=t(L, "rank_system.108"),
                    value=t(L, "rank_system.109"),
                    inline=False
                )
            except Exception as e:
                print(f"Error sending derank DM: {e}")

        await interaction.followup.send(embed=result_embed)


class RankAttributionView(discord.ui.View):
    """View for step-by-step rank assignment"""
    def __init__(self, cog, config, guild_id, target_user, command_user, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.config = config
        self.guild_id = guild_id
        self.target_user = target_user
        self.command_user = command_user
        self.lang = lang
        self.selected_category_idx = None
        self.selected_rank_idx = None

        # create the category selection menu
        self.create_category_select()

    def create_category_select(self):
        """Create the dropdown menu to select a category"""
        L = self.lang
        self.clear_items()

        categories = self.config[self.guild_id]["categories"]
        category_options = []

        for idx, category in enumerate(categories):
            if category.get("ranks"):  # seulement les categories avec des ranks
                rank_count = len(category["ranks"])
                category_options.append(discord.SelectOption(
                    label=category["name"],
                    description=t(L, "rank_system.110", v0=rank_count),
                    value=str(idx),
                    emoji="📁"
                ))

        if not category_options:
            return

        self.category_select = discord.ui.Select(
            placeholder=t(L, "rank_system.060"),
            options=category_options,
            row=0
        )

        async def category_callback_handler(select_interaction: discord.Interaction):
            await self.category_callback_handler(select_interaction, self.category_select)

        self.category_select.callback = category_callback_handler
        self.add_item(self.category_select)

    async def category_callback_handler(self, interaction: discord.Interaction, select: discord.ui.Select):
        """Callback when a category is selected"""
        L = self.lang
        self.selected_category_idx = int(select.values[0])
        self.create_rank_select()

        embed = interaction.message.embeds[0]
        embed.description = t(L, "rank_system.004", v0=self.target_user.mention)

        await interaction.response.edit_message(embed=embed, view=self)

    def create_rank_select(self):
        """Create the dropdown menu to select a rank"""
        L = self.lang
        self.clear_items()

        category = self.config[self.guild_id]["categories"][self.selected_category_idx]
        rank_options = []

        for idx, rank in enumerate(category["ranks"]):
            role_count = len(rank["roles"])
            rank_options.append(discord.SelectOption(
                label=rank["name"],
                description=t(L, "rank_system.105", v0=role_count),
                value=str(idx),
                emoji="🎖️"
            ))

        self.rank_select = discord.ui.Select(
            placeholder=t(L, "rank_system.061"),
            options=rank_options,
            row=0
        )

        async def rank_callback_handler(select_interaction: discord.Interaction):
            await self.rank_callback_handler(select_interaction, self.rank_select)

        self.rank_select.callback = rank_callback_handler
        self.add_item(self.rank_select)

    async def rank_callback_handler(self, interaction: discord.Interaction, select: discord.ui.Select):
        """Callback when a rank is selected"""
        L = self.lang
        self.selected_rank_idx = int(select.values[0])
        self.create_confirmation_buttons()

        category = self.config[self.guild_id]["categories"][self.selected_category_idx]
        rank = category["ranks"][self.selected_rank_idx]

        embed = interaction.message.embeds[0]
        embed.description = t(L, "rank_system.005", v0=self.target_user.mention, v1=rank['name'], v2=category['name'], v3=len(rank['roles']))

        await interaction.response.edit_message(embed=embed, view=self)

    def create_confirmation_buttons(self):
        """Create the confirmation buttons"""
        L = self.lang
        self.clear_items()

        confirm_button = discord.ui.Button(
            label=t(L, "rank_system.062"),
            style=discord.ButtonStyle.green,
            row=0
        )
        confirm_button.callback = self.confirm_callback

        cancel_button = discord.ui.Button(
            label=t(L, "annonce.054"),
            style=discord.ButtonStyle.red,
            row=0
        )
        cancel_button.callback = self.cancel_callback

        self.add_item(confirm_button)
        self.add_item(cancel_button)

    async def confirm_callback(self, interaction: discord.Interaction):
        """Callback to confirm the assignment"""
        L = self.lang
        await interaction.response.defer()

        # get the owner cog to authorize modifications
        owner_cog = self.cog.bot.get_cog("OwnerCommands")

        category = self.config[self.guild_id]["categories"][self.selected_category_idx]
        rank = category["ranks"][self.selected_rank_idx]

        # nouveaux roles a donner
        new_role_ids = set(rank["roles"])

        # retrieve ALL roles from ALL categories of the rank system
        all_rank_role_ids = set()
        for cat in self.config[self.guild_id]["categories"]:
            for r in cat["ranks"]:
                all_rank_role_ids.update(r["roles"])

        # identifie les roles a enlever (tous les roles du systeme SAUF ceux du nouveau rank)
        roles_to_remove = all_rank_role_ids - new_role_ids

        removed_roles = []
        added_roles = []
        failed_roles = []

        # remove all old rank system roles (except those in the new rank)
        for role in self.target_user.roles:
            if str(role.id) in roles_to_remove:
                try:
                    if owner_cog:
                        owner_cog.authorize_role_change(interaction.guild.id, self.target_user.id, role.id, duration=10)

                    await self.target_user.remove_roles(role, reason=f"Rank change by {self.command_user}")
                    removed_roles.append(role.mention)
                except Exception as e:
                    print(f"Error removing role {role.name}: {e}")
                    failed_roles.append(t(L, "massdm.032", v0=role.mention))

        # donne les nouveaux roles
        for role_id in new_role_ids:
            role = interaction.guild.get_role(int(role_id))
            if role:
                try:
                    if role not in self.target_user.roles:
                        if owner_cog:
                            owner_cog.authorize_role_change(interaction.guild.id, self.target_user.id, role.id, duration=10)

                        await self.target_user.add_roles(role, reason=f"Rank assigned by {self.command_user}")
                        added_roles.append(role.mention)
                except Exception as e:
                    print(f"Error assigning role {role.name}: {e}")
                    failed_roles.append(f"{role.mention} ({type(e).__name__})")
            else:
                failed_roles.append(t(L, "rank_system.093", v0=role_id))

        # create the result embed
        result_embed = discord.Embed(
            title=t(L, "rank_system.063"),
            description=t(L, "rank_system.064", v0=rank['name'], v1=category['name'], v2=self.target_user.mention),
            color=0x00ff00
        )

        if removed_roles:
            result_embed.add_field(name=t(L, "rank_system.094"),
                                   value="\n".join(removed_roles), inline=False)

        if added_roles:
            result_embed.add_field(name=t(L, "rank_system.095"),
                                   value="\n".join(added_roles), inline=False)
        elif not failed_roles:
            result_embed.add_field(name=t(L, "rank_system.106"),
                                   value=t(L, "rank_system.107"), inline=False)

        if failed_roles:
            result_embed.add_field(name=t(L, "rank_system.096"),
                                   value="\n".join(failed_roles), inline=False)
            result_embed.color = 0xff9900

        result_embed.set_footer(text=t(L, "rank_system.065", v0=self.command_user))
        result_embed.timestamp = discord.utils.utcnow()

        # envoie le message custom au user
        try:
            # choose the right message depending on whether it's a rankup or an initial rank
            if removed_roles:
                # le user avait deja des ranks = RANKUP (promotion)
                rank_message = self.config[self.guild_id].get("rankup_message", _default_rankup_message(L))
            else:
                # no ranks removed = first RANK
                rank_message = self.config[self.guild_id].get("rank_message", _default_rank_message(L))

            personalized_message = rank_message.replace("{rank}", rank['name'])

            await self.target_user.send(personalized_message)
        except discord.Forbidden:
            result_embed.add_field(
                name=t(L, "rank_system.108"),
                value=t(L, "rank_system.109"),
                inline=False
            )
        except Exception as e:
            print(f"Error sending DM: {e}")

        self.clear_items()
        self.stop()

        await interaction.followup.edit_message(interaction.message.id, embed=result_embed, view=self)

    async def cancel_callback(self, interaction: discord.Interaction):
        """Callback to cancel"""
        L = self.lang
        embed = discord.Embed(
            title=t(L, "rank_system.066"),
            description=t(L, "rank_system.067"),
            color=0xe74c3c
        )

        self.clear_items()
        self.stop()

        await interaction.response.edit_message(embed=embed, view=self)


async def setup(bot):
    await bot.add_cog(RankSystem(bot))
    print("✅ Extension rank_system.py loaded successfully!")
