import discord
from discord import app_commands
from discord.ext import commands
import json
import os
import asyncio
from datetime import datetime, timedelta
import math
import random
import time

from i18n import get_language, t, translate_view_labels

class LeaderboardView(discord.ui.View):
    def __init__(self, users_data, type_name, lang="en"):
        super().__init__(timeout=300) # 5 minutes
        self.users_data = users_data
        self.type_name = type_name
        self.lang = lang
        self.current_page = 0
        self.users_per_page = 10
        self.max_pages = max(1, (len(users_data) + self.users_per_page - 1) // self.users_per_page)

        # traduit les labels declares avec des decorateurs
        translate_view_labels(self, lang, {
            "◀️ Previous": "levels.059",
            "Next ▶️": "levels.060",
        })

        # disable buttons if not needed
        if self.max_pages <= 1:
            self.previous_button.disabled = True
            self.next_button.disabled = True

        self.update_buttons()

    def update_buttons(self):
        """Update button states"""
        self.previous_button.disabled = self.current_page <= 0
        self.next_button.disabled = self.current_page >= self.max_pages - 1

    def get_current_embed(self):
        """Generate the embed for the current page"""
        L = self.lang
        start_idx = self.current_page * self.users_per_page
        end_idx = start_idx + self.users_per_page
        current_users = self.users_data[start_idx:end_idx]

        type_names = {
            "messages": t(L, "help_optimized.104"),
            "voice": t(L, "levels.001"),
            "total": t(L, "levels.002"),
        }
        embed = discord.Embed(
            title=t(L, "levels.005", v0=type_names[self.type_name]),
            description=t(L, "levels.006", v0=self.current_page + 1, v1=self.max_pages),
            color=discord.Color.gold()
        )

        description = ""
        for i, (member, score, secondary) in enumerate(current_users):
            position = start_idx + i + 1
            if position <= 3:
                medal = ["🥇", "🥈", "🥉"][position - 1]
            else:
                medal = f"**{position}.**"
            level_word = t(L, "levels.003")
            xp_word = "XP"
            description += f"{medal} {member.mention} - {level_word} **{score}** ({secondary:,} {xp_word})\n"

        embed.description = description
        embed.set_footer(text=t(L, "levels.007", v0=len(self.users_data)))
        return embed

    @discord.ui.button(label="◀️ Previous", style=discord.ButtonStyle.gray)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 0:
            self.current_page -= 1
            self.update_buttons()
            embed = self.get_current_embed()
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Next ▶️", style=discord.ButtonStyle.gray)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page < self.max_pages - 1:
            self.current_page += 1
            self.update_buttons()
            embed = self.get_current_embed()
            await interaction.response.edit_message(embed=embed, view=self)

    async def on_timeout(self):
        """Called when the view times out"""
        for item in self.children:
            item.disabled = True

class LevelsSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.data_folder = "data"
        self.message_levels_file = os.path.join(self.data_folder, "message_levels.json")
        self.voice_levels_file = os.path.join(self.data_folder, "voice_levels.json")
        self.levels_config_file = os.path.join(self.data_folder, "levels_config.json")
        self.voice_sessions = {} # stockage temporaire des sessions vocales

        # create the data folder if it doesn't exist
        if not os.path.exists(self.data_folder):
            os.makedirs(self.data_folder)

        # init les fichiers JSON s'ils existent pas
        self._init_json_files()

    def _init_json_files(self):
        """Initialize JSON files if they don't exist"""
        if not os.path.exists(self.message_levels_file):
            with open(self.message_levels_file, 'w') as f:
                json.dump({}, f)

        if not os.path.exists(self.voice_levels_file):
            with open(self.voice_levels_file, 'w') as f:
                json.dump({}, f)

        if not os.path.exists(self.levels_config_file):
            with open(self.levels_config_file, 'w') as f:
                json.dump({}, f)

    def _load_data(self, file_path):
        """Load data from a JSON file"""
        try:
            with open(file_path, 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _save_data(self, data, file_path):
        """Save data to a JSON file"""
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=4)

    def _calculate_level(self, xp):
        """Calculate level based on XP (formula: level = sqrt(XP / 100))"""
        return int(math.sqrt(xp / 100))

    def _xp_for_level(self, level):
        """Calculate XP required for a given level"""
        return level * level * 100

    def _xp_for_next_level(self, current_xp):
        """Calculate XP needed for the next level"""
        current_level = self._calculate_level(current_xp)
        next_level = current_level + 1
        return self._xp_for_level(next_level) - current_xp

    def _is_levels_enabled(self, guild_id):
        """Check if the levels system is enabled for a guild"""
        config = self._load_data(self.levels_config_file)
        guild_id = str(guild_id)
        return config.get(guild_id, {}).get("enabled", True) # enabled by default

    def _set_levels_enabled(self, guild_id, enabled):
        """Enable/disable the levels system for a guild"""
        config = self._load_data(self.levels_config_file)
        guild_id = str(guild_id)
        if guild_id not in config:
            config[guild_id] = {}
        config[guild_id]["enabled"] = enabled
        self._save_data(config, self.levels_config_file)

    def _cleanup_voice_sessions(self, guild_id):
        """Clean up voice sessions for a guild"""
        guild = self.bot.get_guild(int(guild_id))
        if not guild:
            return

        # recup les users actuellement en vocal
        users_in_voice = set()
        for channel in guild.voice_channels:
            for member in channel.members:
                users_in_voice.add(str(member.id))

        # remove sessions for users no longer in voice
        sessions_to_remove = []
        for user_id in self.voice_sessions:
            if user_id not in users_in_voice:
                sessions_to_remove.append(user_id)

        for user_id in sessions_to_remove:
            del self.voice_sessions[user_id]

    async def _check_level_roles(self, member: discord.Member, new_level: int):
        """Check and update roles after a level change"""
        try:
            levelroles_cog = self.bot.get_cog('LevelRoles')
            if levelroles_cog:
                await levelroles_cog.check_and_update_roles(member, new_level)
        except Exception as e:
            print(f"Error while checking level roles: {e}")

    async def _update_level(self, member: discord.Member, guild_id: str, member_id: str, data: dict, old_level: int, message_channel = None):
        """Update level and check roles"""
        # calcule le nouveau niveau
        xp = data["xp"]
        new_level = 0
        xp_needed = 100

        while xp >= xp_needed:
            new_level += 1
            xp -= xp_needed
            xp_needed += 50

        # update the level
        data["level"] = new_level

        # si le niveau change, on envoie un message et on check les roles
        if new_level > old_level:
            level_message = t(get_language(member.guild), "levels.004", v0=member.mention, v1=new_level)

            try:
                # use the message channel if available, otherwise the system channel or the first text channel
                channel = message_channel or member.guild.system_channel or member.guild.text_channels[0]
                await channel.send(level_message)

                # check et update les roles
                await self._check_level_roles(member, new_level)
            except discord.Forbidden:
                pass

        return new_level

    async def _clean_inactive_members(self, guild_id: str, guild):
        """Clean data of members who are no longer on the server"""
        try:
            # clean message data
            message_data = self._load_data(self.message_levels_file)
            if guild_id in message_data:
                members_to_remove = []
                for member_id in message_data[guild_id]:
                    if not guild.get_member(int(member_id)):
                        members_to_remove.append(member_id)

                for member_id in members_to_remove:
                    del message_data[guild_id][member_id]

                self._save_data(message_data, self.message_levels_file)

            # clean les donnees vocales
            voice_data = self._load_data(self.voice_levels_file)
            if guild_id in voice_data:
                members_to_remove = []
                for member_id in voice_data[guild_id]:
                    if not guild.get_member(int(member_id)):
                        members_to_remove.append(member_id)

                for member_id in members_to_remove:
                    del voice_data[guild_id][member_id]

                self._save_data(voice_data, self.voice_levels_file)

        except Exception as e:
            print(f"Error while cleaning data: {e}")

    @commands.Cog.listener()
    async def on_ready(self):
        """Clean data on bot startup"""
        print("🧹 Cleaning level data...")
        for guild in self.bot.guilds:
            await self._clean_inactive_members(str(guild.id), guild)
        print("✅ Cleanup finished")

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        """Clean data when a member leaves the server"""
        guild_id = str(member.guild.id)
        member_id = str(member.id)

        try:
                # clean message data
            message_data = self._load_data(self.message_levels_file)
            if guild_id in message_data and member_id in message_data[guild_id]:
                del message_data[guild_id][member_id]
                self._save_data(message_data, self.message_levels_file)

            # clean les donnees vocales
            voice_data = self._load_data(self.voice_levels_file)
            if guild_id in voice_data and member_id in voice_data[guild_id]:
                del voice_data[guild_id][member_id]
                self._save_data(voice_data, self.voice_levels_file)

        except Exception as e:
            print(f"Error while cleaning member data: {e}")

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or not message.guild:
            return

        # CHANGEMENT IMPORTANT : check si le systeme de niveaux est active
        if not self._is_levels_enabled(message.guild.id):
            return

        current_time = time.time()
        guild_id = str(message.guild.id)
        member_id = str(message.author.id)

        try:
            with open(self.message_levels_file, 'r') as f:
                levels_data = json.load(f)

            if guild_id not in levels_data:
                levels_data[guild_id] = {}

            if member_id not in levels_data[guild_id]:
                levels_data[guild_id][member_id] = {
                    "xp": 0,
                    "level": 0,
                    "messages": 0,
                    "last_message": 0
                }

            user_data = levels_data[guild_id][member_id]

            # check cooldown
            if current_time - user_data.get("last_message", 0) >= 60:
                # ajoute l'XP
                xp_gain = random.randint(15, 25)
                user_data["xp"] += xp_gain
                user_data["messages"] += 1
                user_data["last_message"] = current_time

                old_level = user_data["level"]

                # update level and check roles, passing the message channel
                await self._update_level(message.author, guild_id, member_id, user_data, old_level, message.channel)

                with open(self.message_levels_file, 'w') as f:
                    json.dump(levels_data, f, indent=4)

        except Exception as e:
            print(f"Error while updating levels: {e}")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        """Handle voice XP"""
        if member.bot:
            return

        user_id = str(member.id)
        guild_id = str(member.guild.id)
        current_time = datetime.now().timestamp()

        # si le user rejoint un salon vocal
        if after.channel and not before.channel:
            # start a session only if the system is enabled
            if self._is_levels_enabled(member.guild.id):
                self.voice_sessions[user_id] = current_time

        # si le user quitte un salon vocal
        elif before.channel and not after.channel:
            if user_id in self.voice_sessions:
                # calculate the session duration even if the system is disabled now
                session_duration = current_time - self.voice_sessions[user_id]

                # mais on donne l'XP seulement si le systeme est actif
                if self._is_levels_enabled(member.guild.id):
                    await self._add_voice_xp(member, session_duration)

                # always clear the session
                del self.voice_sessions[user_id]

        # si le user change de salon vocal
        elif before.channel and after.channel:
            # update the timestamp only if the system is enabled
            if user_id in self.voice_sessions and self._is_levels_enabled(member.guild.id):
                self.voice_sessions[user_id] = current_time

    async def _add_voice_xp(self, member, duration_seconds):
        """Add XP based on voice time"""
        if duration_seconds < 60:  # minimum 1 minute pour gagner de l'XP
            return

        user_id = str(member.id)
        guild_id = str(member.guild.id)

        try:
            # load voice levels data
            data = self._load_data(self.voice_levels_file)

            if guild_id not in data:
                data[guild_id] = {}

            if user_id not in data[guild_id]:
                data[guild_id][user_id] = {
                    "xp": 0,
                    "level": 0,
                    "voice_time": 0
                }

            user_data = data[guild_id][user_id]

            # calcule l'XP vocal (1 XP par minute)
            minutes = duration_seconds / 60
            xp_gain = int(minutes)

            # update the data
            old_level = user_data["level"]
            user_data["xp"] += xp_gain
            user_data["voice_time"] = user_data.get("voice_time", 0) + duration_seconds
            user_data["level"] = self._calculate_level(user_data["xp"])

            # logs de debug
            print(f"🎙️ Voice update for {member.name}:")
            print(f"  ⏱️ Session duration: {int(minutes)} minutes")
            print(f"  📊 XP gained: {xp_gain}")
            print(f"  ⌛ Total time: {int(user_data['voice_time'] / 60)} minutes")

            # save the data
            self._save_data(data, self.voice_levels_file)

            # check si le user a level up
            if user_data["level"] > old_level:
                print(f"  🎉 New voice level: {old_level} → {user_data['level']}")

        except Exception as e:
            print(f"❌ Error updating voice time for {member.name}: {e}")

    @app_commands.command(name="level", description="Show your level or another user's level")
    @app_commands.describe(user="The user to display the level for")
    async def level(self, interaction: discord.Interaction, user: discord.Member = None):
        """Show a user's levels"""
        L = get_language(interaction)
        target = user or interaction.user
        user_id = str(target.id)
        guild_id = str(interaction.guild.id)

        # load the data
        message_data = self._load_data(self.message_levels_file)
        voice_data = self._load_data(self.voice_levels_file)

        # donnees messages
        msg_user_data = message_data.get(guild_id, {}).get(user_id, {"xp": 0, "level": 0, "messages": 0})

        # voice data
        voice_user_data = voice_data.get(guild_id, {}).get(user_id, {"xp": 0, "level": 0, "voice_time": 0})

        embed = discord.Embed(
            title=t(L, "levels.008", v0=target.display_name),
            color=discord.Color.green()
        )
        embed.set_thumbnail(url=target.display_avatar.url)

        # niveau messages
        msg_xp_needed = self._xp_for_next_level(msg_user_data["xp"])
        embed.add_field(
            name=t(L, "levels.009"),
            value=t(L, "levels.010", v0=msg_user_data['level'], v1=msg_user_data['xp'], v2=msg_xp_needed, v3=msg_user_data['messages']),
            inline=True
        )

        # voice level
        voice_xp_needed = self._xp_for_next_level(voice_user_data["xp"])
        voice_time = voice_user_data.get("voice_time", 0)

        # calcule heures et minutes
        total_minutes = int(voice_time / 60)
        hours = total_minutes // 60
        minutes = total_minutes % 60

        embed.add_field(
            name=t(L, "levels.011"),
            value=t(L, "levels.012", v0=voice_user_data['level'], v1=voice_user_data['xp'], v2=voice_xp_needed, v3=hours, v4=minutes),
            inline=True
        )

        # combined level
        total_level = msg_user_data['level'] + voice_user_data['level']
        embed.add_field(
            name=t(L, "levels.013"),
            value=t(L, "levels.014", v0=total_level, v1=msg_user_data['level'], v2=voice_user_data['level']),
            inline=False
        )

        # log l'action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="level_check",
                target=target.display_name,
                details=t(L, "levels.061", v0=target.display_name, v1=total_level, v2=msg_user_data['level'], v3=voice_user_data['level'])
            )
        except:
            pass

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="leaderboard", description="Show the levels leaderboard")
    @app_commands.describe(type="Type of leaderboard to show")
    @app_commands.choices(type=[
        app_commands.Choice(name="Messages", value="messages"),
        app_commands.Choice(name="Voice", value="voice"),
        app_commands.Choice(name="Total", value="total")
    ])
    async def leaderboard(self, interaction: discord.Interaction, type: app_commands.Choice[str] = None):
        """Show the levels leaderboard"""
        L = get_language(interaction)
        try:
            # defer response to allow loading
            await interaction.response.defer(thinking=True)

            leaderboard_type = type.value if type else "total"
            guild_id = str(interaction.guild.id)

            # charge les donnees
            message_data = self._load_data(self.message_levels_file).get(guild_id, {})
            voice_data = self._load_data(self.voice_levels_file).get(guild_id, {})

            # create the list of users
            users = []
            all_user_ids = set(message_data.keys()) | set(voice_data.keys())

            for user_id in all_user_ids:
                try:
                    member = interaction.guild.get_member(int(user_id))
                    if not member:
                        try:
                            member = await interaction.guild.fetch_member(int(user_id))
                        except discord.NotFound:
                            # le user a quitte le serv, on le skip
                            continue
                        except Exception as e:
                            print(f"Error loading member {user_id}: {e}")
                            continue

                    if not member or member.bot:
                        continue

                    msg_data = message_data.get(user_id, {"level": 0, "xp": 0})
                    voice_user_data = voice_data.get(user_id, {"level": 0, "xp": 0})

                    if leaderboard_type == "messages":
                        score = msg_data["level"]
                        secondary = msg_data["xp"]
                    elif leaderboard_type == "voice":
                        score = voice_user_data["level"]
                        secondary = voice_user_data["xp"]
                    else: # total des points
                        score = msg_data["level"] + voice_user_data["level"]
                        secondary = msg_data["xp"] + voice_user_data["xp"]

                    users.append((member, score, secondary))

                except Exception as e:
                    print(f"Error processing user {user_id}: {e}")
                    continue

            # trie par score, puis par XP
            users.sort(key=lambda x: (x[1], x[2]), reverse=True)

            if not users:
                await interaction.followup.send(
                    t(L, "levels.046"), ephemeral=True)
                return

            # create the view with pagination
            view = LeaderboardView(users, leaderboard_type, L)
            embed = view.get_current_embed()

            # log l'action
            try:
                await self.bot.log_bot_action(
                    guild=interaction.guild,
                    user=interaction.user,
                    action="leaderboard",
                    target=f"Leaderboard {leaderboard_type}",
                    details=t(L, "levels.062", v0=leaderboard_type, v1=len(users))
                )
            except:
                pass

            await interaction.followup.send(embed=embed, view=view)

        except Exception as e:
            print(f"Error in leaderboard: {e}")
            await interaction.followup.send(
                t(L, "levels.047", v0=e),
                ephemeral=True)

    @app_commands.command(name="resetlevels", description="Reset levels (Admin only)")
    @app_commands.describe(
        type="Type of levels to reset",
        user="Specific user to reset (optional)"
    )
    @app_commands.choices(type=[
        app_commands.Choice(name="Messages", value="messages"),
        app_commands.Choice(name="Voice", value="voice"),
        app_commands.Choice(name="Both", value="both")
    ])
    async def reset_levels(self, interaction: discord.Interaction, type: app_commands.Choice[str], user: discord.Member = None):
        """Reset levels (Admin only)"""
        L = get_language(interaction)
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                t(L, "levels.030"), ephemeral=True)
            return

        guild_id = str(interaction.guild.id)

        if user:
            # reset for a specific user
            user_id = str(user.id)
            old_levels = {}

            if type.value in ["messages", "both"]:
                message_data = self._load_data(self.message_levels_file)
                if guild_id in message_data and user_id in message_data[guild_id]:
                    old_levels["messages"] = message_data[guild_id][user_id].get("level", 0)
                    message_data[guild_id][user_id] = {
                        "xp": 0,
                        "level": 0,
                        "messages": 0,
                        "last_message": 0
                    }
                    self._save_data(message_data, self.message_levels_file)

            if type.value in ["voice", "both"]:
                voice_data = self._load_data(self.voice_levels_file)
                if guild_id in voice_data and user_id in voice_data[guild_id]:
                    old_levels["voice"] = voice_data[guild_id][user_id].get("level", 0)
                    voice_data[guild_id][user_id] = {
                        "xp": 0,
                        "level": 0,
                        "voice_time": 0
                    }
                    self._save_data(voice_data, self.voice_levels_file)

            # cree un embed de resultat
            embed = discord.Embed(
                title=t(L, "levels.031"),
                description=t(L, "levels.032", v0=user.mention),
                color=discord.Color.green()
            )

            if "messages" in old_levels:
                embed.add_field(
                    name=t(L, "levels.048"),
                    value=t(L, "levels.049", v0=old_levels['messages']),
                    inline=True
                )

            if "voice" in old_levels:
                embed.add_field(
                    name=t(L, "levels.001"),
                    value=t(L, "levels.049", v0=old_levels['voice']),
                    inline=True
                )

            # check roles after the reset
            await self._check_level_roles(user, 0)

            # log l'action
            try:
                level_types = []
                if "messages" in old_levels:
                    level_types.append(t(L, "levels.050", v0=old_levels['messages']))
                if "voice" in old_levels:
                    level_types.append(t(L, "levels.051", v0=old_levels['voice']))

                await self.bot.log_bot_action(
                    guild=interaction.guild,
                    user=interaction.user,
                    action="reset_levels",
                    target=user.display_name,
                    details=t(L, "levels.058", v0=user.display_name, v1=', '.join(level_types))
                )
            except:
                pass

            await interaction.response.send_message(embed=embed, ephemeral=True)

        else:
            # reset for the entire server
            if type.value in ["messages", "both"]:
                message_data = self._load_data(self.message_levels_file)
                if guild_id in message_data:
                    # sauvegarde les anciens niveaux pour check les roles
                    old_levels = {member_id: data.get("level", 0) for member_id, data in message_data[guild_id].items()}

                    # reset the data
                    message_data[guild_id] = {}
                    self._save_data(message_data, self.message_levels_file)

                    # check les roles de chaque membre
                    for member_id, old_level in old_levels.items():
                        try:
                            member = interaction.guild.get_member(int(member_id))
                            if member:
                                await self._check_level_roles(member, 0) # level 0 after reset
                        except:
                            continue

            if type.value in ["voice", "both"]:
                voice_data = self._load_data(self.voice_levels_file)
                if guild_id in voice_data:
                    voice_data[guild_id] = {}
                    self._save_data(voice_data, self.voice_levels_file)

            # log l'action
            try:
                await self.bot.log_bot_action(
                    guild=interaction.guild,
                    user=interaction.user,
                    action="reset_levels_server",
                    target="All members",
                    details=t(L, "levels.063", v0=type.name.lower())
                )
            except:
                pass

            await interaction.response.send_message(
                t(L, "levels.033", v0=type.name.lower()),
                ephemeral=True)

    @app_commands.command(name="givexp", description="Give XP to a user (Admin only)")
    @app_commands.describe(
        user="The user to grant XP to",
        type="Type of XP to grant",
        amount="Amount of XP to grant"
    )
    @app_commands.choices(type=[
        app_commands.Choice(name="Messages", value="messages"),
        app_commands.Choice(name="Voice", value="voice"),
        app_commands.Choice(name="Both", value="both")
    ])
    async def give_xp(self, interaction: discord.Interaction, user: discord.Member, type: app_commands.Choice[str], amount: int):
        """Give XP to a user (Admin only)"""
        L = get_language(interaction)
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                t(L, "levels.030"), ephemeral=True)
            return

        if amount <= 0:
            await interaction.response.send_message(
                t(L, "levels.034"), ephemeral=True)
            return

        if amount > 10000:
            await interaction.response.send_message(
                t(L, "levels.035"), ephemeral=True)
            return

        user_id = str(user.id)
        guild_id = str(interaction.guild.id)
        xp_type = type.value

        # variables for tracking changes
        msg_old_level = 0
        voice_old_level = 0
        msg_new_level = 0
        voice_new_level = 0

        # donne l'XP des messages
        if xp_type in ["messages", "both"]:
            message_data = self._load_data(self.message_levels_file)
            if guild_id not in message_data:
                message_data[guild_id] = {}

            if user_id not in message_data[guild_id]:
                message_data[guild_id][user_id] = {
                    "xp": 0,
                    "level": 0,
                    "messages": 0,
                    "last_message": 0
                }

            user_data = message_data[guild_id][user_id]
            msg_old_level = user_data["level"]
            user_data["xp"] += amount
            user_data["level"] = self._calculate_level(user_data["xp"])
            msg_new_level = user_data["level"]

            self._save_data(message_data, self.message_levels_file)

            # if the level changed, check roles
            if msg_new_level > msg_old_level:
                await self._check_level_roles(user, msg_new_level)

        # donne l'XP vocal
        if xp_type in ["voice", "both"]:
            voice_data = self._load_data(self.voice_levels_file)
            if guild_id not in voice_data:
                voice_data[guild_id] = {}

            if user_id not in voice_data[guild_id]:
                voice_data[guild_id][user_id] = {
                    "xp": 0,
                    "level": 0,
                    "voice_time": 0
                }

            user_data = voice_data[guild_id][user_id]
            voice_old_level = user_data["level"]
            user_data["xp"] += amount
            user_data["level"] = self._calculate_level(user_data["xp"])
            voice_new_level = user_data["level"]

            self._save_data(voice_data, self.voice_levels_file)

            # if the level changed, check roles
            if voice_new_level > voice_old_level:
                await self._check_level_roles(user, voice_new_level)

        # cree l'embed de confirmation
        embed = discord.Embed(
            title=t(L, "levels.015"),
            description=t(L, "levels.016", v0=amount, v1=type.name.lower(), v2=user.mention),
            color=discord.Color.green()
        )

        # add information about level changes
        if xp_type in ["messages", "both"] and msg_new_level > msg_old_level:
            embed.add_field(
                name=t(L, "levels.036"),
                value=t(L, "levels.037", v0=msg_old_level, v1=msg_new_level),
                inline=True
            )

        if xp_type in ["voice", "both"] and voice_new_level > voice_old_level:
            embed.add_field(
                name=t(L, "levels.038"),
                value=t(L, "levels.037", v0=voice_old_level, v1=voice_new_level),
                inline=True
            )

        embed.set_footer(text=t(L, "levels.017", v0=interaction.user.display_name))

        # log l'action
        try:
            level_changes = []
            if xp_type in ["messages", "both"] and msg_new_level > msg_old_level:
                level_changes.append(t(L, "levels.039", v0=msg_old_level, v1=msg_new_level))
            if xp_type in ["voice", "both"] and voice_new_level > voice_old_level:
                level_changes.append(t(L, "levels.040", v0=voice_old_level, v1=voice_new_level))

            changes_text = t(L, "levels.018", v0=', '.join(level_changes)) if level_changes else ""

            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="give_xp",
                target=user.display_name,
                details=t(L, "levels.052", v0=amount, v1=type.name.lower(), v2=user.display_name, v3=changes_text)
            )
        except:
            pass

        await interaction.response.send_message(embed=embed)

        # notify the user via dm if possible
        try:
            dm_embed = discord.Embed(
                title=t(L, "levels.041"),
                description=t(L, "levels.042", v0=amount, v1=type.name.lower(), v2=interaction.guild.name),
                color=discord.Color.gold()
            )

            if xp_type in ["messages", "both"] and msg_new_level > msg_old_level:
                dm_embed.add_field(
                    name=t(L, "levels.053"),
                    value=t(L, "levels.054", v0=msg_new_level),
                    inline=True
                )

            if xp_type in ["voice", "both"] and voice_new_level > voice_old_level:
                dm_embed.add_field(
                    name=t(L, "levels.038"),
                    value=t(L, "levels.054", v0=voice_new_level),
                    inline=True
                )

            await user.send(embed=dm_embed)
        except discord.Forbidden:
            pass # le user a les DM desactives

    @app_commands.command(name="removexp", description="Remove XP from a user (Admin only)")
    @app_commands.describe(
        user="The user to remove XP from",
        type="Type of XP to remove",
        amount="Amount of XP to remove"
    )
    @app_commands.choices(type=[
        app_commands.Choice(name="Messages", value="messages"),
        app_commands.Choice(name="Voice", value="voice"),
        app_commands.Choice(name="Both", value="both")
    ])
    async def remove_xp(self, interaction: discord.Interaction, user: discord.Member, type: app_commands.Choice[str], amount: int):
        """Remove XP from a user (Admin only)"""
        L = get_language(interaction)
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                t(L, "levels.030"), ephemeral=True)
            return

        if amount <= 0:
            await interaction.response.send_message(
                t(L, "levels.034"), ephemeral=True)
            return

        user_id = str(user.id)
        guild_id = str(interaction.guild.id)
        xp_type = type.value

        # variables for tracking changes
        msg_old_level = 0
        voice_old_level = 0
        msg_new_level = 0
        voice_new_level = 0

        # enleve l'XP des messages
        if xp_type in ["messages", "both"]:
            message_data = self._load_data(self.message_levels_file)
            if guild_id in message_data and user_id in message_data[guild_id]:
                user_data = message_data[guild_id][user_id]
                msg_old_level = user_data["level"]
                user_data["xp"] = max(0, user_data["xp"] - amount) # don't go below 0
                user_data["level"] = self._calculate_level(user_data["xp"])
                msg_new_level = user_data["level"]
                self._save_data(message_data, self.message_levels_file)

        # enleve l'XP vocal
        if xp_type in ["voice", "both"]:
            voice_data = self._load_data(self.voice_levels_file)
            if guild_id in voice_data and user_id in voice_data[guild_id]:
                user_data = voice_data[guild_id][user_id]
                voice_old_level = user_data["level"]
                user_data["xp"] = max(0, user_data["xp"] - amount) # don't go below 0
                user_data["level"] = self._calculate_level(user_data["xp"])
                voice_new_level = user_data["level"]
                self._save_data(voice_data, self.voice_levels_file)

        # cree l'embed de confirmation
        embed = discord.Embed(
            title=t(L, "levels.019"),
            description=t(L, "levels.020", v0=amount, v1=type.name.lower(), v2=user.mention),
            color=discord.Color.orange()
        )

        # add information about level changes
        if xp_type in ["messages", "both"] and msg_new_level < msg_old_level:
            embed.add_field(
                name=t(L, "levels.043"),
                value=t(L, "levels.037", v0=msg_old_level, v1=msg_new_level),
                inline=True
            )

        if xp_type in ["voice", "both"] and voice_new_level < voice_old_level:
            embed.add_field(
                name=t(L, "levels.044"),
                value=t(L, "levels.037", v0=voice_old_level, v1=voice_new_level),
                inline=True
            )

        embed.set_footer(text=t(L, "levels.021", v0=interaction.user.display_name))

        # log l'action
        try:
            level_changes = []
            if xp_type in ["messages", "both"] and msg_new_level < msg_old_level:
                level_changes.append(t(L, "levels.039", v0=msg_old_level, v1=msg_new_level))
            if xp_type in ["voice", "both"] and voice_new_level < voice_old_level:
                level_changes.append(t(L, "levels.040", v0=voice_old_level, v1=voice_new_level))

            changes_text = t(L, "levels.018", v0=', '.join(level_changes)) if level_changes else ""

            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="remove_xp",
                target=user.display_name,
                details=t(L, "levels.055", v0=amount, v1=type.name.lower(), v2=user.display_name, v3=changes_text)
            )
        except:
            pass

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="levels-enable", description="Enable the levels system")
    async def enable_levels(self, interaction: discord.Interaction):
        L = get_language(interaction)
        # check permissions
        if not interaction.user.guild_permissions.manage_guild:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "levels.045"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        guild_id = interaction.guild.id
        self._set_levels_enabled(guild_id, True)

        embed = discord.Embed(
            title=t(L, "levels.022"),
            description=t(L, "levels.023"),
            color=0x00ff00
        )
        embed.add_field(
            name=t(L, "levels.024"),
            value=t(L, "levels.025"),
            inline=False)

        # log l'action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="levels_enable",
                target="Levels system",
                details=t(L, "levels.056")
            )
        except:
            pass

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="levels-disable", description="Disable the levels system")
    async def disable_levels(self, interaction: discord.Interaction):
        L = get_language(interaction)
        # check permissions
        if not interaction.user.guild_permissions.manage_guild:
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "levels.045"),
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        guild_id = interaction.guild.id
        self._set_levels_enabled(guild_id, False)

        embed = discord.Embed(
            title=t(L, "levels.026"),
            description=t(L, "levels.027"),
            color=0xff9500
        )
        embed.add_field(
            name=t(L, "levels.028"),
            value=t(L, "levels.029"),
            inline=False)

        # log l'action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="levels_disable",
                target="Levels system",
                details=t(L, "levels.057")
            )
        except:
            pass

        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(LevelsSystem(bot))
