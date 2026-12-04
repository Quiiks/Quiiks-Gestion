import asyncio
import discord
from discord.ext import commands
import json
import os
from discord import app_commands

from i18n import get_language, t

class AutoRole(commands.Cog):
    # create the command group at the class level
    autorole = app_commands.Group(
        name="autorole",
        description="Manage the automatic role assignment system"
    )

    def __init__(self, bot):
        self.bot = bot
        data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
        self.config_file = os.path.join(data_dir, "autorole_config.json")
        self.load_config()

    def load_config(self):
        """Load per-guild settings, migrating the former shared config once."""
        self.defaults = {
            "human_roles": [],
            "bot_roles": [],
            "enabled": True,
        }
        loaded_config = {}
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r', encoding='utf-8') as f:
                loaded_config = json.load(f)
        if not isinstance(loaded_config, dict):
            loaded_config = {}

        if isinstance(loaded_config.get("guilds"), dict):
            guild_configs = {
                str(guild_id): self.normalize_guild_config(guild_config)
                for guild_id, guild_config in loaded_config["guilds"].items()
            }
        else:
            # les versions d'avant avaient une seule config partagee. on la copie vers chaque serveur
            # so future changes stay independent per server
            legacy_config = self.normalize_guild_config(loaded_config)
            guild_configs = {
                str(guild.id): self.normalize_guild_config(legacy_config)
                for guild in self.bot.guilds
            }
            self.config = {"guilds": guild_configs}
            self.save_config()
            return

        self.config = {"guilds": guild_configs}

    def normalize_guild_config(self, guild_config):
        """Apply defaults and normalize role IDs for a single server."""
        if not isinstance(guild_config, dict):
            guild_config = {}
        normalized_config = {**self.defaults, **guild_config}
        for key in ("human_roles", "bot_roles"):
            role_ids = normalized_config.get(key, [])
            if not isinstance(role_ids, list):
                role_ids = []
            normalized_ids = []
            for role_id in role_ids:
                try:
                    normalized_id = int(role_id)
                except (TypeError, ValueError):
                    continue
                if normalized_id > 0 and normalized_id not in normalized_ids:
                    normalized_ids.append(normalized_id)
            normalized_config[key] = normalized_ids

        normalized_config["enabled"] = bool(normalized_config.get("enabled", True))
        return normalized_config

    def get_guild_config(self, guild_id):
        """Return the autorole settings for one server."""
        guilds = self.config.setdefault("guilds", {})
        guild_id = str(guild_id)
        if guild_id not in guilds:
            guilds[guild_id] = self.normalize_guild_config({})
        return guilds[guild_id]

    def save_config(self):
        """Save the configuration to the JSON file."""
        os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=4)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        """Automatically assign configured roles to new members."""
        guild_config = self.get_guild_config(member.guild.id)
        if not guild_config["enabled"]:
            return

        # on selectionne la liste de roles correcte
        role_list = guild_config["bot_roles"] if member.bot else guild_config["human_roles"]

        for role_id in role_list:
            role = member.guild.get_role(role_id)
            if role is None:
                print(f"Autorole: configured role ID {role_id} does not exist in {member.guild.name}")
                continue

            for attempt in range(3):
                try:
                    await member.add_roles(role, reason=t(member.guild, "autorole.018"))
                    break
                except discord.Forbidden:
                    print(f"Autorole: cannot assign {role.name} to {member.name}; check Manage Roles and role hierarchy")
                    break
                except discord.NotFound:
                    print(f"Autorole: role {role_id} disappeared before it could be assigned")
                    break
                except discord.HTTPException as error:
                    if error.status != 429 and error.status < 500:
                        print(f"Autorole: unable to assign {role.name} to {member.name}: {error}")
                        break
                    if attempt == 2:
                        print(f"Autorole: failed to assign {role.name} to {member.name} after 3 attempts: {error}")
                        break
                    await asyncio.sleep(attempt + 1)

    @autorole.command(name="add", description="Add a role to the automatic roles list")
    @app_commands.choices(target=[
        app_commands.Choice(name="Humans", value="human"),
        app_commands.Choice(name="Bots", value="bot")
    ])
    @commands.has_permissions(administrator=True)
    async def autorole_add(self, interaction: discord.Interaction, role: discord.Role, target: app_commands.Choice[str]):
        """Add a role to the automatic roles list for bots or humans."""
        L = get_language(interaction)
        guild_config = self.get_guild_config(interaction.guild.id)
        role_list = "bot_roles" if target.value == "bot" else "human_roles"
        target_name = t(L, "autorole.002") if target.value == "bot" else t(L, "autorole.003")

        if role.id in guild_config[role_list]:
            await interaction.response.send_message(
                t(L, "autorole.013", v0=role.mention, v1=target_name),
                ephemeral=True
            )
            return

        guild_config[role_list].append(role.id)
        self.save_config()
        await interaction.response.send_message(
            t(L, "autorole.006", v0=role.mention, v1=target_name),
            ephemeral=True
        )

    @autorole.command(name="remove", description="Remove a role from the automatic roles list")
    @app_commands.choices(target=[
        app_commands.Choice(name="Humans", value="human"),
        app_commands.Choice(name="Bots", value="bot")
    ])
    @commands.has_permissions(administrator=True)
    async def autorole_remove(self, interaction: discord.Interaction, role: discord.Role, target: app_commands.Choice[str]):
        """Remove a role from the automatic roles list for bots or humans."""
        L = get_language(interaction)
        guild_config = self.get_guild_config(interaction.guild.id)
        role_list = "bot_roles" if target.value == "bot" else "human_roles"
        target_name = t(L, "autorole.002") if target.value == "bot" else t(L, "autorole.003")

        if role.id not in guild_config[role_list]:
            await interaction.response.send_message(
                t(L, "autorole.014", v0=role.mention, v1=target_name),
                ephemeral=True
            )
            return

        guild_config[role_list].remove(role.id)
        self.save_config()
        await interaction.response.send_message(
            t(L, "autorole.007", v0=role.mention, v1=target_name),
            ephemeral=True
        )

    @autorole.command(name="list", description="Show the automatic roles list")
    async def autorole_list(self, interaction: discord.Interaction):
        """Show the configured automatic roles list."""
        L = get_language(interaction)
        await interaction.response.defer(thinking=True)
        guild_config = self.get_guild_config(interaction.guild.id)

        if not guild_config["human_roles"] and not guild_config["bot_roles"]:
            await interaction.followup.send(
                t(L, "autorole.015"), ephemeral=True)
            return

        embed = discord.Embed(
            title=t(L, "autorole.008"),
            color=discord.Color.blue()
        )

        none_text = t(L, "autorole.001")

        # list roles for humans
        human_roles_list = []
        for role_id in guild_config["human_roles"]:
            role = interaction.guild.get_role(role_id)
            if role:
                human_roles_list.append(f"- {role.mention}")

        embed.add_field(
            name=t(L, "autorole.009"),
            value="\n".join(human_roles_list) if human_roles_list else none_text,
            inline=False
        )

        # liste les roles pour les bots
        bot_roles_list = []
        for role_id in guild_config["bot_roles"]:
            role = interaction.guild.get_role(role_id)
            if role:
                bot_roles_list.append(f"- {role.mention}")

        embed.add_field(
            name=t(L, "autorole.010"),
            value="\n".join(bot_roles_list) if bot_roles_list else none_text,
            inline=False
        )

        if guild_config["enabled"]:
            status = t(L, "autorole.004")
        else:
            status = t(L, "autorole.005")
        embed.set_footer(text=t(L, "autorole.011", v0=status))

        await interaction.followup.send(embed=embed, ephemeral=True)

    @autorole.command(name="toggle", description="Enable or disable automatic role assignment")
    @commands.has_permissions(administrator=True)
    async def autorole_toggle(self, interaction: discord.Interaction):
        """Enable or disable the autorole system."""
        L = get_language(interaction)
        guild_config = self.get_guild_config(interaction.guild.id)
        guild_config["enabled"] = not guild_config["enabled"]
        self.save_config()

        if guild_config["enabled"]:
            status = t(L, "autorole.004")
        else:
            status = t(L, "autorole.005")

        # log the action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="autorole_toggle",
                target=t(L, "autorole.016"),
                details=t(L, "autorole.017", v0=status)
            )
        except:
            pass

        await interaction.response.send_message(
            t(L, "autorole.012", v0=status), ephemeral=True)

async def setup(bot):
    await bot.add_cog(AutoRole(bot))
