import discord
from discord import app_commands
from discord.ext import commands
import json
import os
from datetime import datetime

from i18n import get_language, t

class RemoveSanctionsCommand(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.warnings_file = "data/warnings.json"
        self.sanctions_file = "data/sanctions.json"

    def load_bot_owners(self):
        """Load the list of bot owners"""
        try:
            with open("data/bot_owners.json", "r") as f:
                data = json.load(f)
                return data.get("principal_owners", []) + data.get("owners", [])
        except:
            return []

    def is_bot_owner(self, user_id):
        """Check if the user is a bot owner"""
        owners = self.load_bot_owners()
        return user_id in owners

    def load_warnings(self, guild_id):
        """Load the warns of a server"""
        try:
            if os.path.exists(self.warnings_file):
                with open(self.warnings_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get(str(guild_id), {})
            return {}
        except Exception as e:
            print(f"Error while loading warnings: {e}")
            return {}

    def save_warnings(self, guild_id, warnings_data):
        """Save the warns of a server"""
        try:
            # load all existing data
            all_data = {}
            if os.path.exists(self.warnings_file):
                with open(self.warnings_file, 'r', encoding='utf-8') as f:
                    all_data = json.load(f)

            # met a jour les donnees du serveur
            all_data[str(guild_id)] = warnings_data

            # create the data folder if it doesn't exist
            os.makedirs(os.path.dirname(self.warnings_file), exist_ok=True)

            # sauvegarde
            with open(self.warnings_file, 'w', encoding='utf-8') as f:
                json.dump(all_data, f, indent=2, ensure_ascii=False)

        except Exception as e:
            print(f"Error while saving warnings: {e}")

    def load_sanctions(self, guild_id):
        """Load the sanctions of a server"""
        try:
            if os.path.exists(self.sanctions_file):
                with open(self.sanctions_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get(str(guild_id), {})
            return {}
        except Exception as e:
            print(f"Error while loading sanctions: {e}")
            return {}

    def save_sanctions(self, guild_id, sanctions_data):
        """Save the sanctions of a server"""
        try:
            # load all existing data
            all_data = {}
            if os.path.exists(self.sanctions_file):
                with open(self.sanctions_file, 'r', encoding='utf-8') as f:
                    all_data = json.load(f)

            # met a jour les donnees du serveur
            all_data[str(guild_id)] = sanctions_data

            # create the data folder if it doesn't exist
            os.makedirs(os.path.dirname(self.sanctions_file), exist_ok=True)

            # sauvegarde
            with open(self.sanctions_file, 'w', encoding='utf-8') as f:
                json.dump(all_data, f, indent=2, ensure_ascii=False)

        except Exception as e:
            print(f"Error while saving sanctions: {e}")

    @app_commands.command(name="removesanction", description="🗑️ [OWNER ONLY] Remove a sanction from the warnlist (timeout, warn, kick, ban)")
    @app_commands.describe(
        user="The user whose sanction you want to remove",
        index="The number of the sanction to remove (optional - will be requested)",
        reason="Reason for the removal (staff abuse, mistake, etc.)"
    )
    async def removesanction(self, interaction: discord.Interaction, user: discord.Member, index: int = None, reason: str = None):
        """Remove a specific sanction from the warnlist - OWNER ONLY"""
        L = get_language(interaction)

        # bot owner check
        if not self.is_bot_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "massdm.017"), ephemeral=True)
            return
        try:
            # charge les sanctions (timeout/kick/ban)
            sanctions_data = self.load_sanctions(interaction.guild.id)
            user_id = str(user.id)

            if user_id not in sanctions_data or not sanctions_data[user_id]:
                embed = discord.Embed(
                    title=t(L, "remove_sanctions.018"),
                    description=t(L, "remove_sanctions.019", v0=user.mention),
                    color=0xe74c3c
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

            user_sanctions = sanctions_data[user_id]

            # if no index is specified, display the list for selection
            if index is None:
                embed = discord.Embed(
                    title=t(L, "remove_sanctions.020"),
                    description=t(L, "remove_sanctions.021", v0=user.display_name),
                    color=0xf39c12
                )

                # affiche toutes les sanctions avec des numeros
                for i, sanction in enumerate(user_sanctions, 1):
                    sanction_type = sanction.get('type', 'sanction').upper()
                    raison_sanction = sanction.get('reason', t(L, "remove_sanctions.001"))
                    timestamp = sanction.get('timestamp', t(L, "remove_sanctions.002"))
                    moderateur = sanction.get('moderator_name', t(L, "remove_sanctions.003"))

                    # format the date
                    if timestamp != t(L, "remove_sanctions.002"):
                        try:
                            dt = datetime.fromisoformat(timestamp)
                            timestamp = dt.strftime("%d/%m/%Y à %H:%M") if L == "fr" else dt.strftime("%d/%m/%Y at %H:%M")
                        except:
                            pass

                    # icone selon le type
                    if sanction_type == 'TIMEOUT':
                        icon = "⏰"
                    elif sanction_type == 'KICK':
                        icon = "👢"
                    elif sanction_type == 'BAN':
                        icon = "🔨"
                    else:
                        icon = "⚠️"

                    embed.add_field(
                        name=f"{icon} " + t(L, "remove_sanctions.025", v0=i, v1=sanction_type),
                        value=t(L, "remove_sanctions.039", v0=raison_sanction, v1=moderateur, v2=timestamp),
                        inline=False
                    )

                embed.set_footer(text=t(L, "remove_sanctions.022"))
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

            # check that the index is valid
            if index < 1 or index > len(user_sanctions):
                embed = discord.Embed(
                    title=t(L, "remove_sanctions.023"),
                    description=t(L, "remove_sanctions.024", v0=len(user_sanctions)),
                    color=0xe74c3c
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

            # recupere la sanction a supprimer
            sanction_to_remove = user_sanctions[index - 1]

            # create the confirmation embed
            sanction_type = sanction_to_remove.get('type', 'sanction').upper()
            raison_sanction = sanction_to_remove.get('reason', t(L, "remove_sanctions.001"))
            timestamp = sanction_to_remove.get('timestamp', t(L, "remove_sanctions.002"))
            moderateur = sanction_to_remove.get('moderator_name', t(L, "remove_sanctions.003"))

            # format de la date
            if timestamp != t(L, "remove_sanctions.002"):
                try:
                    dt = datetime.fromisoformat(timestamp)
                    timestamp = dt.strftime("%d/%m/%Y à %H:%M") if L == "fr" else dt.strftime("%d/%m/%Y at %H:%M")
                except:
                    pass

            if sanction_type == 'TIMEOUT':
                icon = "⏰"
                color = 0xff9800
            elif sanction_type == 'KICK':
                icon = "👢"
                color = 0xff5722
            elif sanction_type == 'BAN':
                icon = "🔨"
                color = 0xf44336
            else:
                icon = "⚠️"
                color = 0xffc107

            embed = discord.Embed(
                title=t(L, "remove_sanctions.006"),
                description=t(L, "remove_sanctions.007"),
                color=color
            )

            embed.add_field(
                name=f"{icon} " + t(L, "remove_sanctions.025", v0=index, v1=sanction_type),
                value=t(L, "remove_sanctions.008", v0=user.mention, v1=raison_sanction, v2=moderateur, v3=timestamp),
                inline=False
            )

            if reason:
                embed.add_field(
                    name=t(L, "remove_sanctions.026"),
                    value=reason,
                    inline=False
                )

            embed.add_field(
                name=t(L, "clearuser.003"),
                value=t(L, "remove_sanctions.009"),
                inline=False
            )

            # create the confirmation buttons
            view = ConfirmRemovalView(self, interaction.user, user, index, sanction_to_remove, reason, L)

            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

        except Exception as e:
            print(f"Error in removesanction: {e}")
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "remove_sanctions.027"),
                color=0xe74c3c
            )
            try:
                await interaction.response.send_message(embed=embed, ephemeral=True)
            except:
                await interaction.followup.send(embed=embed, ephemeral=True)

    async def remove_sanction_confirmed(self, interaction: discord.Interaction, utilisateur: discord.Member, index: int, sanction: dict, raison_suppression: str):
        """Confirm the removal of the sanction"""
        L = get_language(interaction)
        try:
            # charge les donnees selon le type de sanction
            sanction_type = sanction.get('type', 'WARN').upper()
            user_id = str(utilisateur.id)

            # load the appropriate data
            if sanction_type in ['WARN']:
                data = self.load_warnings(interaction.guild.id)
                file_path = self.warnings_file
            else:
                data = self.load_sanctions(interaction.guild.id)
                file_path = self.sanctions_file

            if user_id not in data:
                embed = discord.Embed(
                    title=t(L, "botconfig.030"),
                    description=t(L, "remove_sanctions.028"),
                    color=0xe74c3c
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return

            # cherche et supprime la sanction via timestamp et raison
            sanctions_list = data[user_id]
            sanction_found = False

            for i, existing_sanction in enumerate(sanctions_list):
                if (existing_sanction.get('timestamp') == sanction.get('timestamp') and
                    existing_sanction.get('reason') == sanction.get('reason')):
                    removed_sanction = sanctions_list.pop(i)
                    sanction_found = True
                    break

            if not sanction_found:
                embed = discord.Embed(
                    title=t(L, "botconfig.030"),
                    description=t(L, "remove_sanctions.029"),
                    color=0xe74c3c
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return

            # if no more sanctions, remove the user completely
            if not data[user_id]:
                del data[user_id]

            # sauvegarde les donnees
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)

            # confirmation embed
            if sanction_type == 'TIMEOUT':
                icon = "⏰"
                color = 0x4caf50
            elif sanction_type == 'KICK':
                icon = "👢"
                color = 0x4caf50
            elif sanction_type == 'BAN':
                icon = "🔨"
                color = 0x4caf50
            else:
                icon = "⚠️"
                color = 0x4caf50

            embed = discord.Embed(
                title=t(L, "remove_sanctions.010"),
                description=t(L, "remove_sanctions.011", v0=utilisateur.mention),
                color=color
            )

            embed.add_field(
                name=f"{icon} " + t(L, "remove_sanctions.030"),
                value=t(L, "remove_sanctions.012", v0=sanction_type, v1=removed_sanction.get('reason', 'No reason'), v2=removed_sanction.get('moderator_name', 'Unknown'), v3=removed_sanction.get('timestamp', 'Unknown'), v4=removed_sanction.get('reason', 'Aucune raison'), v5=removed_sanction.get('moderator_name', 'Inconnu'), v6=removed_sanction.get('timestamp', 'Inconnue')),
                inline=False
            )

            if raison_suppression:
                embed.add_field(
                    name=t(L, "remove_sanctions.026"),
                    value=raison_suppression,
                    inline=False
                )

            embed.add_field(
                name=t(L, "remove_sanctions.013"),
                value=f"{interaction.user.mention}",
                inline=True
            )

            embed.add_field(
                name=t(L, "remove_sanctions.014"),
                value=t(L, "remove_sanctions.015", v0=len(data.get(user_id, []))),
                inline=True
            )

            embed.set_footer(text=t(L, "remove_sanctions.016", v0=datetime.now().strftime('%d/%m/%Y at %H:%M'), v1=datetime.now().strftime('%d/%m/%Y à %H:%M')))

            await interaction.response.edit_message(embed=embed, view=None)

            # log l'action
            await self.log_sanction_removal(interaction.guild, interaction.user, utilisateur, removed_sanction, raison_suppression)

        except Exception as e:
            print(f"Error during confirmed removal: {e}")
            embed = discord.Embed(
                title=t(L, "botconfig.030"),
                description=t(L, "remove_sanctions.031"),
                color=0xe74c3c
            )
            try:
                await interaction.response.edit_message(embed=embed, view=None)
            except:
                await interaction.followup.edit_message(embed=embed, view=None)

    async def log_sanction_removal(self, guild, admin, utilisateur, sanction, raison):
        """Log the removal of a sanction"""
        L = get_language(guild)
        try:
            # use the bot's logs system
            logs_cog = self.bot.get_cog("LogsSystem")
            if logs_cog:
                embed = discord.Embed(
                    title=t(L, "remove_sanctions.032"),
                    color=0xffc107,
                    timestamp=datetime.utcnow()
                )
                embed.add_field(name=t(L, "remove_sanctions.033"), value=f"{utilisateur.mention} ({utilisateur.id})", inline=True)
                embed.add_field(name=t(L, "remove_sanctions.013"), value=f"{admin.mention} ({admin.id})", inline=True)
                embed.add_field(name=t(L, "remove_sanctions.034"), value=sanction.get('type', 'warn').upper(), inline=True)
                embed.add_field(name=t(L, "remove_sanctions.035"),
                                value=sanction.get('reason', t(L, "remove_sanctions.001")), inline=False)
                embed.add_field(name=t(L, "remove_sanctions.036"),
                                value=sanction.get('moderator_name', t(L, "remove_sanctions.040")), inline=True)
                embed.add_field(name=t(L, "remove_sanctions.037"),
                                value=sanction.get('timestamp', t(L, "remove_sanctions.041")), inline=True)
                embed.add_field(name=t(L, "remove_sanctions.038"),
                                value=raison or t(L, "moderation_advanced.001"), inline=False)

                embed.set_thumbnail(url=utilisateur.display_avatar.url)
                embed.set_footer(text=t(L, "remove_sanctions.042", v0=utilisateur.id, v1=admin.id))

                await logs_cog.send_log(guild, "mod_logs", embed)
        except Exception as e:
            print(f"Error during removal log: {e}")

    @removesanction.error
    async def removesanction_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        L = get_language(interaction)
        if isinstance(error, app_commands.CheckFailure):
            await interaction.response.send_message(
                t(L, "massdm.017"), ephemeral=True)
        else:
            await interaction.response.send_message(
                t(L, "massdm.029", v0=str(error)), ephemeral=True)


class ConfirmRemovalView(discord.ui.View):
    def __init__(self, cog, admin, utilisateur, index, sanction, raison, lang="en"):
        super().__init__(timeout=60)
        self.cog = cog
        self.admin = admin
        self.utilisateur = utilisateur
        self.index = index
        self.sanction = sanction
        self.raison = raison
        self.lang = lang
        if lang == "fr":
            labels = {"✅ Confirm": t("fr", "clearuser.007"), "❌ Cancel": t("fr", "annonce.054")}
            for item in self.children:
                if item.label in labels:
                    item.label = labels[item.label]

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        """Check that only the admin can use the buttons"""
        if interaction.user.id != self.admin.id:
            await interaction.response.send_message(
                t(self.lang, "remove_sanctions.017"),
                ephemeral=True)
            return False
        return True

    @discord.ui.button(label="✅ Confirm", style=discord.ButtonStyle.danger)
    async def confirm_removal(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Confirm the removal"""
        await self.cog.remove_sanction_confirmed(interaction, self.utilisateur, self.index, self.sanction, self.raison)

    @discord.ui.button(label="❌ Cancel", style=discord.ButtonStyle.secondary)
    async def cancel_removal(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Cancel the removal"""
        embed = discord.Embed(
            title=t(self.lang, "remove_sanctions.004"),
            description=t(self.lang, "remove_sanctions.005"),
            color=0x95a5a6
        )
        await interaction.response.edit_message(embed=embed, view=None)

    async def on_timeout(self):
        """Handle the view timeout"""
        for item in self.children:
            item.disabled = True


async def setup(bot):
    await bot.add_cog(RemoveSanctionsCommand(bot))
