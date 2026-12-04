import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import asyncio
from datetime import datetime

from i18n import get_language, t

# phrases of the welcome message, in both languages. the reaction handlers
# reconnaissent un message de bienvenue avec ces phrases, donc chaque langue doit etre listee.
JOINED_PHRASES = ("has just joined", "vient de rejoindre")
WELCOMED_SUFFIXES = (" welcomed this member!", " a accueilli ce membre !")


def _is_welcome_message(content):
    return bool(content) and any(phrase in content for phrase in JOINED_PHRASES)


def _strip_welcomed_suffix(text):
    for suffix in WELCOMED_SUFFIXES:
        text = text.replace(suffix, "")
    return text


def _welcomed_line(lang, users_text):
    return t(lang, "welcomer.001", v0=users_text)


class WelcomeEmojiModal(discord.ui.Modal):
    def __init__(self, cog, guild_id, lang="en"):
        super().__init__(title=t(lang, "welcomer.003"))
        self.cog = cog
        self.guild_id = guild_id
        self.lang = lang
        
        self.emoji_input = discord.ui.TextInput(
            label=t(lang, "welcomer.004"),
            placeholder=t(lang, "welcomer.005"),
            required=True,
            max_length=100
        )
        self.add_item(self.emoji_input)
    
    async def on_submit(self, interaction: discord.Interaction):
        L = self.lang
        emoji_value = self.emoji_input.value.strip()
        
        # charge la config
        config = self.cog.load_config()
        guild_id = str(self.guild_id)
        
        # validate emoji
        valid_emoji = None
        emoji_type = "standard"
        
        try:
            # check si c'est un emoji unicode standard
            if len(emoji_value) <= 4 and not emoji_value.startswith('<'):
                valid_emoji = emoji_value
                emoji_type = "unicode"
            
            # test whether this is a custom emoji
            elif emoji_value.startswith('<') and emoji_value.endswith('>'):
                # format <:name:id> ou <a:name:id>
                if ':' in emoji_value:
                    parts = emoji_value[1:-1].split(':')
                    if len(parts) >= 3:
                        emoji_id = parts[-1]
                        if emoji_id.isdigit():
                            valid_emoji = emoji_value
                            emoji_type = "custom"
            
            # test whether this is just an emoji name (e.g. :Hii:)
            elif emoji_value.startswith(':') and emoji_value.endswith(':'):
                emoji_name = emoji_value[1:-1]
                # cherche l'emoji dans le serveur
                server_emoji = discord.utils.get(interaction.guild.emojis, name=emoji_name)
                if server_emoji:
                    valid_emoji = str(server_emoji)
                    emoji_type = "custom"
                else:
                    await interaction.response.send_message(
                        t(L, "welcomer.022", v0=emoji_name), ephemeral=True)
                    return
            
            # if no valid format matched
            if not valid_emoji:
                await interaction.response.send_message(
                    t(L, "welcomer.017"),
                    ephemeral=True)
                return
            
            # sauvegarde la config
            if guild_id not in config:
                config[guild_id] = {}
            
            config[guild_id]["reaction_emoji"] = valid_emoji
            config[guild_id]["emoji_type"] = emoji_type
            self.cog.save_config(config)
            
            # confirmation response
            embed = discord.Embed(
                title=t(L, "welcomer.008"),
                description=t(L, "welcomer.009", v0=valid_emoji),
                color=0x00ff00
            )
            if emoji_type == 'unicode':
                type_text = t(L, "welcomer.006")
            else:
                type_text = t(L, "welcomer.007")
            embed.add_field(
                name=t(L, "welcomer.010"),
                value=f"{type_text} ({emoji_type})",
                inline=True
            )
            embed.set_footer(text=t(L, "welcomer.011"))
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        except Exception as e:
            await interaction.response.send_message(
                t(L, "welcomer.018", v0=str(e)), ephemeral=True)

class WelcomerSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "data", "welcomer_config.json"
        )
        self.ensure_config_exists()

    def ensure_config_exists(self):
        """Create the config file if it does not exist"""
        os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
        if not os.path.exists(self.config_file):
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump({}, f)

    def load_config(self):
        """Load the configuration"""
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            return config if isinstance(config, dict) else {}
        except:
            return {}

    def save_config(self, config):
        """Save the configuration"""
        os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)

    def is_welcomer_enabled(self, guild_id):
        """Check whether the welcome system is enabled"""
        config = self.load_config()
        return config.get(str(guild_id), {}).get("enabled", False)

    def get_welcome_channel(self, guild_id):
        """Get the welcome channel"""
        config = self.load_config()
        channel_id = config.get(str(guild_id), {}).get("channel_id")
        if channel_id:
            try:
                return self.bot.get_channel(int(channel_id))
            except (TypeError, ValueError):
                return None
        return None
    
    def get_welcome_emoji(self, guild_id):
        """Get the configured welcome emoji"""
        config = self.load_config()
        guild_config = config.get(str(guild_id), {})
        return guild_config.get("reaction_emoji", None), guild_config.get("emoji_type", "unicode")

    @app_commands.command(name="welcome", description="Configure the welcome system")
    @app_commands.describe(
        action="Action to perform (enable/disable/config)",
        channel="Channel for welcome messages (required for enable)"
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="Enable", value="enable"),
        app_commands.Choice(name="Disable", value="disable"),
        app_commands.Choice(name="Configure", value="config")
    ])
    async def welcome_config(self, interaction: discord.Interaction, action: str, channel: discord.TextChannel = None):
        L = get_language(interaction)
        # check les perms
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message(
                t(L, "language.004"), ephemeral=True)
            return

        config = self.load_config()
        guild_id = str(interaction.guild.id)

        if action == "enable":
            if not channel:
                await interaction.response.send_message(
                    t(L, "welcomer.019"), ephemeral=True)
                return

            # enable the system
            if guild_id not in config:
                config[guild_id] = {}
            
            config[guild_id]["enabled"] = True
            config[guild_id]["channel_id"] = channel.id
            self.save_config(config)

            embed = discord.Embed(
                title=t(L, "welcomer.012"),
                description=t(L, "welcomer.013", v0=channel.mention),
                color=0x00ff00
            )
            embed.add_field(
                name=t(L, "welcomer.014"),
                value=t(L, "welcomer.015"),
                inline=False
            )
            embed.set_footer(text=t(L, "welcomer.016"))
            
            await interaction.response.send_message(embed=embed)

        elif action == "disable":
            # disable le systeme
            config.setdefault(guild_id, {})["enabled"] = False
            self.save_config(config)

            await interaction.response.send_message(
                t(L, "welcomer.020"), ephemeral=True)
        
        elif action == "config":
            # advanced system configuration
            if guild_id not in config or not config[guild_id].get("enabled", False):
                await interaction.response.send_message(
                    t(L, "welcomer.021"), ephemeral=True)
                return
            
            # cree un modal pour configurer l'emoji
            modal = WelcomeEmojiModal(self, guild_id, L)
            await interaction.response.send_modal(modal)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        """Event triggered when a member joins the server"""
        if member.bot:  # ignore bots
            return

        if not self.is_welcomer_enabled(member.guild.id):
            return

        channel = self.get_welcome_channel(member.guild.id)
        if not channel:
            return

        L = get_language(member.guild)
        try:
            # cree un message de bienvenue simple (sans embed)
            welcome_text = t(L, "welcomer.002", v0=member.mention, v1=member.guild.name)
            
            # send the message
            welcome_message = await channel.send(welcome_text)
            
            # ajoute une reaction par defaut avec l'emoji configure ou le fallback
            try:
                # get the configured emoji
                configured_emoji, emoji_type = self.get_welcome_emoji(member.guild.id)
                
                if configured_emoji:
                    # utilise l'emoji configure
                    if emoji_type == "custom":
                        # for custom emojis, the string can be used directly
                        await welcome_message.add_reaction(configured_emoji)
                    else:
                        # pour les emojis unicode
                        await welcome_message.add_reaction(configured_emoji)
                else:
                    # fallback to the server hii emoji or 👋
                    hii_emoji = discord.utils.get(member.guild.emojis, name="Hii")
                    if hii_emoji:
                        try:
                            await welcome_message.add_reaction(hii_emoji)
                        except (discord.HTTPException, discord.NotFound, discord.Forbidden, Exception) as e:
                            # l'emoji est invalide ou le bot a pas les perms
                            print(f"⚠️ Custom emoji reaction error: {e}")
                            try:
                                await welcome_message.add_reaction("👋")
                            except:
                                pass  # ignore if even the standard emoji fails
                    else:
                        # fallback si l'emoji existe pas
                        try:
                            await welcome_message.add_reaction("👋")
                        except:
                            pass  # ignore if the standard emoji fails
                            
            except Exception as e:
                # fallback si l'emoji configure bug
                print(f"⚠️ Error with configured emoji: {e}")
                try:
                    await welcome_message.add_reaction("👋")
                except:
                    pass
                await welcome_message.add_reaction("👋")
            
            print(f"✅ Welcome message sent for {member} in {member.guild.name}")

        except Exception as e:
            print(f"❌ Error sending welcome message: {e}")

    @commands.Cog.listener()
    async def on_reaction_add(self, reaction, user):
        """Event triggered when someone adds a reaction"""
        if user.bot:  # ignore bots
            return

        # recup l'emoji configure pour ce serveur
        guild = reaction.message.guild
        if not guild:
            return
            
        configured_emoji, emoji_type = self.get_welcome_emoji(guild.id)
        
        # check whether this is a welcome message and the correct reaction
        is_welcome_reaction = False
        
        if _is_welcome_message(reaction.message.content):
            # check si c'est la bonne reaction
            if configured_emoji:
                # use the configured emoji
                if emoji_type == "custom":
                    # pour les emojis custom
                    if hasattr(reaction.emoji, 'name'):
                        # extract the configured emoji name
                        if configured_emoji.startswith('<'):
                            config_name = configured_emoji.split(':')[1] if ':' in configured_emoji else None
                            is_welcome_reaction = (getattr(reaction.emoji, 'name', None) == config_name)
                        else:
                            is_welcome_reaction = (str(reaction.emoji) == configured_emoji)
                    else:
                        is_welcome_reaction = (str(reaction.emoji) == configured_emoji)
                else:
                    # pour les emojis unicode
                    is_welcome_reaction = (str(reaction.emoji) == configured_emoji)
            else:
                # fallback to the default emojis
                is_welcome_reaction = (str(reaction.emoji) == "👋" or 
                                     (hasattr(reaction.emoji, 'name') and getattr(reaction.emoji, 'name', None) == "Hii"))
        
        if is_welcome_reaction:
            
            try:
                # extrait la mention du nouveau membre depuis le message
                original_content = reaction.message.content
                print(f"🔍 Original message: {original_content}")
                
                # ensure the reacting user is not the newcomer
                lines = original_content.split('\n')
                welcome_line = lines[0]  # la premiere ligne avec le message original
                
                # extract the new member mention from the first line
                new_member_mention = None
                words = welcome_line.split()
                for word in words:
                    if word.startswith('<@') and word.endswith('>'):
                        new_member_mention = word
                        break
                
                print(f"🔍 New member: {new_member_mention}, reacting user: {user.mention}")
                
                if new_member_mention and user.mention != new_member_mention:
                    # recup les users qui ont deja accueilli le membre
                    welcomed_users = []
                    if len(lines) > 2 and lines[2].startswith('-#'):
                        # extract user mentions from the welcome line
                        welcome_text = _strip_welcomed_suffix(lines[2].replace('-# ', ''))
                        print(f"🔍 Existing welcome text: '{welcome_text}'")
                        
                        if welcome_text.strip():
                            # split par virgules et nettoie
                            for mention in welcome_text.split(','):
                                mention = mention.strip()
                                if mention.startswith('<@') and mention.endswith('>'):
                                    welcomed_users.append(mention)
                    
                    print(f"🔍 Users who already welcomed: {welcomed_users}")
                    
                    # check whether the user already welcomed the member
                    if user.mention not in welcomed_users and len(welcomed_users) < 4:
                        # ajoute le nouveau user
                        welcomed_users.append(user.mention)
                        print(f"✅ Added {user.mention} to the list: {welcomed_users}")
                        
                        # build the new welcome line
                        L = get_language(guild)
                        welcome_text = _welcomed_line(L, ', '.join(welcomed_users))
                        
                        # reconstruit le message complet avec un saut de ligne en plus
                        new_content = welcome_line + '\n\n' + welcome_text
                        print(f"📝 New content: {new_content}")
                        
                        # edit the original message
                        await reaction.message.edit(content=new_content)
                        
                        print(f"✅ {user} welcomed via reaction - Message updated")
                    elif len(welcomed_users) >= 4:
                        print(f"⚠️ 4-welcome limit reached for this message")
                    else:
                        print(f"⚠️ {user} already welcomed")
                else:
                    print(f"⚠️ Reacting user is the new member or no mention was found")
                    
            except Exception as e:
                print(f"❌ Error processing welcome reaction: {e}")
                import traceback
                traceback.print_exc()

    @commands.Cog.listener()
    async def on_reaction_remove(self, reaction, user):
        """Event triggered when someone removes a reaction"""
        if user.bot:  # ignore les bots
            return

        # get the configured emoji for this server
        guild = reaction.message.guild
        if not guild:
            return
            
        configured_emoji, emoji_type = self.get_welcome_emoji(guild.id)
        
        # check si c'est un message de bienvenue et la bonne reaction
        is_welcome_reaction = False
        
        if _is_welcome_message(reaction.message.content):
            # check whether this is the correct reaction
            if configured_emoji:
                # utilise l'emoji configure
                if emoji_type == "custom":
                    # for custom emojis
                    if hasattr(reaction.emoji, 'name'):
                        # extrait le nom de l'emoji configure
                        if configured_emoji.startswith('<'):
                            config_name = configured_emoji.split(':')[1] if ':' in configured_emoji else None
                            is_welcome_reaction = (getattr(reaction.emoji, 'name', None) == config_name)
                        else:
                            is_welcome_reaction = (str(reaction.emoji) == configured_emoji)
                    else:
                        is_welcome_reaction = (str(reaction.emoji) == configured_emoji)
                else:
                    # for unicode emojis
                    is_welcome_reaction = (str(reaction.emoji) == configured_emoji)
            else:
                # fallback sur les emojis par defaut
                is_welcome_reaction = (str(reaction.emoji) == "👋" or 
                                     (hasattr(reaction.emoji, 'name') and getattr(reaction.emoji, 'name', None) == "Hii"))
        
        if is_welcome_reaction:
            
            try:
                # extract the original message content
                original_content = reaction.message.content
                lines = original_content.split('\n')
                welcome_line = lines[0]  # la premiere ligne avec le message original
                
                # extract the new member mention from the first line
                new_member_mention = None
                words = welcome_line.split()
                for word in words:
                    if word.startswith('<@') and word.endswith('>'):
                        new_member_mention = word
                        break
                
                # check que le user qui retire la reaction est pas le nouveau membre
                if new_member_mention and user.mention != new_member_mention:
                    # get users who welcomed the member
                    welcomed_users = []
                    if len(lines) > 2 and lines[2].startswith('-#'):
                        # extrait les mentions de users de la ligne de bienvenue
                        welcome_text = _strip_welcomed_suffix(lines[2].replace('-# ', ''))
                        if welcome_text.strip():
                            # split by commas and clean
                            for mention in welcome_text.split(','):
                                mention = mention.strip()
                                if mention.startswith('<@') and mention.endswith('>'):
                                    welcomed_users.append(mention)
                    
                    # enleve le user de la liste
                    if user.mention in welcomed_users:
                        welcomed_users.remove(user.mention)
                        print(f"🗑️ Removed {user.mention} from the list: {welcomed_users}")
                    
                    # rebuild the message
                    L = get_language(guild)
                    if welcomed_users:
                        welcome_text = _welcomed_line(L, ', '.join(welcomed_users))
                        new_content = welcome_line + '\n\n' + welcome_text
                    else:
                        new_content = welcome_line
                    
                    # edit le message original
                    await reaction.message.edit(content=new_content)
                    
                    print(f"✅ {user} removed their welcome - Message updated")
                    
            except Exception as e:
                print(f"❌ Error processing welcome reaction removal: {e}")
                import traceback
                traceback.print_exc()

async def setup(bot):
    await bot.add_cog(WelcomerSystem(bot))
    print("✅ welcomer.py extension loaded successfully!")
