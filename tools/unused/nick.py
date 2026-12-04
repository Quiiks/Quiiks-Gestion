import discord

nick_command = {
    'name': 'nick',
    'description': 'Change a member\'s nickname on the server'
}

async def nick(interaction: discord.Interaction, member: discord.Member, nickname: str = None):
    """Change a member's nickname"""
    
    # permission check
    if not interaction.user.guild_permissions.manage_nicknames:
        embed = discord.Embed(
            title="❌ Permission denied",
            description="You don't have permission to manage nicknames.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # check de la hierarchie des roles
    if member.top_role >= interaction.user.top_role and interaction.user.id != interaction.guild.owner_id:
        embed = discord.Embed(
            title="❌ Insufficient hierarchy",
            description="You cannot change this member's nickname because they have a role equal to or higher than yours.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # check whether the bot can edit this member
    if member.top_role >= interaction.guild.me.top_role:
        embed = discord.Embed(
            title="❌ Insufficient permission",
            description="I cannot change this member's nickname because they have a role higher than mine.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # on peut pas edit le owner du serv
    if member.id == interaction.guild.owner_id and interaction.user.id != interaction.guild.owner_id:
        embed = discord.Embed(
            title="❌ Action forbidden",
            description="You cannot change the server owner's nickname.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # nickname length check
    if nickname and len(nickname) > 32:
        embed = discord.Embed(
            title="❌ Nickname too long",
            description="The nickname cannot exceed 32 characters.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # sauvegarde l'ancien pseudo
    old_nickname = member.display_name
    
    try:
        # change the nickname
        await member.edit(nick=nickname)
        
        # cree l'embed de confirmation
        embed = discord.Embed(
            title="✅ Nickname changed",
            color=0x00ff00
        )
        
        embed.add_field(
            name="👤 Member",
            value=member.mention,
            inline=True
        )
        
        embed.add_field(
            name="📝 Old nickname",
            value=old_nickname,
            inline=True
        )
        
        embed.add_field(
            name="🆕 New nickname",
            value=nickname if nickname else member.name,
            inline=True
        )
        
        embed.add_field(
            name="👮 Moderated by",
            value=interaction.user.mention,
            inline=False
        )
        
        embed.set_footer(
            text=f"Member ID: {member.id}",
            icon_url=member.display_avatar.url
        )
        
        await interaction.response.send_message(embed=embed)
        
        # log the action (if a logging system is configured)
        try:
            # essaie d'envoyer un log dans le salon de logs si y en a un
            # this code can be adapted to your logging system
            log_embed = discord.Embed(
                title="📝 Nickname changed",
                description=f"**Member:** {member.mention} ({member.id})\n"
                           f"**Old nickname:** {old_nickname}\n"
                           f"**New nickname:** {nickname if nickname else member.name}\n"
                           f"**Moderated by:** {interaction.user.mention}",
                color=0xffa500,
                timestamp=discord.utils.utcnow()
            )
            log_embed.set_footer(text="Moderation • Nickname", icon_url=interaction.client.user.display_avatar.url)
            
            # tu peux remplacer cette partie par ton systeme de logs
            # for example: await log_channel.send(embed=log_embed)
            
        except Exception:
            # ignore les erreurs de log pour pas casser la commande principale
            pass
            
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ Permission denied",
            description="I don't have permission to change this nickname.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        
    except discord.HTTPException as e:
        embed = discord.Embed(
            title="❌ Error",
            description=f"An error occurred while changing the nickname:\n```{str(e)}```",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
