import discord
from discord.ext import commands
from discord import app_commands
from discord.ui import Button, View, Modal, TextInput
import json
import os

from i18n import get_language, t, translate_view_labels


def _vc_name(lang, display_name):
    return t(lang, "tempvc.001", v0=display_name)


class TempVC(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/tempvc_config.json"
        self.temp_vc_channels = {}  # dictionary to store temporary voice channels
        self.load_config()

    def load_config(self):
        """Load temporary voice channels configuration"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.text_channel_id = data.get('text_channel_id')
                    self.create_vc_channel_id = data.get('create_vc_channel_id')
            else:
                # valeurs par defaut si pas de config
                self.text_channel_id = 1355832054088208435
                self.create_vc_channel_id = 1355827964155002881
                self.save_config()
        except Exception as e:
            print(f"Error loading tempvc config: {e}")
            # default values
            self.text_channel_id = 1355832054088208435
            self.create_vc_channel_id = 1355827964155002881

    def save_config(self):
        """Save configuration"""
        try:
            os.makedirs("data", exist_ok=True)
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'text_channel_id': self.text_channel_id,
                    'create_vc_channel_id': self.create_vc_channel_id
                }, f, indent=4)
        except Exception as e:
            print(f"Error saving tempvc config: {e}")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        """Handle voice state update events."""
        L = get_language(member.guild)

        # log detaille pour debug
        if before.channel != after.channel:
            print(f"🔊 Voice Update: {member} | Before: {before.channel.name if before.channel else 'None'} | After: {after.channel.name if after.channel else 'None'}")

        # check if a user joined the specific create-vc channel
        if after.channel and after.channel.id == self.create_vc_channel_id:
            guild = member.guild
            category = after.channel.category  # categorie des salons vocaux
            temp_channel_name = _vc_name(L, member.display_name)

            try:
                # create a temporary voice channel with custom permissions
                overwrites = {
                    guild.default_role: discord.PermissionOverwrite(connect=True, view_channel=True),
                    member: discord.PermissionOverwrite(
                        connect=True,
                        view_channel=True,
                        manage_channels=True,
                        move_members=True,
                        mute_members=True,
                        deafen_members=True
                    )
                }

                temp_voice_channel = await guild.create_voice_channel(
                    name=temp_channel_name,
                    category=category,
                    user_limit=0,  # pas de limite par defaut
                    overwrites=overwrites
                )

                # move the user to the temporary voice channel
                await member.move_to(temp_voice_channel)

                # stocke les salons temp avec des infos en plus
                self.temp_vc_channels[temp_voice_channel.id] = {
                    "owner_id": member.id,
                    "voice_channel": temp_voice_channel,
                    "created_at": discord.utils.utcnow(),
                    "whitelist": [member.id]  # whitelist for permissions
                }

                print(f"✅ Temporary voice channel created: {temp_voice_channel.name} by {member}")

            except Exception as e:
                print(f"❌ Error creating temporary voice channel: {e}")

        # supprime un salon temp si le proprio part et qu'il est vide
        # ou alors on transfere le proprio si il part mais qu'il reste des membres
        if before.channel and before.channel.id in self.temp_vc_channels:
            temp_voice_channel = before.channel
            temp_vc_data = self.temp_vc_channels[temp_voice_channel.id]

            if len(temp_voice_channel.members) == 0:
                # salon vide, on le supprime
                try:
                    await temp_voice_channel.delete(reason=t(L, "tempvc.052"))
                    del self.temp_vc_channels[temp_voice_channel.id]
                    print(f"❌ Temporary voice channel deleted: {temp_voice_channel.name}")
                except Exception as e:
                    print(f"❌ Error deleting temporary voice channel: {e}")

            elif temp_vc_data["owner_id"] == member.id and len(temp_voice_channel.members) > 0:
                # owner left but members remain: transfer ownership
                # check que le user est vraiment parti du salon (pas juste un changement d'etat)
                if member not in temp_voice_channel.members:
                    new_owner = temp_voice_channel.members[0]  # pick first remaining member

                    # check que le nouveau proprio est pas deja proprio
                    if temp_vc_data["owner_id"] != new_owner.id:
                        try:
                            # update permissions
                            overwrites = temp_voice_channel.overwrites

                            # enleve les perms de l'ancien proprio
                            overwrites[member] = discord.PermissionOverwrite()

                            # grant permissions to the new owner
                            overwrites[new_owner] = discord.PermissionOverwrite(
                                connect=True,
                                view_channel=True,
                                manage_channels=True,
                                move_members=True,
                                mute_members=True,
                                deafen_members=True
                            )

                            await temp_voice_channel.edit(overwrites=overwrites)

                            # met a jour les donnees de proprio
                            old_owner_id = self.temp_vc_channels[temp_voice_channel.id]["owner_id"]
                            self.temp_vc_channels[temp_voice_channel.id]["owner_id"] = new_owner.id

                            # rename channel with the new owner
                            new_name = _vc_name(L, new_owner.display_name)
                            await temp_voice_channel.edit(name=new_name)

                            print(f"🔄 Channel ownership transferred: {member.display_name} ({old_owner_id}) → {new_owner.display_name} ({new_owner.id})")

                        except Exception as e:
                            print(f"❌ Error transferring ownership: {e}")
                    else:
                        print(f"⚠️ Transfer attempt avoided: {new_owner.display_name} is already the owner")

    def get_user_temp_channel(self, user_id):
        """Retrieve a user's temporary voice channel data"""
        for vc_id, vc_data in self.temp_vc_channels.items():
            if vc_data["owner_id"] == user_id:
                # check si le salon existe encore
                if vc_data["voice_channel"] and hasattr(vc_data["voice_channel"], 'guild'):
                    return vc_data
                else:
                    # clean up if channel no longer exists
                    del self.temp_vc_channels[vc_id]
                    break
        return None

    @app_commands.command(name="embedvc", description="🎤 Configure temporary voice channels")
    @app_commands.describe(
        channel="Channel to send the configuration embed (optional)"
    )
    async def embedvc(self, interaction: discord.Interaction, channel: discord.TextChannel = None):
        """Slash command to configure temporary voice channels."""
        L = get_language(interaction)

        # check les perms
        if not interaction.user.guild_permissions.manage_channels:
            await interaction.response.send_message(
                t(L, "tempvc.035"),
                ephemeral=True
            )
            return

        target_channel = channel or interaction.channel

        # create the modern configuration embed
        embed = discord.Embed(
            title=t(L, "tempvc.006"),
            description=t(L, "tempvc.007"),
            color=0x7289da
        )

        embed.add_field(
            name=t(L, "tempvc.008"),
            value=t(L, "tempvc.009"),
            inline=True
        )

        embed.add_field(
            name=t(L, "tempvc.010"),
            value=t(L, "tempvc.011"),
            inline=True
        )

        embed.add_field(
            name=t(L, "tempvc.012"),
            value=t(L, "tempvc.013"),
            inline=True
        )

        embed.add_field(
            name=t(L, "tempvc.014"),
            value=t(L, "tempvc.015"),
            inline=True
        )

        embed.add_field(
            name=t(L, "tempvc.016"),
            value=t(L, "tempvc.017", v0=self.create_vc_channel_id),
            inline=True
        )

        embed.add_field(
            name=t(L, "tempvc.018"),
            value=t(L, "tempvc.019", v0=self.create_vc_channel_id, v1=target_channel.mention),
            inline=True
        )

        embed.set_footer(text=t(L, "tempvc.020"))
        embed.set_thumbnail(url=interaction.guild.icon.url if interaction.guild.icon else None)

        # cree la view avec les boutons persistants
        view = TempVCControlView(self, L)

        try:
            await target_channel.send(embed=embed, view=view)
            await interaction.response.send_message(
                t(L, "tempvc.036", v0=target_channel.mention),
                ephemeral=True
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                t(L, "mention_role.002", v0=target_channel.mention),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                t(L, "Giveaway.037", v0=str(e)),
                ephemeral=True
            )

    @app_commands.command(name="tempvc-config", description="⚙️ Configure the temporary voice channel system")
    @app_commands.describe(
        create_channel="Voice channel to create temporary channels",
        text_channel="Text channel for the configuration panel"
    )
    async def tempvc_config(
        self,
        interaction: discord.Interaction,
        create_channel: discord.VoiceChannel = None,
        text_channel: discord.TextChannel = None
    ):
        """Configure temporary voice system channels"""
        L = get_language(interaction)

        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                t(L, "RichPresence.006"),
                ephemeral=True
            )
            return

        if create_channel:
            self.create_vc_channel_id = create_channel.id

        if text_channel:
            self.text_channel_id = text_channel.id

        self.save_config()

        embed = discord.Embed(
            title=t(L, "tempvc.021"),
            color=0x00ff00
        )

        current_create = interaction.guild.get_channel(self.create_vc_channel_id)
        current_text = interaction.guild.get_channel(self.text_channel_id)
        not_configured = t(L, "tempvc.003")

        embed.add_field(
            name=t(L, "tempvc.022"),
            value=f"{current_create.mention if current_create else not_configured}",
            inline=True
        )

        embed.add_field(
            name=t(L, "tempvc.023"),
            value=f"{current_text.mention if current_text else not_configured}",
            inline=True
        )

        embed.add_field(
            name=t(L, "tempvc.024"),
            value=t(L, "tempvc.025"),
            inline=False
        )

        await interaction.response.send_message(embed=embed, ephemeral=True)


