import discord
from discord.ext import commands
from discord import app_commands
import json
import os
from datetime import datetime

class BoosterSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/booster_config.json"
        self.ensure_config_exists()
        print("💎 Booster system initialized")

    def ensure_config_exists(self):
        """Create the config file if it does not exist"""
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(self.config_file):
            default_config = {
                # structure: guild_id: {...}
            }
            with open(self.config_file, 'w') as f:
                json.dump(default_config, f, indent=2)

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

    @app_commands.command(name="booster-setup", description="💎 Configure the Old Booster role system")
    @app_commands.describe(
        action="Action to perform",
        channel="Channel for boost notifications",
        old_booster_role="Old Booster role (for users who have boosted at least once)"
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="Configure", value="setup"),
        app_commands.Choice(name="View configuration", value="view"),
        app_commands.Choice(name="Disable", value="disable")
    ])
    async def booster_setup(self, interaction: discord.Interaction, action: str, 
                           channel: discord.TextChannel = None, 
                           old_booster_role: discord.Role = None):
        """Configure the Old Booster role system"""
        
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("❌ You must have the **Manage Server** permission.", ephemeral=True)
            return

        config = self.load_config()
        guild_id = str(interaction.guild.id)

        if action == "setup":
            if not all([channel, old_booster_role]):
                await interaction.response.send_message(
                    "❌ To configure this, you must specify:\n"
                    "• **Channel** for notifications\n"
                    "• **Old Booster role** to assign",
                    ephemeral=True
                )
                return

            # check les perms du bot
            if old_booster_role.position >= interaction.guild.me.top_role.position:
                await interaction.response.send_message(
                    f"❌ The role {old_booster_role.mention} is too high in the hierarchy. "
                    f"The bot cannot assign it.",
                    ephemeral=True
                )
                return

            if guild_id not in config:
                config[guild_id] = {}
            
            config[guild_id].update({
                "enabled": True,
                "channel_id": channel.id,
                "old_booster_role_id": old_booster_role.id,
                "debug": False
            })
            
            self.save_config(config)

            embed = discord.Embed(
                title="✅ Booster system configured",
                description="The Old Booster role system has been configured successfully!",
                color=0xff73fa
            )
            embed.add_field(name="📢 Channel", value=channel.mention, inline=True)
            embed.add_field(name="🎭 Old Booster role", value=old_booster_role.mention, inline=True)
            embed.add_field(
                name="🚀 How it works",
                value="• Current boosters will receive this role\n"
                      "• Former boosters will keep this role even after they stop boosting\n"
                      "• Special message for boosts",
                inline=False
            )
            embed.set_footer(text="The system automatically detects new boosts")
            
            await interaction.response.send_message(embed=embed)

        elif action == "view":
            if guild_id not in config or not config[guild_id].get("enabled", False):
                await interaction.response.send_message("❌ The booster system is not configured.", ephemeral=True)
                return

            guild_config = config[guild_id]
            channel_obj = self.bot.get_channel(guild_config.get("channel_id"))
            old_booster_role_obj = interaction.guild.get_role(guild_config.get("old_booster_role_id"))

            embed = discord.Embed(
                title="📊 Booster system configuration",
                description="Here is the current configuration:",
                color=0xff73fa
            )
            embed.add_field(name="📢 Channel", value=channel_obj.mention if channel_obj else "❌ Channel not found", inline=True)
            embed.add_field(name="🎭 Old Booster role", value=old_booster_role_obj.mention if old_booster_role_obj else "❌ Role not found", inline=True)
            embed.add_field(name="🔄 Status", value="✅ Enabled" if guild_config.get("enabled") else "❌ Disabled", inline=True)
            
            await interaction.response.send_message(embed=embed)

        elif action == "disable":
            if guild_id in config:
                config[guild_id]["enabled"] = False
                self.save_config(config)

            embed = discord.Embed(
                title="❌ System disabled",
                description="The Old Booster role system has been disabled.",
                color=0xe74c3c
            )
            await interaction.response.send_message(embed=embed)

    async def send_boost_notification(self, channel, member, content, action, guild_config=None):
        """Send a boost notification"""
        try:
            if action == "added":
                embed = discord.Embed(
                    title="💎 Thanks for boosting!",
                    description=f"{member.mention} is boosting our server! 🚀",
                    color=0xff73fa
                )
                
                # build the rewards message
                rewards_text = "• Discord **Booster** role (while you are boosting)"
                
                # ajoute la mention du role Old Booster
                if guild_config and guild_config.get("old_booster_role_id"):
                    old_booster_role = member.guild.get_role(guild_config["old_booster_role_id"])
                    if old_booster_role:
                        rewards_text += f"\n• **{old_booster_role.name}** role (permanent, even if you stop)"
                
                embed.add_field(
                    name="🎁 Rewards",
                    value=rewards_text,
                    inline=False
                )
                
                if content:
                    embed.add_field(
                        name="📅 Boost since",
                        value=content,
                        inline=True
                    )
                
            elif action == "removed":
                embed = discord.Embed(
                    title="💔 Boost stopped",
                    description=f"{member.mention} has stopped boosting the server",
                    color=0xe74c3c
                )
                
                # reminder about the permanent Old Booster role
                if guild_config and guild_config.get("old_booster_role_id"):
                    old_booster_role = member.guild.get_role(guild_config["old_booster_role_id"])
                    if old_booster_role:
                        embed.add_field(
                            name="🎯 Kept role",
                            value=f"You keep the **{old_booster_role.name}** role permanently!",
                            inline=False
                        )
            
            embed.set_thumbnail(url=member.display_avatar.url)
            embed.timestamp = datetime.utcnow()
            
            await channel.send(embed=embed)
            
        except Exception as e:
            print(f"Error sending boost notification: {e}")

    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        """Detect boost changes"""
        try:
            # ignore les bots
            if after.bot:
                return
                
            config = self.load_config()
            guild_id = str(after.guild.id)
            
            if guild_id not in config or not config[guild_id].get("enabled", False):
                return
            
            guild_config = config[guild_id]
            channel = self.bot.get_channel(guild_config.get("channel_id"))
            old_booster_role_id = guild_config.get("old_booster_role_id")
            debug_mode = guild_config.get("debug", False)
            
            if not all([channel, old_booster_role_id]):
                if debug_mode:
                    print(f"⚠️ Incomplete configuration for {after.guild.name}")
                return

            # === GESTION DES CHANGEMENTS DE BOOST ===
            if before.premium_since != after.premium_since:
                # if someone starts boosting
                if before.premium_since is None and after.premium_since is not None:
                    print(f"💎 [BOOST DETECTED] {after.display_name} ({after.id}) boosted {after.guild.name}")
                    
                    # donne le role Old Booster
                    old_booster_role = after.guild.get_role(old_booster_role_id)
                    if old_booster_role and old_booster_role not in after.roles:
                        try:
                            await after.add_roles(old_booster_role, reason="Assign Old Booster role for boosting")
                            print(f"✅ Old Booster role assigned to {after.display_name}")
                        except discord.Forbidden:
                            print(f"❌ Unable to assign Old Booster role to {after.display_name} (permissions)")
                        except Exception as e:
                            print(f"❌ Error assigning role: {e}")
                    
                    # boost notification
                    try:
                        content = f"Boost since {after.premium_since.strftime('%d/%m/%Y')}"
                        await self.send_boost_notification(channel, after, content, "added", guild_config)
                        print(f"✅ Boost notification sent for {after.display_name}")
                    except Exception as e:
                        print(f"❌ Error sending notification: {e}")
                
                # si quelqu'un arrete de boost
                elif before.premium_since is not None and after.premium_since is None:
                    print(f"💔 [BOOST STOPPED] {after.display_name} ({after.id}) stopped boosting {after.guild.name}")
                    
                    # note: do NOT remove the Old Booster role, it's permanent!
                    
                    # notification de retrait de boost
                    try:
                        await self.send_boost_notification(channel, after, "", "removed", guild_config)
                        print(f"✅ Boost removal notification sent for {after.display_name}")
                    except Exception as e:
                        print(f"❌ Error sending notification: {e}")
        except Exception as e:
            print(f"❌ Critical error in on_member_update (boost): {e}")
            import traceback
            traceback.print_exc()
    
    @commands.Cog.listener()
    async def on_message(self, message):
        """Detect Discord system boost messages"""
        try:
            # check whether this is a boost system message
            if message.type == discord.MessageType.premium_guild_subscription:
                print(f"💎 [BOOST MESSAGE DETECTED] Boost system message received from {message.author}")
                
                config = self.load_config()
                guild_id = str(message.guild.id)
                
                if guild_id not in config or not config[guild_id].get("enabled", False):
                    print(f"⚠️ Booster system not configured for {message.guild.name}")
                    return
                
                guild_config = config[guild_id]
                channel = self.bot.get_channel(guild_config.get("channel_id"))
                old_booster_role_id = guild_config.get("old_booster_role_id")
                
                if not all([channel, old_booster_role_id]):
                    print(f"⚠️ Incomplete configuration for {message.guild.name}")
                    return
                
                member = message.author
                
                # donne le role Old Booster
                old_booster_role = message.guild.get_role(old_booster_role_id)
                if old_booster_role and old_booster_role not in member.roles:
                    try:
                        await member.add_roles(old_booster_role, reason="Assign Old Booster role for boosting")
                        print(f"✅ Old Booster role assigned to {member.display_name}")
                    except discord.Forbidden:
                        print(f"❌ Unable to assign Old Booster role to {member.display_name} (permissions)")
                    except Exception as e:
                        print(f"❌ Error assigning role: {e}")
                
                # boost notification
                try:
                    # recup la date du boost
                    if member.premium_since:
                        content = f"Boost since {member.premium_since.strftime('%d/%m/%Y')}"
                    else:
                        content = "Boost detected"
                    
                    await self.send_boost_notification(channel, member, content, "added", guild_config)
                    print(f"✅ Boost notification sent for {member.display_name}")
                except Exception as e:
                    print(f"❌ Error sending notification: {e}")
                    import traceback
                    traceback.print_exc()
                    
        except Exception as e:
            print(f"❌ Critical error in on_message (boost): {e}")
            import traceback
            traceback.print_exc()

async def setup(bot):
    await bot.add_cog(BoosterSystem(bot))
    print("✅ booster_system.py extension loaded successfully!")