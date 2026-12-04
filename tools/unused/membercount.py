import discord

membercount_command = {
    'name': 'membercount',
    'description': 'Show the number of members on the server'
}

async def membercount(interaction: discord.Interaction):
    """Show the number of members on the server"""
    guild = interaction.guild
    
    if not guild:
        await interaction.response.send_message("❌ This command can only be used in a server.", ephemeral=True)
        return
    
    # on calcule les stats
    total_members = guild.member_count
    humans = len([member for member in guild.members if not member.bot])
    bots = len([member for member in guild.members if member.bot])
    online_members = len([member for member in guild.members if member.status != discord.Status.offline and not member.bot])
    
    # create the embed
    embed = discord.Embed(
        title=f"👥 Member statistics",
        description=f"**{guild.name}**",
        color=0x2f3136
    )
    
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    
    # on ajoute les champs
    embed.add_field(
        name="📊 Total",
        value=f"**{total_members}** members",
        inline=True
    )
    
    embed.add_field(
        name="👤 Humans",
        value=f"**{humans}** members",
        inline=True
    )
    
    embed.add_field(
        name="🤖 Bots",
        value=f"**{bots}** bots",
        inline=True
    )
    
    embed.add_field(
        name="🟢 Online",
        value=f"**{online_members}** online",
        inline=True
    )
    
    # calculate the activity percentage
    if total_members > 0:
        activity_percentage = round((online_members / humans) * 100, 1) if humans > 0 else 0
        embed.add_field(
            name="📈 Activity",
            value=f"**{activity_percentage}%** active",
            inline=True
        )
    
    # barre de progression visuelle
    if humans > 0:
        progress_bar_length = 10
        filled_length = int(progress_bar_length * online_members / humans)
        bar = "🟩" * filled_length + "⬜" * (progress_bar_length - filled_length)
        embed.add_field(
            name="📊 Visual activity",
            value=bar,
            inline=False
        )
    
    embed.set_footer(
        text=f"Statistics • {guild.name}",
        icon_url=interaction.client.user.display_avatar.url
    )
    
    await interaction.response.send_message(embed=embed)