def _not_owner_msg(L):
    return t(L, "tempvc.002")


def _manage_embed(L, vc_data):
    channel = vc_data['voice_channel']
    return discord.Embed(
        title=t(L, "tempvc.004"),
        description=t(L, "tempvc.005", v0=channel.mention, v1=len(channel.members), v2=channel.user_limit or 'None', v3=channel.user_limit or 'Aucune'),
        color=0x7289da
    )


class TempVCControlView(View):
    def __init__(self, cog, lang="en"):
        super().__init__(timeout=None)
        self.cog = cog
        # persistent panel: labels follow the server language at the time it is sent
        if lang == "fr":
            labels = {"🔓 Open": t("fr", "tempvc.008"), "🔒 Closed": t("fr", "tempvc.010"),
                      "🔐 Private": t("fr", "tempvc.012"), "👥 Manage": t("fr", "tempvc.047")}
            for item in self.children:
                if item.label in labels:
                    item.label = labels[item.label]

    @discord.ui.button(label="🔓 Open", style=discord.ButtonStyle.green, custom_id="tempvc_open")
    async def open_channel(self, interaction: discord.Interaction, button: Button):
        L = get_language(interaction)
        vc_data = self.cog.get_user_temp_channel(interaction.user.id)
        if not vc_data:
            await interaction.response.send_message(_not_owner_msg(L), ephemeral=True)
            return

        try:
            channel = vc_data["voice_channel"]
            await channel.set_permissions(
                interaction.guild.default_role,
                connect=True,
                view_channel=True
            )
            await interaction.response.send_message(
                t(L, "tempvc.037", v0=channel.name),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(t(L, "role.008", v0=str(e)), ephemeral=True)

    @discord.ui.button(label="🔒 Closed", style=discord.ButtonStyle.red, custom_id="tempvc_closed")
    async def close_channel(self, interaction: discord.Interaction, button: Button):
        L = get_language(interaction)
        vc_data = self.cog.get_user_temp_channel(interaction.user.id)
        if not vc_data:
            await interaction.response.send_message(_not_owner_msg(L), ephemeral=True)
            return

        try:
            channel = vc_data["voice_channel"]
            await channel.set_permissions(
                interaction.guild.default_role,
                connect=False,
                view_channel=True
            )
            await interaction.response.send_message(
                t(L, "tempvc.038", v0=channel.name),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(t(L, "role.008", v0=str(e)), ephemeral=True)

    @discord.ui.button(label="🔐 Private", style=discord.ButtonStyle.blurple, custom_id="tempvc_private")
    async def private_channel(self, interaction: discord.Interaction, button: Button):
        L = get_language(interaction)
        vc_data = self.cog.get_user_temp_channel(interaction.user.id)
        if not vc_data:
            await interaction.response.send_message(_not_owner_msg(L), ephemeral=True)
            return

        try:
            channel = vc_data["voice_channel"]
            await channel.set_permissions(
                interaction.guild.default_role,
                connect=False,
                view_channel=False
            )
            await interaction.response.send_message(
                t(L, "tempvc.039", v0=channel.name),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(t(L, "role.008", v0=str(e)), ephemeral=True)

    @discord.ui.button(label="👥 Manage", style=discord.ButtonStyle.secondary, custom_id="tempvc_manage")
    async def manage_channel(self, interaction: discord.Interaction, button: Button):
        L = get_language(interaction)
        vc_data = self.cog.get_user_temp_channel(interaction.user.id)
        if not vc_data:
            await interaction.response.send_message(_not_owner_msg(L), ephemeral=True)
            return

        # cree une view avec les options de gestion
        view = TempVCManageView(self.cog, vc_data, L)
        await interaction.response.send_message(embed=_manage_embed(L, vc_data), view=view, ephemeral=True)

class TempVCManageView(View):
    def __init__(self, cog, vc_data, lang="en"):
        super().__init__(timeout=300)
        self.cog = cog
        self.vc_data = vc_data
        self.lang = lang
        translate_view_labels(self, lang, {
            "➕ Add member": "tempvc.051",
        })
        if lang == "fr":
            labels = {"✏️ Rename": t("fr", "tempvc.048"), "🔢 Limit": t("fr", "tempvc.049"), "➕ Add member": t("fr", "tempvc.050")}
            for item in self.children:
                if item.label in labels:
                    item.label = labels[item.label]

    @discord.ui.button(label="✏️ Rename", style=discord.ButtonStyle.secondary)
    async def rename_channel(self, interaction: discord.Interaction, button: Button):
        modal = RenameChannelModal(self.vc_data["voice_channel"], self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🔢 Limit", style=discord.ButtonStyle.secondary)
    async def set_limit(self, interaction: discord.Interaction, button: Button):
        modal = SetLimitModal(self.vc_data["voice_channel"], self.lang)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="➕ Add member", style=discord.ButtonStyle.green)
    async def add_member(self, interaction: discord.Interaction, button: Button):
        modal = AddMemberModal(self.vc_data, self.lang)
        await interaction.response.send_modal(modal)

class RenameChannelModal(Modal):
    def __init__(self, channel, lang="en"):
        super().__init__(title=t(lang, "tempvc.026"))
        self.channel = channel
        self.lang = lang

        self.name_input = TextInput(
            label=t(lang, "tempvc.027"),
            placeholder=t(lang, "tempvc.028"),
            required=True,
            max_length=100,
            default=channel.name
        )
        self.add_item(self.name_input)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            await self.channel.edit(name=self.name_input.value)
            await interaction.response.send_message(
                t(L, "tempvc.040", v0=self.name_input.value),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(t(L, "role.008", v0=str(e)), ephemeral=True)

class SetLimitModal(Modal):
    def __init__(self, channel, lang="en"):
        super().__init__(title=t(lang, "tempvc.029"))
        self.channel = channel
        self.lang = lang

        self.limit_input = TextInput(
            label=t(lang, "tempvc.030"),
            placeholder=t(lang, "tempvc.031"),
            required=True,
            max_length=2,
            default=str(channel.user_limit)
        )
        self.add_item(self.limit_input)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            limit = int(self.limit_input.value)
            if limit < 0 or limit > 99:
                await interaction.response.send_message(
                    t(L, "tempvc.043"),
                    ephemeral=True
                )
                return

            await self.channel.edit(user_limit=limit if limit > 0 else None)
            limit_text = str(limit) if limit > 0 else t(L, "tempvc.032")
            await interaction.response.send_message(
                t(L, "tempvc.041", v0=limit_text),
                ephemeral=True
            )
        except ValueError:
            await interaction.response.send_message(
                t(L, "tempvc.044"),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(t(L, "role.008", v0=str(e)), ephemeral=True)

class AddMemberModal(Modal):
    def __init__(self, vc_data, lang="en"):
        super().__init__(title=t(lang, "tempvc.033"))
        self.vc_data = vc_data
        self.lang = lang

        self.member_input = TextInput(
            label=t(lang, "tempvc.034"),
            placeholder=t(lang, "tempvc.053"),
            required=True,
            max_length=100
        )
        self.add_item(self.member_input)

    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        try:
            # extract member ID
            user_id = self.member_input.value.strip()
            if user_id.startswith('<@') and user_id.endswith('>'):
                user_id = user_id[2:-1]
                if user_id.startswith('!'):
                    user_id = user_id[1:]

            member = interaction.guild.get_member(int(user_id))
            if not member:
                await interaction.response.send_message(
                    t(L, "tempvc.045"),
                    ephemeral=True
                )
                return

            channel = self.vc_data["voice_channel"]
            await channel.set_permissions(
                member,
                connect=True,
                view_channel=True
            )

            # ajoute a la whitelist
            if member.id not in self.vc_data["whitelist"]:
                self.vc_data["whitelist"].append(member.id)

            await interaction.response.send_message(
                t(L, "tempvc.042", v0=member.display_name),
                ephemeral=True
            )
        except ValueError:
            await interaction.response.send_message(
                t(L, "tempvc.046"),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(t(L, "role.008", v0=str(e)), ephemeral=True)

    # NOTE : ce listener est dans une classe Modal (layout existant), donc discord.py
    # never registers it. Garde pour la compat avec le code d'origine.
    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        """Handle tempvc button interactions after restart"""
        if not interaction.type == discord.InteractionType.component:
            return

        try:
            L = get_language(interaction)
            custom_id = interaction.data.get("custom_id", "")

            # check if this is a tempvc button
            if custom_id.startswith("tempvc_"):
                vc_data = self.get_user_temp_channel(interaction.user.id)

                if not vc_data:
                    await interaction.response.send_message(_not_owner_msg(L), ephemeral=True)
                    return

                channel = vc_data["voice_channel"]

                # gere chaque action de bouton
                if custom_id == "tempvc_open":
                    await channel.set_permissions(interaction.guild.default_role, connect=True, view_channel=True)
                    await interaction.response.send_message(
                        t(L, "tempvc.037", v0=channel.name),
                        ephemeral=True)

                elif custom_id == "tempvc_closed":
                    await channel.set_permissions(interaction.guild.default_role, connect=False, view_channel=True)
                    await interaction.response.send_message(
                        t(L, "tempvc.038", v0=channel.name),
                        ephemeral=True)

                elif custom_id == "tempvc_private":
                    await channel.set_permissions(interaction.guild.default_role, connect=False, view_channel=False)
                    await interaction.response.send_message(
                        t(L, "tempvc.039", v0=channel.name),
                        ephemeral=True)

                elif custom_id == "tempvc_manage":
                    view = TempVCManageView(self, vc_data, L)
                    await interaction.response.send_message(embed=_manage_embed(L, vc_data), view=view, ephemeral=True)

        except Exception as e:
            print(f"Error in on_interaction (tempvc): {e}")

async def setup(bot):
    await bot.add_cog(TempVC(bot))
