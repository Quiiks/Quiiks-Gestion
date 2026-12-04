import discord

from i18n import tr

unban_command = {
    'name': 'unban',
    'description': 'Unban a user from the server'
}

async def unban(ctx, user: discord.User, reason: str = "No reason provided"):
    """
    Unban a user from the server.

    Parameters
    ----------
    - user: :class:`discord.User`
        The user to unban
    - reason: :class:`str`
        The unban reason | _default_: `Unban by {ctx.user} - No reason provided`

    Returns
    -------
    None
    """
    # on check les permissions
    if not ctx.user.guild_permissions.ban_members:
        embed = discord.Embed(
            title=tr(ctx, en="❌ Error", fr="❌ Erreur"),
            description=tr(ctx, en="You do not have permission to unban members.",
                           fr="Vous n'avez pas la permission de débannir des membres."),
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
        return

    try:
        # on unban l'user
        await ctx.guild.unban(user, reason=f"Unban by {ctx.user} - {reason}")

        # log the action
        try:
            await ctx.client.log_bot_action(
                ctx.guild,
                ctx.user,
                "unban",
                user,
                tr(ctx, en=f"Reason: {reason}", fr=f"Raison : {reason}")
            )
        except:
            pass  # on crash pas la commande si le log rate

        # create a confirmation embed
        embed = discord.Embed(
            title=tr(ctx, en="✅ Member unbanned", fr="✅ Membre débanni"),
            description=tr(ctx, en=f"{user.mention} has been unbanned from the server",
                           fr=f"{user.mention} a été débanni du serveur"),
            color=0x00ff00
        )
        embed.add_field(name=tr(ctx, en="👤 User", fr="👤 Utilisateur"),
                        value=f"{user} ({user.id})", inline=True)
        embed.add_field(name=tr(ctx, en="👮 Moderator", fr="👮 Modérateur"),
                        value=f"{ctx.user} ({ctx.user.id})", inline=True)
        embed.add_field(name=tr(ctx, en="📝 Reason", fr="📝 Raison"), value=reason, inline=False)
        embed.set_footer(text=tr(ctx, en=f"User ID: {user.id}", fr=f"ID de l'utilisateur : {user.id}"))
        embed.timestamp = discord.utils.utcnow()

        await ctx.response.send_message(embed=embed, ephemeral=False)

    except discord.NotFound:
        embed = discord.Embed(
            title=tr(ctx, en="❌ Error", fr="❌ Erreur"),
            description=tr(ctx, en="That user is not banned or does not exist.",
                           fr="Cet utilisateur n'est pas banni ou n'existe pas."),
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
    except discord.Forbidden:
        embed = discord.Embed(
            title=tr(ctx, en="❌ Error", fr="❌ Erreur"),
            description=tr(ctx, en="I don't have the necessary permissions to unban this user.",
                           fr="Je n'ai pas les permissions nécessaires pour débannir cet utilisateur."),
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
    except discord.HTTPException as e:
        embed = discord.Embed(
            title=tr(ctx, en="❌ Error", fr="❌ Erreur"),
            description=tr(ctx, en=f"An error occurred: {e}", fr=f"Une erreur s'est produite : {e}"),
            color=0xff0000
        )
        await ctx.response.send_message(embed=embed, ephemeral=True)
