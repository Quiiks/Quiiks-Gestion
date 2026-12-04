import discord
import json
import os
from datetime import datetime
from discord.ui import View, Button
from discord.ext import commands
from discord import app_commands

from i18n import get_language, t

# path to the json files
WARNINGS_FILE = os.path.join("data", "warnings.json")
SANCTIONS_FILE = os.path.join("data", "sanctions.json")

class WarnSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

def load_warnings():
    """Load warnings from the JSON file"""
    try:
        if os.path.exists(WARNINGS_FILE):
            with open(WARNINGS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_warnings(warnings_data):
    """Save warnings to the JSON file"""
    os.makedirs("data", exist_ok=True)
    with open(WARNINGS_FILE, 'w', encoding='utf-8') as f:
        json.dump(warnings_data, f, indent=4, ensure_ascii=False)

def load_sanctions():
    """Load sanctions from the JSON file"""
    try:
        if os.path.exists(SANCTIONS_FILE):
            with open(SANCTIONS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_sanctions(sanctions_data):
    """Save sanctions to the JSON file"""
    os.makedirs("data", exist_ok=True)
    with open(SANCTIONS_FILE, 'w', encoding='utf-8') as f:
        json.dump(sanctions_data, f, indent=4, ensure_ascii=False)

def add_sanction(guild_id, user_id, sanction_type, reason, moderator_id, moderator_name):
    """Add a sanction to the history"""
    sanctions = load_sanctions()

    guild_id = str(guild_id)
    user_id = str(user_id)

    if guild_id not in sanctions:
        sanctions[guild_id] = {}

    if user_id not in sanctions[guild_id]:
        sanctions[guild_id][user_id] = []

    sanction_data = {
        "type": sanction_type,
        "reason": reason,
        "moderator_id": moderator_id,
        "moderator_name": moderator_name,
        "timestamp": datetime.now().isoformat()
    }

    sanctions[guild_id][user_id].append(sanction_data)
    save_sanctions(sanctions)

class WarnListView(View):
    def __init__(self, member, warnings_list, sanctions_data=None, lang="en"):
        super().__init__(timeout=300)  # 5 minutes
        self.member = member
        self.warnings_list = warnings_list
        self.sanctions_data = sanctions_data or []
        self.lang = lang
        self.current_page = 0
        self.warnings_per_page = 5
        self.max_pages = max(1, (len(warnings_list) + self.warnings_per_page - 1) // self.warnings_per_page)

        # translate the button labels (declared with decorators in English)
        if lang == "fr":
            self.previous_button.label = "◀️ Précédent"
            self.next_button.label = "Suivant ▶️"

        # desactive les boutons quand c'est pas necessaire
        if self.max_pages <= 1:
            self.previous_button.disabled = True
            self.next_button.disabled = True

        self.update_buttons()

    def update_buttons(self):
        """Update the button state"""
        self.previous_button.disabled = self.current_page <= 0
        self.next_button.disabled = self.current_page >= self.max_pages - 1

    def get_current_embed(self):
        """Generate the embed for the current page"""
        L = self.lang
        start_idx = self.current_page * self.warnings_per_page
        end_idx = start_idx + self.warnings_per_page
        current_warnings = self.warnings_list[start_idx:end_idx]

        embed = discord.Embed(
            title=t(L, "warn.001", v0=self.member.display_name),
            description=t(L, "warn.002", v0=self.current_page + 1, v1=self.max_pages, v2=len(self.warnings_list), v3=len(self.sanctions_data) if self.sanctions_data else 0),
            color=discord.Color.orange() if (self.warnings_list or self.sanctions_data) else discord.Color.green()
        )

        if current_warnings:
            for i, warning in enumerate(current_warnings, start=start_idx + 1):
                timestamp = warning.get('timestamp', 'Not specified')
                if timestamp != 'Not specified':
                    try:
                        dt = datetime.fromisoformat(timestamp)
                        timestamp = dt.strftime("%d/%m/%Y à %H:%M") if L == "fr" else dt.strftime("%m/%d/%Y at %H:%M")
                    except:
                        pass

                embed.add_field(
                    name=t(L, "warn.027", v0=i),
                    value=t(L, "warn.028", v0=warning['reason'], v1=warning.get('moderator_name', 'Unknown'), v2=timestamp, v3=warning.get('moderator_name', 'Inconnu')),
                    inline=False
                )
        else:
            embed.add_field(
                name=t(L, "warn.009"),
                value=t(L, "warn.010"),
                inline=False
            )

        # add sanctions if available
        if self.sanctions_data and len(self.sanctions_data) > 0:
            embed.add_field(
                name=t(L, "warn.011"),
                value=t(L, "warn.012", v0=len(self.sanctions_data)),
                inline=False
            )

            # affiche les sanctions avec des index
            sanctions_text = ""
            for i, sanction in enumerate(self.sanctions_data, 1):
                timestamp = sanction.get('timestamp', 'Not specified')
                if timestamp != 'Not specified':
                    try:
                        dt = datetime.fromisoformat(timestamp)
                        timestamp = dt.strftime("%d/%m/%Y à %H:%M") if L == "fr" else dt.strftime("%m/%d/%Y at %H:%M")
                    except:
                        pass

                reason = sanction.get('reason', t(L, "remove_sanctions.001"))
                sanction_type = sanction.get('type', t(L, "warn.013"))
                moderator = sanction.get('moderator_name', t(L, "remove_sanctions.040"))

                # icon based on sanction type
                if sanction_type.lower() == 'timeout':
                    icon = "⏰"
                elif sanction_type.lower() == 'kick':
                    icon = "👢"
                elif sanction_type.lower() == 'ban':
                    icon = "🔨"
                else:
                    icon = "⚠️"

                sanctions_text += f"**#{i}** {icon} **{sanction_type.title()}** - {timestamp}\n"
                sanctions_text += t(L, "warn.003", v0=reason, v1=moderator)

            if sanctions_text:
                # limite la longueur pour eviter les erreurs discord
                if len(sanctions_text) > 1000:
                    sanctions_text = sanctions_text[:950] + t(L, "warn.029")

                embed.add_field(
                    name=t(L, "warn.030"),
                    value=sanctions_text,
                    inline=False
                )

        embed.set_footer(text=t(L, "warn.004", v0=self.member.id))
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

class WarnSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="warn", description="Issue a warning to a member")
    @app_commands.describe(
        user="The member to warn (name, ID, or @mention)",
        reason="The warning reason"
    )
    async def warn(self, interaction: discord.Interaction, user: discord.User, reason: str = None):
        L = get_language(interaction)
        if reason is None:
            reason = t(L, "moderation_advanced.001")

        # check permissions
        if not interaction.user.guild_permissions.moderate_members:
            await interaction.response.send_message(
                t(L, "warn.014"), ephemeral=True)
            return

        # repond direct pour eviter les timeouts
        await interaction.response.send_message(
            t(L, "warn.005", v0=user.mention),
            ephemeral=True)

        # use the discord user object directly
        user_id = str(user.id)
        user_name = user.display_name if hasattr(user, 'display_name') else user.name

        # charge les warns existants
        warnings = load_warnings()

        guild_id = str(interaction.guild.id)

        # initialize the structure if needed
        if guild_id not in warnings:
            warnings[guild_id] = {}

        if user_id not in warnings[guild_id]:
            warnings[guild_id][user_id] = []

        # cree le warn avec timestamp et infos
        warning_data = {
            "reason": reason,
            "moderator_id": interaction.user.id,
            "moderator_name": interaction.user.display_name,
            "timestamp": datetime.now().isoformat(),
            "guild_name": interaction.guild.name
        }

        # add the warning
        warnings[guild_id][user_id].append(warning_data)

        # sauvegarde dans le fichier json
        save_warnings(warnings)

        # send a dm to the user (only if they are still on the server)
        member = interaction.guild.get_member(user.id)
        dm_sent = False
        if member:
            try:
                dm_embed = discord.Embed(
                    title=t(L, "warn.031"),
                    description=t(L, "warn.032", v0=interaction.guild.name),
                    color=discord.Color.orange()
                )
                dm_embed.add_field(name=t(L, "moderation_advanced.034"), value=reason, inline=False)
                dm_embed.add_field(name=t(L, "massdm.024"), value=interaction.user.display_name, inline=True)
                dm_embed.add_field(name=t(L, "warn.008"),
                                   value=str(len(warnings[guild_id][user_id])), inline=True)
                dm_embed.timestamp = datetime.now()

                await member.send(embed=dm_embed)
                dm_sent = True
            except discord.Forbidden:
                pass

        # cree l'embed du warn
        embed = discord.Embed(
            title=t(L, "warn.006"),
            description=t(L, "warn.007", v0=user.mention),
            color=discord.Color.orange()
        )
        embed.add_field(name=t(L, "moderation_advanced.033"), value=f"{user} ({user.id})", inline=True)
        embed.add_field(name=t(L, "massdm.024"), value=f"{interaction.user} ({interaction.user.id})", inline=True)
        embed.add_field(name=t(L, "moderation_advanced.034"), value=reason, inline=False)
        embed.add_field(name=t(L, "warn.008"),
                        value=str(len(warnings[guild_id][user_id])), inline=True)

        # add a note if the dm could not be sent
        if dm_sent:
            embed.add_field(name=t(L, "warn.015"),
                            value=t(L, "warn.016"), inline=True)
        else:
            embed.add_field(name=t(L, "warn.015"),
                            value=t(L, "warn.017"), inline=True)

        embed.set_footer(text=t(L, "timeout.010", v0=user.id))
        embed.timestamp = datetime.now()

        # log l'action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="warn",
                target=user_name,
                details=t(L, "warn.033", v0=user_name, v1=reason[:100], v2='...' if len(reason) > 100 else '', v3=len(warnings[guild_id][user_id]))
            )
        except:
            pass

        # send the final response with followup
        try:
            await interaction.followup.send(embed=embed, ephemeral=False)
        except Exception as e:
            print(f"Error sending warn response: {e}")
            try:
                await interaction.followup.send(
                    t(L, "warn.042", v0=user.mention, v1=reason), ephemeral=False)
            except Exception as e2:
                print(f"Warn fallback error: {e2}")

    @app_commands.command(name="warnlist", description="Show a user's warnings list")
    @app_commands.describe(user="The member or user ID to view warnings for")
    async def warnlist(self, interaction: discord.Interaction, user: discord.User):
        L = get_language(interaction)
        # defer l'interaction pour eviter les timeouts
        await interaction.response.defer()

        if not interaction.user.guild_permissions.moderate_members:
            await interaction.followup.send(
                t(L, "warn.018"), ephemeral=True)
            return

        # load warnings
        warnings = load_warnings()
        sanctions = load_sanctions()

        guild_id = str(interaction.guild.id)
        user_id = str(user.id)

        # recup les warns et sanctions du user
        user_warnings = warnings.get(guild_id, {}).get(user_id, [])
        user_sanctions = sanctions.get(guild_id, {}).get(user_id, [])

        # check whether there are no warnings or sanctions
        if not user_warnings and not user_sanctions:
            embed = discord.Embed(
                title=t(L, "warn.019"),
                description=t(L, "warn.020", v0=user.display_name),
                color=discord.Color.green()
            )
            await interaction.followup.send(embed=embed, ephemeral=False)
            return

        # cree la view de navigation
        view = WarnListView(user, user_warnings, user_sanctions, L)
        embed = view.get_current_embed()

        # log the action
        try:
            await self.bot.log_bot_action(
                guild=interaction.guild,
                user=interaction.user,
                action="warnlist",
                target=user.display_name if hasattr(user, 'display_name') else user.name,
                details=t(L, "warn.034", v0=user.display_name if hasattr(user, 'display_name') else user.name, v1=len(user_warnings), v2=len(user_sanctions))
            )
        except:
            pass

        await interaction.followup.send(embed=embed, view=view, ephemeral=False)

    @app_commands.command(name="removewarn", description="Remove a specific warning from a user")
    @app_commands.describe(
        user="The member or user ID to remove the warning from",
        index="The warning number to remove (optional, removes all if not specified)"
    )
    async def removewarn(self, interaction: discord.Interaction, user: discord.User, index: int = None):
        L = get_language(interaction)
        # defer direct l'interaction pour eviter les timeouts
        await interaction.response.defer()

        if not interaction.user.guild_permissions.moderate_members:
            await interaction.followup.send(
                t(L, "warn.021"), ephemeral=True)
            return

        # use the discord user object directly
        user_id = str(user.id)
        user_name = user.display_name if hasattr(user, 'display_name') else user.name

        # charge les warns
        warnings = load_warnings()
        guild_id = str(interaction.guild.id)

        # check whether the user exists and has warnings
        if guild_id not in warnings or user_id not in warnings[guild_id] or not warnings[guild_id][user_id]:
            embed = discord.Embed(
                title=t(L, "warn.022"),
                description=t(L, "warn.023", v0=user_name),
                color=discord.Color.green()
            )
            await interaction.followup.send(embed=embed, ephemeral=False)
            return

        user_warnings = warnings[guild_id][user_id]

        if index is None:
            # enleve tous les warns
            warnings_count = len(user_warnings)

            # build a summary of removed warnings
            warnings_summary = ""
            for i, warning in enumerate(user_warnings, 1):
                reason_text = warning.get('reason', t(L, "remove_sanctions.001"))
                warnings_summary += f"**#{i}:** {reason_text[:50]}{'...' if len(reason_text) > 50 else ''}\n"

            warnings[guild_id][user_id] = []
            save_warnings(warnings)

            embed = discord.Embed(
                title=t(L, "warn.024"),
                description=t(L, "warn.025", v0=user_name),
                color=discord.Color.green()
            )

            # montre toujours les warns enleves s'il y en avait
            if warnings_count > 0:
                embed.add_field(
                    name=t(L, "warn.035", v0=warnings_count),
                    value=warnings_summary if warnings_summary.strip() else t(L, "warn.043"),
                    inline=False
                )

            embed.add_field(name=t(L, "message_cleanup.009"), value=interaction.user.mention, inline=True)
            embed.add_field(name=t(L, "warn.026"), value=str(warnings_count), inline=True)
            embed.timestamp = datetime.now()

            # log the action (full removal)
            try:
                await self.bot.log_bot_action(
                    guild=interaction.guild,
                    user=interaction.user,
                    action="removewarn_all",
                    target=user_name,
                    details=t(L, "warn.044", v0=user_name, v1=warnings_count)
                )
            except:
                pass

            await interaction.followup.send(embed=embed, ephemeral=False)

        elif 1 <= index <= len(user_warnings):
            # enleve un warn precis
            removed_warn = user_warnings.pop(index - 1)
            save_warnings(warnings)

            embed = discord.Embed(
                title=t(L, "warn.036"),
                description=t(L, "warn.037", v0=index, v1=user_name),
                color=discord.Color.green()
            )
            embed.add_field(name=t(L, "warn.038"), value=removed_warn['reason'], inline=False)
            embed.add_field(name=t(L, "warn.039"), value=interaction.user.mention, inline=True)
            embed.add_field(name=t(L, "warn.040"), value=str(len(user_warnings)), inline=True)
            embed.timestamp = datetime.now()

            # log the action (specific removal)
            try:
                await self.bot.log_bot_action(
                    guild=interaction.guild,
                    user=interaction.user,
                    action="removewarn",
                    target=user_name,
                    details=t(L, "warn.045", v0=index, v1=user_name, v2=removed_warn['reason'][:100], v3='...' if len(removed_warn['reason']) > 100 else '', v4=len(user_warnings))
                )
            except:
                pass

            await interaction.followup.send(embed=embed, ephemeral=False)

        else:
            await interaction.followup.send(
                t(L, "warn.041"),
                ephemeral=True)

async def setup(bot):
    await bot.add_cog(WarnSystem(bot))
