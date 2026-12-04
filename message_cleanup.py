# =================================================================
# COMMANDES CLEANUP ET SNIPE
# =================================================================
# Clear et Snipe pour gerer les messages
# =================================================================

import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime, timedelta
import asyncio

from i18n import t

class MessageCleanup(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # this uses store_deleted_message from the main bot file

    @app_commands.command(name="clear", description="🗑️ Delete messages")
    @app_commands.describe(
        amount="Number of messages to delete (1-100)",
        user="Specific user whose messages to delete",
        reason="Reason for deletion"
    )
    async def clear_messages(
        self,
        interaction: discord.Interaction,
        amount: int,
        user: discord.Member = None,
        reason: str = None
    ):
        """Delete messages in the current channel"""
        if reason is None:
            reason = t(interaction, "message_cleanup.001")

        # check la permission
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message(
                t(interaction, "message_cleanup.004"),
                ephemeral=True
            )
            return

        # amount check
        if amount < 1 or amount > 100:
            await interaction.response.send_message(
                t(interaction, "message_cleanup.005"),
                ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)

        try:
            # fonction pour filtrer les messages
            def check(message):
                if user:
                    return message.author == user
                return True

            # delete the messages
            if user:
                # si un user precis est cible, on fetch plus de messages pour compenser
                messages = []
                async for message in interaction.channel.history(limit=amount * 5):
                    if message.author == user:
                        messages.append(message)
                        if len(messages) >= amount:
                            break

                deleted_count = 0
                for message in messages:
                    try:
                        await message.delete()
                        deleted_count += 1
                        await asyncio.sleep(0.5)  # pause to avoid rate limits
                    except:
                        continue

            else:
                # supprime tous les messages recents
                deleted = await interaction.channel.purge(
                    limit=amount,
                    check=lambda m: not m.pinned  # do not delete pinned messages
                )
                deleted_count = len(deleted)

            # embed de confirmation
            embed = discord.Embed(
                title=t(interaction, "message_cleanup.006"),
                description=t(interaction, "message_cleanup.007", v0=deleted_count),
                color=0x00ff00
            )

            embed.add_field(name=t(interaction, "message_cleanup.008"), value=interaction.channel.mention, inline=True)
            embed.add_field(name=t(interaction, "message_cleanup.009"), value=interaction.user.mention, inline=True)

            if user:
                embed.add_field(name=t(interaction, "message_cleanup.015"), value=user.mention, inline=True)

            embed.add_field(name=t(interaction, "message_cleanup.010"), value=reason, inline=False)
            embed.set_footer(text=t(interaction, "message_cleanup.011"))

            # send the confirmation message and delete it after 10 seconds
            confirmation = await interaction.followup.send(embed=embed, ephemeral=False)

            # supprime le message de confirm apres 10 sec
            await asyncio.sleep(10)
            try:
                await confirmation.delete()
            except:
                pass

            # log the action
            if hasattr(self.bot, 'log_bot_action'):
                await self.bot.log_bot_action(
                    interaction.guild,
                    interaction.user,
                    "Clear Messages",
                    interaction.channel,
                    t(interaction, "message_cleanup.016", v0=deleted_count, v1=f' from {user}' if user else '', v2=reason, v3=f' de {user}' if user else '')
                )

        except discord.Forbidden:
            await interaction.followup.send(
                t(interaction, "message_cleanup.017"),
                ephemeral=True
            )
        except Exception as e:
            await interaction.followup.send(
                t(interaction, "Giveaway.037", v0=str(e)),
                ephemeral=True
            )

    @app_commands.command(name="snipe", description="👀 View the last deleted message")
    async def snipe_message(self, interaction: discord.Interaction):
        """Show the last deleted message in this channel"""

        # accede aux messages supprimes stockes dans le bot principal
        if not hasattr(self.bot, 'deleted_messages') or interaction.channel.id not in self.bot.deleted_messages:
            await interaction.response.send_message(
                t(interaction, "message_cleanup.012")
            )
            return

        deleted_msg = self.bot.deleted_messages[interaction.channel.id]

        embed = discord.Embed(
            title=t(interaction, "message_cleanup.002"),
            description=deleted_msg['content'] or t(interaction, "message_cleanup.013"),
            color=0xff6b6b,
            timestamp=deleted_msg['created_at']
        )

        embed.set_author(
            name=deleted_msg['author'].display_name,
            icon_url=deleted_msg['author'].display_avatar.url
        )

        # add attachments if there are any
        if deleted_msg['attachments']:
            attachments_text = "\n".join([f"[{att.split('/')[-1]}]({att})" for att in deleted_msg['attachments']])
            embed.add_field(
                name=t(interaction, "message_cleanup.014"),
                value=attachments_text,
                inline=False
            )

        embed.set_footer(text=t(interaction, "message_cleanup.003", v0=interaction.channel.name))

        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(MessageCleanup(bot))
