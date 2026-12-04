# =================================================================
# COMMANDE CLEARUSER
# =================================================================
# delete all messages from a user across channels
# =================================================================

import discord
from discord.ext import commands
from discord import app_commands
import asyncio
from datetime import datetime, timedelta

from i18n import get_language, t

class ClearUser(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="clearuser", description="🗑️ Delete all messages from a user")
    @app_commands.describe(
        user="User whose messages should be deleted",
        days="How many days back to search (1-14, default: 7)",
        channels="Specific channels (optional, otherwise all channels)"
    )
    async def clearuser(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        days: int = 7,
        channels: str = None
    ):
        """Delete all messages from a user in the server"""
        L = get_language(interaction)

        # check les perms
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message(
                t(L, "clearuser.008"),
                ephemeral=True
            )
            return

        # check day range
        if days < 1 or days > 14:
            await interaction.response.send_message(
                t(L, "clearuser.009"),
                ephemeral=True
            )
            return

        # on determine quels salons on process
        target_channels = []

        if channels:
            # parse mentioned channels
            import re
            channel_ids = re.findall(r'<#(\d+)>', channels)
            for channel_id in channel_ids:
                channel = interaction.guild.get_channel(int(channel_id))
                if channel and isinstance(channel, discord.TextChannel):
                    target_channels.append(channel)
        else:
            # tous les salons texte
            target_channels = [
                channel for channel in interaction.guild.text_channels
                if channel.permissions_for(interaction.guild.me).read_messages and
                   channel.permissions_for(interaction.guild.me).manage_messages
            ]

        if not target_channels:
            await interaction.response.send_message(
                t(L, "clearuser.010"),
                ephemeral=True
            )
            return

        # calculate cutoff date
        after_date = datetime.utcnow() - timedelta(days=days)

        # embed de confirmation
        embed = discord.Embed(
            title=t(L, "clearuser.001"),
            description=t(L, "clearuser.002", v0=user.mention, v1=len(target_channels), v2=days, v3=int(after_date.timestamp())),
            color=0xff0000
        )

        embed.add_field(
            name=t(L, "clearuser.003"),
            value=t(L, "clearuser.004"),
            inline=False
        )

        embed.add_field(
            name=t(L, "clearuser.005"),
            value="\n".join([f"• {channel.mention}" for channel in target_channels[:10]]) +
                  (t(L, "clearuser.020", v0=len(target_channels) - 10) if len(target_channels) > 10 else ""),
            inline=False
        )

        embed.set_footer(text=t(L, "clearuser.006"))

        # confirmation buttons
        view = discord.ui.View(timeout=30)

        confirm_button = discord.ui.Button(
            label=t(L, "clearuser.007"),
            style=discord.ButtonStyle.danger
        )

        cancel_button = discord.ui.Button(
            label=t(L, "annonce.054"),
            style=discord.ButtonStyle.secondary
        )

        async def confirm_callback(button_interaction):
            if button_interaction.user != interaction.user:
                await button_interaction.response.send_message(
                    t(L, "clearuser.021"),
                    ephemeral=True
                )
                return

            await button_interaction.response.defer()

            # embed de progression
            progress_embed = discord.Embed(
                title=t(L, "clearuser.011"),
                description=t(L, "clearuser.012", v0=len(target_channels)),
                color=0xffa500
            )

            await interaction.edit_original_response(embed=progress_embed, view=None)

            total_deleted = 0
            processed_channels = 0

            for channel in target_channels:
                try:
                    channel_deleted = 0

                    # delete messages in batches
                    async for message in channel.history(limit=None, after=after_date):
                        if message.author == user:
                            try:
                                await message.delete()
                                channel_deleted += 1
                                total_deleted += 1

                                # pause pour eviter les rate limits
                                await asyncio.sleep(0.5)

                            except discord.NotFound:
                                pass  # message already deleted
                            except discord.Forbidden:
                                pass  # pas la permission
                            except discord.HTTPException:
                                await asyncio.sleep(2)  # rate limit, wait longer

                    processed_channels += 1

                    # met a jour la progression
                    progress_embed.description = t(L, "clearuser.013", v0=processed_channels, v1=len(target_channels), v2=total_deleted, v3=channel.mention, v4=channel_deleted)

                    try:
                        await interaction.edit_original_response(embed=progress_embed)
                    except:
                        pass

                    # pause between channels
                    await asyncio.sleep(1)

                except discord.Forbidden:
                    processed_channels += 1
                    continue
                except Exception as e:
                    processed_channels += 1
                    print(f"Error in channel {channel.name}: {e}")
                    continue

            # embed final
            final_embed = discord.Embed(
                title=t(L, "clearuser.014"),
                color=0x00ff00
            )

            final_embed.add_field(
                name=t(L, "clearuser.015"),
                value=t(L, "clearuser.016", v0=total_deleted, v1=processed_channels, v2=len(target_channels), v3=user.mention, v4=days),
                inline=False
            )

            final_embed.set_footer(text=t(L, "clearuser.017", v0=interaction.user))

            await interaction.edit_original_response(embed=final_embed)

            # log the action
            if hasattr(self.bot, 'log_bot_action'):
                await self.bot.log_bot_action(
                    interaction.guild,
                    interaction.user,
                    "Clear User",
                    user,
                    t(L, "clearuser.022", v0=total_deleted, v1=processed_channels)
                )

        async def cancel_callback(button_interaction):
            if button_interaction.user != interaction.user:
                await button_interaction.response.send_message(
                    t(L, "clearuser.023"),
                    ephemeral=True
                )
                return

            cancel_embed = discord.Embed(
                title=t(L, "clearuser.018"),
                description=t(L, "clearuser.019"),
                color=0xff0000
            )

            await button_interaction.response.edit_message(embed=cancel_embed, view=None)

        confirm_button.callback = confirm_callback
        cancel_button.callback = cancel_callback

        view.add_item(confirm_button)
        view.add_item(cancel_button)

        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

async def setup(bot):
    await bot.add_cog(ClearUser(bot))
