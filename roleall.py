# =================================================================
# COMMANDE ROLEALL - style Draftbot
# =================================================================
# ajoute ou enleve un role a tous les membres du serveur
# =================================================================

import discord
from discord.ext import commands
from discord import app_commands
import asyncio

from i18n import get_language, t
from config import MAIN_OWNER_ID

class RoleAll(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def is_owner(self, user_id: int) -> bool:
        """Check whether the user is a bot owner."""
        if user_id == MAIN_OWNER_ID:
            return True

        try:
            import json
            with open('data/bot_owners.json', 'r') as f:
                data = json.load(f)
                principal_owners = data.get('principal_owners', [])
                owners = data.get('owners', [])
                return user_id in principal_owners or user_id in owners
        except:
            return False

    @app_commands.command(name="roleall", description="👑 Add or remove a role for all members")
    @app_commands.describe(
        action="Action to perform",
        role="Role to add or remove",
        include_bots="Include bots in the action (default: No)"
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="Add the role", value="add"),
        app_commands.Choice(name="Remove the role", value="remove")
    ])
    async def roleall(
        self,
        interaction: discord.Interaction,
        action: str,
        role: discord.Role,
        include_bots: bool = False
    ):
        """Add or remove a role for all members of the server"""
        L = get_language(interaction)

        # permission check
        if not interaction.user.guild_permissions.manage_roles and not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "roleall.008"),
                ephemeral=True
            )
            return

        # checks de securite
        if role.position >= interaction.guild.me.top_role.position:
            await interaction.response.send_message(
                t(L, "role_management.015", v0=role.mention),
                ephemeral=True
            )
            return

        if role.position >= interaction.user.top_role.position and not await self.is_owner(interaction.user.id):
            await interaction.response.send_message(
                t(L, "role_management.016", v0=role.mention),
                ephemeral=True
            )
            return

        if role.managed:
            await interaction.response.send_message(
                t(L, "role_management.017", v0=role.mention),
                ephemeral=True
            )
            return

        # filter members
        members_to_process = [
            member for member in interaction.guild.members
            if include_bots or not member.bot
        ]

        if action == "add":
            members_to_process = [m for m in members_to_process if role not in m.roles]
            action_text = t(L, "roleall.001")
            action_emoji = "➕"
        else:
            members_to_process = [m for m in members_to_process if role in m.roles]
            action_text = t(L, "roleall.002")
            action_emoji = "➖"

        if not members_to_process:
            status_text = t(L, "roleall.003") if action == "add" else t(L, "roleall.004")
            await interaction.response.send_message(
                t(L, "roleall.009", v0=status_text, v1=role.mention),
                ephemeral=True
            )
            return

        # confirmation avec embed
        embed = discord.Embed(
            title=f"{action_emoji} " + t(L, "roleall.010"),
            description=t(L, "roleall.005", v0=action_text.capitalize(), v1=role.mention, v2=len(members_to_process), v3='Yes' if include_bots else 'No', v4='Oui' if include_bots else 'Non'),
            color=0x00ff00 if action == "add" else 0xff0000
        )

        embed.add_field(
            name=t(L, "clearuser.003"),
            value=t(L, "roleall.006"),
            inline=False
        )

        embed.set_footer(text=t(L, "roleall.007"))

        # confirmation buttons
        view = discord.ui.View(timeout=30)

        confirm_button = discord.ui.Button(
            label=t(L, "clearuser.007"),
            style=discord.ButtonStyle.success
        )

        cancel_button = discord.ui.Button(
            label=t(L, "annonce.054"),
            style=discord.ButtonStyle.danger
        )

        async def confirm_callback(button_interaction):
            if button_interaction.user != interaction.user:
                await button_interaction.response.send_message(
                    t(L, "moderation_advanced.030"),
                    ephemeral=True
                )
                return

            await button_interaction.response.defer()

            # embed de progression
            progress_embed = discord.Embed(
                title=t(L, "roleall.011", v0=action_text.capitalize()),
                description=t(L, "roleall.012", v0=len(members_to_process)),
                color=0xffa500
            )

            await interaction.edit_original_response(embed=progress_embed, view=None)

            success_count = 0
            error_count = 0

            for i, member in enumerate(members_to_process):
                try:
                    if action == "add":
                        await member.add_roles(role, reason=f"RoleAll by {interaction.user}")
                    else:
                        await member.remove_roles(role, reason=f"RoleAll by {interaction.user}")

                    success_count += 1

                    # update the progress every 10 members
                    if i % 10 == 0 or i == len(members_to_process) - 1:
                        progress_embed.description = t(L, "roleall.018", v0=i + 1, v1=len(members_to_process))
                        try:
                            await interaction.edit_original_response(embed=progress_embed)
                        except:
                            pass

                    # pause pour eviter les rate limits
                    if i % 5 == 0:
                        await asyncio.sleep(1)

                except discord.Forbidden:
                    error_count += 1
                except discord.HTTPException:
                    error_count += 1
                    await asyncio.sleep(2)  # longer pause in case of an HTTP error
                except Exception:
                    error_count += 1

            # embed final
            final_embed = discord.Embed(
                title=t(L, "roleall.013"),
                color=0x00ff00
            )

            final_embed.add_field(
                name=t(L, "clearuser.015"),
                value=t(L, "roleall.014", v0=success_count, v1=error_count, v2=len(members_to_process)),
                inline=True
            )

            final_embed.add_field(
                name=t(L, "roleall.015"),
                value=role.mention,
                inline=True
            )

            final_embed.add_field(
                name=t(L, "role.013"),
                value=action_text.capitalize(),
                inline=True
            )

            if error_count > 0:
                final_embed.add_field(
                    name=t(L, "roleall.019"),
                    value=t(L, "roleall.020"),
                    inline=False
                )

            final_embed.set_footer(text=t(L, "clearuser.017", v0=interaction.user))

            await interaction.edit_original_response(embed=final_embed)

            # log the action
            if hasattr(self.bot, 'log_bot_action'):
                await self.bot.log_bot_action(
                    interaction.guild,
                    interaction.user,
                    f"RoleAll {action_text}",
                    role,
                    t(L, "roleall.021", v0=success_count)
                )

        async def cancel_callback(button_interaction):
            if button_interaction.user != interaction.user:
                await button_interaction.response.send_message(
                    t(L, "moderation_advanced.035"),
                    ephemeral=True
                )
                return

            cancel_embed = discord.Embed(
                title=t(L, "roleall.016"),
                description=t(L, "roleall.017"),
                color=0xff0000
            )

            await button_interaction.response.edit_message(embed=cancel_embed, view=None)

        confirm_button.callback = confirm_callback
        cancel_button.callback = cancel_callback

        view.add_item(confirm_button)
        view.add_item(cancel_button)

        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

async def setup(bot):
    await bot.add_cog(RoleAll(bot))
