import discord
import json
import os
from datetime import datetime

kick_command = {
    'name': 'kick',
    'description': 'Kick a user from the server'
}

def add_sanction_to_history(guild_id, user_id, sanction_type, reason, moderator_id, moderator_name):
    """Add a sanction to the history"""
    sanctions_file = os.path.join("data", "sanctions.json")
    
    try:
        if os.path.exists(sanctions_file):
            with open(sanctions_file, 'r', encoding='utf-8') as f:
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
    
    # check whether the structure is correct (list) or old one (dict)
    if isinstance(sanctions[guild_id][user_id], dict):
        # convertit l'ancienne structure en la nouvelle
        old_data = sanctions[guild_id][user_id]
        sanctions[guild_id][user_id] = []
        
        # migrate existing data if any exists
        for sanction_type in ['kicks', 'bans', 'timeouts']:
            if sanction_type in old_data:
                for sanction in old_data[sanction_type]:
                    sanctions[guild_id][user_id].append({
                        "type": sanction_type[:-1],  # enleve le 's' a la fin
                        "reason": sanction.get("reason", "No reason"),
                        "moderator_id": sanction.get("moderator", "Unknown"),
                        "moderator_name": sanction.get("moderator", "Unknown"),
                        "timestamp": sanction.get("timestamp", datetime.now().isoformat())
                    })
    
    sanction_data = {
        "type": sanction_type,
        "reason": reason,
        "moderator_id": moderator_id,
        "moderator_name": moderator_name,
        "timestamp": datetime.now().isoformat()
    }
    
    sanctions[guild_id][user_id].append(sanction_data)
    
    # save
    os.makedirs("data", exist_ok=True)
    with open(sanctions_file, 'w', encoding='utf-8') as f:
        json.dump(sanctions, f, indent=4, ensure_ascii=False)

async def kick(ctx, user: discord.Member, reason: str = "No reason provided") -> None:
    """
    Kick a user from the server

    Parameters
    ----------
    - user: :class:`discord.Member`
        The user to kick
    - reason: :class:`str`
        The kick reason | _default_: `Kicked by {ctx.user} - No reason provided`

    Returns
    -------
    None
    """

    # check la permission kick du user
    if not ctx.user.guild_permissions.kick_members:
        embed = discord.Embed(
            title="❌ Error",
            description="You do not have permission to kick members.",
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
        return

    # check that the user can kick this member
    if user.top_role >= ctx.user.top_role and ctx.user != ctx.guild.owner:
        embed = discord.Embed(
            title="❌ Error",
            description="You cannot kick this member because they have a role higher than or equal to yours.",
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
        return

    # check que le bot peut kick ce membre
    if user.top_role >= ctx.guild.me.top_role:
        embed = discord.Embed(
            title="❌ Error",
            description="I cannot kick this member because they have a role higher than or equal to mine.",
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
        return

    # check that the member is not the server owner
    if user == ctx.guild.owner:
        embed = discord.Embed(
            title="❌ Error",
            description="I cannot kick the server owner.",
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
        return
    
    try:
        # kick le membre
        await user.kick(reason=f"Kicked by {ctx.user} - {reason}")
        
        # add to the sanction history
        add_sanction_to_history(
            ctx.guild.id, 
            user.id, 
            "kick", 
            reason, 
            ctx.user.id, 
            ctx.user.display_name
        )
        
        # log l'action du bot
        try:
            await ctx.client.log_bot_action(
                ctx.guild,
                ctx.user,
                "kick",
                user,
                f"Reason: {reason}"
            )
        except:
            pass  # do not break the command if logging fails
        
        # cree un embed de confirmation
        embed = discord.Embed(
            title="👢 Member kicked",
            description=f"{user.mention} was kicked from the server",
            color=0xff9500
        )
        embed.add_field(name="👤 Member", value=f"{user} ({user.id})", inline=True)
        embed.add_field(name="👮 Moderator", value=f"{ctx.user} ({ctx.user.id})", inline=True)
        embed.add_field(name="📝 Reason", value=reason, inline=False)
        embed.set_footer(text=f"Member ID: {user.id}")
        embed.timestamp = discord.utils.utcnow()
        
        await ctx.response.send_message(embed=embed, ephemeral=False)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ Error",
            description="I do not have the necessary permissions to kick this member.",
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
    except discord.HTTPException as e:
        embed = discord.Embed(
            title="❌ Error",
            description=f"An error occurred: {e}",
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
