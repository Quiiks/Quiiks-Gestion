import discord

pinmsg_command = {
    'name': 'pinmsg',
    'description': 'Pin or unpin a message in the current channel'
}

async def pinmsg(interaction: discord.Interaction, message_id: str, action: str = "pin"):
    """Pin or unpin a message"""
    
    # permission check
    if not interaction.user.guild_permissions.manage_messages:
        embed = discord.Embed(
            title="❌ Permission denied",
            description="You don't have permission to manage messages.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # check de l'action
    if action.lower() not in ["pin", "unpin"]:
        embed = discord.Embed(
            title="❌ Invalid action",
            description="The action must be 'pin' or 'unpin'.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    try:
        # convert the message ID
        message_id = int(message_id)
    except ValueError:
        embed = discord.Embed(
            title="❌ Invalid ID",
            description="The message ID must be a valid number.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    try:
        # on fetch le message
        message = await interaction.channel.fetch_message(message_id)
        
        if action.lower() == "pin":
            # check if the message is already pinned
            if message.pinned:
                embed = discord.Embed(
                    title="⚠️ Message already pinned",
                    description="This message is already pinned in this channel.",
                    color=0xffa500
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return
            
            # check le nb de messages epingles (limite discord : 50)
            pinned_messages = await interaction.channel.pins()
            if len(pinned_messages) >= 50:
                embed = discord.Embed(
                    title="❌ Limit reached",
                    description="This channel has already reached the limit of 50 pinned messages.",
                    color=0xff0000
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return
            
            # pin the message
            await message.pin()
            
            embed = discord.Embed(
                title="📌 Message pinned",
                description="The message has been pinned successfully.",
                color=0x00ff00
            )
            
        else:  # on desepingle
            # check if the message is pinned
            if not message.pinned:
                embed = discord.Embed(
                    title="⚠️ Message not pinned",
                    description="This message is not pinned in this channel.",
                    color=0xffa500
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return
            
            # unpin le message
            await message.unpin()
            
            embed = discord.Embed(
                title="📌 Message unpinned",
                description="The message has been unpinned successfully.",
                color=0x00ff00
            )
        
        # add information about the message
        embed.add_field(
            name="📝 Message",
            value=f"[Go to message](https://discord.com/channels/{interaction.guild.id}/{interaction.channel.id}/{message_id})",
            inline=True
        )
        
        embed.add_field(
            name="👤 Message author",
            value=message.author.mention,
            inline=True
        )
        
        embed.add_field(
            name="👮 Action performed by",
            value=interaction.user.mention,
            inline=True
        )
        
        # apercu du contenu du message (limite)
        if message.content:
            content_preview = message.content[:100] + "..." if len(message.content) > 100 else message.content
            embed.add_field(
                name="📄 Content",
                value=f"```{content_preview}```",
                inline=False
            )
        
        embed.set_footer(
            text=f"Message ID: {message_id}",
            icon_url=interaction.client.user.display_avatar.url
        )
        
        await interaction.response.send_message(embed=embed)
        
        # log the action (if a logs system is configured)
        try:
            action_text = "pinned" if action.lower() == "pin" else "unpinned"
            log_embed = discord.Embed(
                title=f"📌 Message {action_text}",
                description=f"**Channel:** {interaction.channel.mention}\n"
                           f"**Message:** [Go to message](https://discord.com/channels/{interaction.guild.id}/{interaction.channel.id}/{message_id})\n"
                           f"**Message author:** {message.author.mention}\n"
                           f"**Action by:** {interaction.user.mention}",
                color=0x3498db,
                timestamp=discord.utils.utcnow()
            )
            
            if message.content:
                content_preview = message.content[:200] + "..." if len(message.content) > 200 else message.content
                log_embed.add_field(name="Content", value=f"```{content_preview}```", inline=False)
            
            log_embed.set_footer(text="Moderation • Messages", icon_url=interaction.client.user.display_avatar.url)
            
            # tu peux remplacer cette partie par ton propre systeme de logs
            # for example: await log_channel.send(embed=log_embed)
            
        except Exception:
            # ignore les erreurs de log pour pas affecter la commande
            pass
        
    except discord.NotFound:
        embed = discord.Embed(
            title="❌ Message not found",
            description="The message with this ID does not exist in this channel.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ Permission denied",
            description="I don't have permission to pin/unpin messages in this channel.",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        
    except discord.HTTPException as e:
        embed = discord.Embed(
            title="❌ Error",
            description=f"An error occurred:\n```{str(e)}```",
            color=0xff0000
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
