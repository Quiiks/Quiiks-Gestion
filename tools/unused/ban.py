import discord
import json
import os
from datetime import datetime

ban_command = {
    "name": "ban",
    "description": "Ban a user from the server"
}


def add_sanction_to_history(guild_id, user_id, sanction_type, reason, moderator_id, moderator_name):
    """Add a sanction to the history"""
    sanctions_file = os.path.join("data", "sanctions.json")

    try:
        if os.path.exists(sanctions_file):
            with open(sanctions_file, "r", encoding="utf-8") as f:
                sanctions = json.load(f)
        else:
            sanctions = {}
    except (FileNotFoundError, json.JSONDecodeError):
        sanctions = {}

    guild_id = str(guild_id)
    user_id = str(user_id)

    if guild_id not in sanctions:
        sanctions[guild_id] = {}

    if user_id not in sanctions[guild_id]:
        sanctions[guild_id][user_id] = []

    # check if the structure is correct (list) or legacy (dict)
    if isinstance(sanctions[guild_id][user_id], dict):
        # convertit l'ancienne structure en la nouvelle
        old_data = sanctions[guild_id][user_id]
        sanctions[guild_id][user_id] = []

        # migrate existing data if present
        for old_sanction_type in ["kicks", "bans", "timeouts"]:
            if old_sanction_type in old_data:
                for sanction in old_data[old_sanction_type]:
                    sanctions[guild_id][user_id].append(
                        {
                            "type": old_sanction_type[:-1],
                            "reason": sanction.get("reason", "No reason provided"),
                            "moderator_id": sanction.get("moderator", "Unknown"),
                            "moderator_name": sanction.get("moderator", "Unknown"),
                            "timestamp": sanction.get("timestamp", datetime.now().isoformat()),
                        }
                    )

    sanction_data = {
        "type": sanction_type,
        "reason": reason,
        "moderator_id": moderator_id,
        "moderator_name": moderator_name,
        "timestamp": datetime.now().isoformat(),
    }

    sanctions[guild_id][user_id].append(sanction_data)

    # save
    os.makedirs("data", exist_ok=True)
    with open(sanctions_file, "w", encoding="utf-8") as f:
        json.dump(sanctions, f, indent=4, ensure_ascii=False)


async def ban(interaction: discord.Interaction, user: discord.Member, reason: str = "No reason provided"):
    # check permissions
    if not interaction.user.guild_permissions.ban_members:
        embed = discord.Embed(
            title="❌ Error",
            description="You do not have permission to ban members.",
            color=0xff0000,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # on check si le user peut ban ce member
    if user.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
        embed = discord.Embed(
            title="❌ Error",
            description="You cannot ban this member because they have a role higher or equal to yours.",
            color=0xff0000,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # check whether the bot can ban this member
    if user.top_role >= interaction.guild.me.top_role:
        embed = discord.Embed(
            title="❌ Error",
            description="I cannot ban this member because they have a role higher or equal to mine.",
            color=0xff0000,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # check que le membre est pas le owner du serv
    if user == interaction.guild.owner:
        embed = discord.Embed(
            title="❌ Error",
            description="I cannot ban the server owner.",
            color=0xff0000,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    try:
        # ban the member
        await user.ban(reason=reason)

        # ajoute dans l'historique des sanctions
        add_sanction_to_history(
            interaction.guild.id,
            user.id,
            "ban",
            reason,
            interaction.user.id,
            interaction.user.display_name,
        )

        # log the bot action
        try:
            await interaction.client.log_bot_action(
                interaction.guild,
                interaction.user,
                "ban",
                user,
                f"Reason: {reason}",
            )
        except:
            pass  # on fait pas planter la commande si le log rate

        embed = discord.Embed(
            title="🔨 Member banned",
            description=f"{user.mention} has been banned from the server",
            color=0xff0000,
        )
        embed.add_field(name="👤 Member", value=f"{user} ({user.id})", inline=True)
        embed.add_field(name="👮 Moderator", value=f"{interaction.user} ({interaction.user.id})", inline=True)
        embed.add_field(name="📝 Reason", value=reason, inline=False)
        embed.set_footer(text=f"Member ID: {user.id}")
        embed.timestamp = discord.utils.utcnow()

        await interaction.response.send_message(embed=embed)

    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ Error",
            description="I do not have the necessary permissions to ban this member.",
            color=0xff0000,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
    except discord.HTTPException as e:
        embed = discord.Embed(
            title="❌ Error",
            description=f"An error occurred: {e}",
            color=0xff0000,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
