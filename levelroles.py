import discord
from discord import app_commands
from discord.ext import commands
import json
import os
import asyncio

from i18n import get_language, t, translate_view_labels

class SetupModal(discord.ui.Modal):
    def __init__(self, cog, lang="en"):
        super().__init__(title=t(lang, "levelroles.002"))
        self.cog = cog

        self.banner_url = discord.ui.TextInput(
            label=t(lang, "levelroles.003"),
            placeholder=t(lang, "levelroles.004"),
            required=True,
            style=discord.TextStyle.paragraph
        )

        self.add_item(self.banner_url)

    async def on_submit(self, interaction: discord.Interaction):
        L = get_language(interaction)
        try:
            config = self.cog._load_config()
            guild_id = str(interaction.guild.id)

            if guild_id not in config:
                config[guild_id] = config["default"].copy()

            config[guild_id]["banner_url"] = self.banner_url.value

            self.cog._save_config(config)

            await interaction.response.send_message(
                t(L, "levelroles.022"),
                ephemeral=True
            )

        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=e), ephemeral=True)

class LevelModal(discord.ui.Modal):
    def __init__(self, lang="en"):
        super().__init__(title=t(lang, "levelroles.005"))
        self.lang = lang
        self.level_input = discord.ui.TextInput(
            label=t(lang, "levelroles.006"),
            placeholder=t(lang, "levelroles.007"),
            required=True,
            min_length=1,
            max_length=3
        )
        self.add_item(self.level_input)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            level = int(self.level_input.value)
            if level <= 0:
                await interaction.response.send_message(
                    t(L, "levelroles.042"), ephemeral=True)
                return

            view = discord.ui.View()
            view.cog = self.view.cog
            view.add_item(RoleSelect(level, L))

            embed = discord.Embed(
                title=t(L, "levelroles.023"),
                description=t(L, "levelroles.024", v0=level),
                color=0x2b2d31
            )

            await interaction.response.edit_message(embed=embed, view=view)
        except ValueError:
            await interaction.response.send_message(
                t(L, "levelroles.043"), ephemeral=True)

class RoleSelect(discord.ui.RoleSelect):
    def __init__(self, level: int, lang="en"):
        super().__init__(placeholder=t(lang, "levelroles.008"), min_values=1, max_values=1)
        self.level = level
        self.lang = lang

    async def callback(self, interaction: discord.Interaction):
        L = self.lang
        role = self.values[0]
        view = self.view

        config = view.cog._load_config()
        guild_id = str(interaction.guild.id)

        if guild_id not in config:
            config[guild_id] = config["default"].copy()

        config[guild_id]["level_roles"][str(self.level)] = {
            "role_id": role.id,
            "name": role.name
        }
        view.cog._save_config(config)

        # create the progress embed
        embed = discord.Embed(
            title=t(L, "levelroles.009"),
            description=t(L, "levelroles.010", v0=role.mention, v1=self.level),
            color=role.color
        )
        embed.add_field(
            name=t(L, "levelroles.011"),
            value=t(L, "levelroles.012"),
            inline=False
        )

        await interaction.response.edit_message(embed=embed, view=None)
        message = await interaction.original_response()

        try:
            with open("data/message_levels.json", 'r') as f:
                levels_data = json.load(f)

            guild_levels = levels_data.get(str(interaction.guild.id), {})
            members_updated = 0
            roles_added = 0
            total_members = len([m for m in interaction.guild.members if not m.bot])

            for member in interaction.guild.members:
                if not member.bot:
                    member_data = guild_levels.get(str(member.id), {})
                    member_level = member_data.get("level", 0)

                    if member_level >= self.level and role not in member.roles:
                        await member.add_roles(role, reason=t(L, "levelroles.066", v0=self.level))
                        roles_added += 1
                    members_updated += 1

                    if members_updated % 10 == 0:
                        progress = (members_updated / total_members) * 100
                        progress_bar = "█" * int(progress/10) + "░" * (10 - int(progress/10))

                        embed.set_field_at(
                            0,
                               name=t(L, "levelroles.011"),
                               value=t(L, "levelroles.057", v0=progress, v1=progress_bar, v2=members_updated, v3=total_members, v4=roles_added),
                            inline=False
                        )
                        await message.edit(embed=embed)

            embed = discord.Embed(
                title=t(L, "levelroles.025"),
                description=t(L, "levelroles.026", v0=role.mention, v1=self.level),
                color=role.color
            )
            embed.add_field(
                    name=t(L, "levelroles.027"),
                    value=t(L, "levelroles.028", v0=members_updated, v1=total_members, v2=roles_added),
                inline=False
            )

            # ajoute un bouton pour continuer la config
            continue_view = SetupView(view.cog, L)
            await message.edit(embed=embed, view=continue_view)

        except Exception as e:
            error_embed = discord.Embed(
                title=t(L, "levelroles.044"),
                description=t(L, "levelroles.045", v0=str(e)),
                color=0xff0000
            )
            await message.edit(embed=error_embed)

class SetupView(discord.ui.View):
    def __init__(self, cog, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.lang = lang
        translate_view_labels(self, lang, {
            "View Configuration": "levelroles.071",
            "Configure Footer Mention": "levelroles.070",
            "Configure Banner": "levelroles.069",
            "Configure a Role": "levelroles.068",
            "Reset Config": "levelroles.065",
            "Configure a Role": "levelroles.060",
            "Configure Banner": "levelroles.061",
            "Configure Footer Mention": "levelroles.062",
            "View Configuration": "levelroles.063",
            "Reset Config": "levelroles.064",
        })

    @discord.ui.button(label="Configure a Role", style=discord.ButtonStyle.primary, emoji="🎭", row=1)
    async def setup_role(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = LevelModal(self.lang)
        modal.view = self
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Configure Banner", style=discord.ButtonStyle.secondary, emoji="🖼️", row=2)
    async def setup_banner(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        modal = discord.ui.Modal(title=t(L, "levelroles.013"))
        modal.add_item(
            discord.ui.TextInput(
                label=t(L, "levelroles.003"),
                placeholder=t(L, "levelroles.029"),
                required=True
            )
        )

        async def modal_submit(interaction: discord.Interaction):
            banner_url = modal.children[0].value
            config = self.cog._load_config()
            guild_id = str(interaction.guild.id)

            if guild_id not in config:
                config[guild_id] = config["default"].copy()

            config[guild_id]["banner_url"] = banner_url
            self.cog._save_config(config)

            embed = discord.Embed(
                title=t(L, "levelroles.030"),
                description=t(L, "levelroles.031"),
                color=0x2ecc71
            )
            embed.set_image(url=banner_url)

            # recreate the view to continue configuration
            continue_view = SetupView(self.cog, L)
            await interaction.response.edit_message(embed=embed, view=continue_view)

        modal.on_submit = modal_submit
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Configure Footer Mention", style=discord.ButtonStyle.secondary, emoji="👤", row=2)
    async def setup_mention(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        modal = discord.ui.Modal(title=t(L, "levelroles.014"))
        modal.add_item(
            discord.ui.TextInput(
                label=t(L, "levelroles.032"),
                placeholder=t(L, "levelroles.033"),
                required=True
            )
        )

        async def modal_submit(interaction: discord.Interaction):
            try:
                user_id = int(modal.children[0].value)
                user = await interaction.client.fetch_user(user_id)

                config = self.cog._load_config()
                guild_id = str(interaction.guild.id)

                if guild_id not in config:
                    config[guild_id] = config["default"].copy()

                config[guild_id]["footer_mention"] = str(user_id)
                self.cog._save_config(config)

                embed = discord.Embed(
                    title=t(L, "levelroles.046"),
                    description=t(L, "levelroles.047", v0=user.mention),
                    color=0x2ecc71
                )

                # recree la view pour continuer la config
                continue_view = SetupView(self.cog, L)
                await interaction.response.edit_message(embed=embed, view=continue_view)
            except ValueError:
                await interaction.response.send_message(
                    t(L, "levelroles.051"), ephemeral=True)
            except discord.NotFound:
                await interaction.response.send_message(
                    t(L, "levelroles.052"), ephemeral=True)

        modal.on_submit = modal_submit
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="View Configuration", style=discord.ButtonStyle.success, emoji="📋", row=2)
    async def show_config(self, interaction: discord.Interaction, button: discord.ui.Button):
        L = self.lang
        config = self.cog._load_config()
        guild_id = str(interaction.guild.id)

        if guild_id not in config:
            config[guild_id] = config["default"].copy()

        guild_config = config[guild_id]

        embed = discord.Embed(
            title=t(L, "levelroles.015"),
            description=t(L, "levelroles.016"),
            color=0x2b2d31
        )

        if guild_config["banner_url"]:
            embed.set_image(url=guild_config["banner_url"])

        separator = "────────────────────────────────────\n"

        roles_list = []
        sorted_roles = sorted(guild_config["level_roles"].items(), key=lambda x: int(x[0]))
        for level, role_info in sorted_roles:
            role_id = role_info["role_id"]
            if role_id:
                roles_list.append(t(L, "levelroles.034", v0=role_id, v1=level))

        if roles_list:
            embed.description += f"\n\n{separator}" + "\n".join(roles_list)

        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Reset Config", style=discord.ButtonStyle.danger, emoji="🗑️", row=2)
    async def reset_config(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Reset the level roles configuration"""
        L = self.lang
        config = self.cog._load_config()
        guild_id = str(interaction.guild.id)

        if guild_id in config and config[guild_id].get("level_roles"):
            # reset only level roles, keep banner and mention
            config[guild_id]["level_roles"] = {}
            self.cog._save_config(config)

            embed = discord.Embed(
                title=t(L, "levelroles.035"),
                description=t(L, "levelroles.036"),
                color=0x2ecc71
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
        else:
            await interaction.response.send_message(
                t(L, "levelroles.037"),
                ephemeral=True)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        try:
            await self.message.edit(view=self)
        except:
            pass

class LevelRoles(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/levels_config.json"
        self._ensure_config_file()

    def _ensure_config_file(self):
        if not os.path.exists("data"):
            os.makedirs("data")

        if not os.path.exists(self.config_file):
            default_config = {
                "default": {
                    "enabled": True,
                    "banner_url": "",
                    "footer_mention": "",
                    "level_roles": {}
                }
            }
            with open(self.config_file, 'w') as f:
                json.dump(default_config, f, indent=4)

    def _load_config(self):
        with open(self.config_file, 'r') as f:
            return json.load(f)

    def _save_config(self, config):
        with open(self.config_file, 'w') as f:
            json.dump(config, f, indent=4)

    async def check_and_update_roles(self, member, level):
        """Check and update a member's roles based on their level"""
        try:
            config = self._load_config()
            guild_id = str(member.guild.id)

            if guild_id not in config:
                return

            guild_config = config[guild_id]

            # parcourt tous les roles de niveau configures
            for role_level, role_info in guild_config["level_roles"].items():
                role_id = role_info.get("role_id")
                if role_id:
                    role = member.guild.get_role(int(role_id))
                    if role:
                        if int(role_level) <= level:
                            # the member should have this role
                            if role not in member.roles:
                                await member.add_roles(role, reason=t(member.guild, "levelroles.066", v0=role_level))
                        else:
                            # le membre doit pas avoir ce role
                            if role in member.roles:
                                await member.remove_roles(role, reason=t(member.guild, "levelroles.067", v0=role_level))
        except Exception as e:
            print(f"Error while updating roles for {member.name}: {e}")

    @app_commands.command(name="levelroles", description="Display available level roles")
    async def show_roles(self, interaction: discord.Interaction):
        L = get_language(interaction)
        # send a confirmation ephemeral message first
        await interaction.response.send_message(
            t(L, "levelroles.017"), ephemeral=True)

        config = self._load_config()
        guild_id = str(interaction.guild.id)

        if guild_id not in config:
            config[guild_id] = config["default"].copy()

        guild_config = config[guild_id]

        embed = discord.Embed(
            title=t(L, "levelroles.015"),
            description=t(L, "levelroles.016"),
            color=0x2b2d31
        )

        if guild_config["banner_url"]:
            embed.set_image(url=guild_config["banner_url"])

        separator = "────────────────────────────────────\n"

        roles_list = []
        sorted_roles = sorted(guild_config["level_roles"].items(), key=lambda x: int(x[0]))
        for level, role_info in sorted_roles:
            role_id = role_info["role_id"]
            if role_id:
                roles_list.append(t(L, "levelroles.034", v0=role_id, v1=level))

        if roles_list:
            embed.description += f"\n\n{separator}" + "\n".join(roles_list)

        # envoie l'embed comme nouveau message dans le salon
        await interaction.channel.send(embed=embed)

    @app_commands.command(name="levelroles-setup", description="Configure level roles")
    @app_commands.checks.has_permissions(administrator=True)
    async def setup_level_roles(self, interaction: discord.Interaction):
        """Configure level roles interactively"""
        L = get_language(interaction)
        embed = discord.Embed(
            title=t(L, "levelroles.018"),
            description=t(L, "levelroles.019"),
            color=0x2b2d31
        )

        view = SetupView(self, L)

        # log the action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="levelroles_setup",
                target="Configuration",
                details=t(L, "levelroles.048")
            )
        except:
            pass

        await interaction.response.send_message(embed=embed, view=view)
        view.message = await interaction.original_response()

    @commands.Cog.listener()
    async def on_ready(self):
        """Check all members' roles on startup"""
        print("🔄 Checking level roles...")
        try:
            with open("data/message_levels.json", 'r') as f:
                levels_data = json.load(f)

            for guild in self.bot.guilds:
                guild_levels = levels_data.get(str(guild.id), {})
                for member in guild.members:
                    if not member.bot:
                        member_data = guild_levels.get(str(member.id), {})
                        member_level = member_data.get("level", 0)
                        await self.check_and_update_roles(member, member_level)
            print("✅ Role check completed")
        except Exception as e:
            print(f"❌ Error while checking roles: {e}")

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or not message.guild:
            return

        L = get_language(message.guild)
        try:
            with open("data/message_levels.json", 'r') as f:
                levels_data = json.load(f)

            guild_levels = levels_data.get(str(message.guild.id), {})
            member_data = guild_levels.get(str(message.author.id), {})
            old_level = member_data.get("level", 0)

            # attend un peu que le systeme de niveau se mette a jour
            await asyncio.sleep(0.5)

            # reload the data to see if the level changed
            with open("data/message_levels.json", 'r') as f:
                levels_data = json.load(f)

            guild_levels = levels_data.get(str(message.guild.id), {})
            member_data = guild_levels.get(str(message.author.id), {})
            new_level = member_data.get("level", 0)

            # si le niveau a augmente
            if new_level > old_level:
                # check and update roles
                roles_before = set(message.author.roles)
                await self.check_and_update_roles(message.author, new_level)
                roles_after = set(message.author.roles)

                # si les roles ont change, on envoie un message
                roles_added = roles_after - roles_before
                roles_removed = roles_before - roles_after

                if roles_added or roles_removed:
                    embed = discord.Embed(
                        title=t(L, "levelroles.053"),
                        description=t(L, "levelroles.054", v0=message.author.mention, v1=new_level),
                        color=0x2ecc71
                    )

                    if roles_added:
                        role_mentions = [role.mention for role in roles_added]
                        embed.add_field(
                            name=t(L, "levelroles.058"),
                            value="\n".join(role_mentions),
                            inline=False
                        )

                    if roles_removed:
                        role_mentions = [role.mention for role in roles_removed]
                        embed.add_field(
                            name=t(L, "levelroles.059"),
                            value="\n".join(role_mentions),
                            inline=False
                        )

                    try:
                        await message.channel.send(embed=embed)
                    except discord.Forbidden:
                        pass  # ignore if the bot lacks permission to send messages

        except Exception as e:
            print(f"Error while checking roles after leveling up: {e}")

    @app_commands.command(name="levelroles-check", description="Force a level role check for all members")
    @app_commands.checks.has_permissions(administrator=True)
    async def force_check_roles(self, interaction: discord.Interaction):
        """Force a role check for all members via the leaderboard"""
        L = get_language(interaction)
        # check que le user est admin
        if not interaction.user.guild_permissions.administrator:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "levelroles.038"),
                color=0xe74c3c
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # create the initial embed
        embed = discord.Embed(
            title=t(L, "levelroles.020"),
            description=t(L, "levelroles.021"),
            color=0x2b2d31
        )
        await interaction.response.send_message(embed=embed)
        message = await interaction.original_response()

        try:
            # charge les donnees de niveau
            with open("data/message_levels.json", 'r') as f:
                levels_data = json.load(f)

            guild_levels = levels_data.get(str(interaction.guild.id), {})

            # build the sorted leaderboard
            leaderboard = []
            for member_id, data in guild_levels.items():
                try:
                    member = interaction.guild.get_member(int(member_id))
                    if member and not member.bot:
                        leaderboard.append((member, data.get("level", 0)))
                except:
                    continue

            # trie le leaderboard par niveau
            leaderboard.sort(key=lambda x: x[1], reverse=True)

            members_updated = 0
            roles_added = 0
            roles_removed = 0
            total_members = len(leaderboard)

            # update the embed to show the check has started
            embed.description = t(L, "levelroles.001", v0=total_members)
            await message.edit(embed=embed)

            # check chaque membre du leaderboard
            for member, level in leaderboard:
                try:
                    # count roles before
                    roles_before = set(member.roles)

                    # met a jour les roles
                    await self.check_and_update_roles(member, level)

                    # count changes
                    roles_after = set(member.roles)
                    roles_added += len(roles_after - roles_before)
                    roles_removed += len(roles_before - roles_after)

                    members_updated += 1

                    # met a jour l'embed tous les 5 membres
                    if members_updated % 5 == 0:
                        progress = (members_updated / total_members) * 100
                        progress_bar = "█" * int(progress/10) + "░" * (10 - int(progress/10))

                        embed.description = t(L, "levelroles.049", v0=progress, v1=progress_bar, v2=members_updated, v3=total_members, v4=roles_added, v5=roles_removed, v6=member.name, v7=level)
                        await message.edit(embed=embed)
                except Exception as e:
                    print(f"Error for member {member.name}: {e}")
                    continue

            # final embed with statistics
            embed = discord.Embed(
                title=t(L, "levelroles.039"),
                description=t(L, "levelroles.040", v0=members_updated, v1=total_members, v2=roles_added, v3=roles_removed),
                color=0x2ecc71,
                timestamp=discord.utils.utcnow()
            )
            embed.set_footer(text=t(L, "levelroles.041", v0=interaction.user.name))

            # log l'action
            try:
                await self.bot.log_bot_action(
                    guild=interaction.guild,
                    user=interaction.user,
                    action="levelroles_check",
                    target=t(L, "levelroles.055", v0=members_updated),
                    details=t(L, "levelroles.056", v0=members_updated, v1=roles_added, v2=roles_removed)
                )
            except:
                pass

            await message.edit(embed=embed)

        except Exception as e:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "levelroles.050", v0=str(e)),
                color=0xe74c3c
            )
            await message.edit(embed=embed)

async def setup(bot):
    await bot.add_cog(LevelRoles(bot))
