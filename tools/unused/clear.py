import discord
import asyncio  # importing asyncio to add delays for message deletion
from datetime import datetime

# stockage des messages supprimes par salon (pour la commande snipe)
deleted_messages = {}

clear_command = {
    "name": "clear",
    "description": "Delete a number of messages",
}

snipe_command = {
    "name": "snipe",
    "description": "View the last deleted message",
}


async def clear(ctx, amount: int, user: discord.Member = None) -> None:
    """
    Delete a certain number of messages from the context channel

    Parameters
    ----------
    - amount: :class:`int`
        Number of messages to delete
    - user: :class:`discord.Member`, optional
        If provided, deletes all messages from the specified user and overrides the amount

    Returns
    -------
    None
    """

    # check user permissions
    if not ctx.user.guild_permissions.manage_messages:
        await ctx.response.send_message("❌ You do not have permission to delete messages!", ephemeral=True)
        return

    # repond direct pour eviter les timeouts
    await ctx.response.send_message("Deleting messages...", ephemeral=True)

    try:
        if user is None:
            # delete messages without user filtering
            messages = [message async for message in ctx.channel.history(limit=amount)]
            deleted_count = 0

            if messages:
                for message in messages:
                    try:
                        await message.delete()
                        deleted_count += 1
                    except discord.errors.NotFound:
                        # message deja supprime, on continue
                        pass
                    except discord.errors.Forbidden:
                        # no permission to delete this message, continue
                        pass

            # envoie le message de confirmation
            msg = await ctx.channel.send(f"✅ {deleted_count} messages have been deleted!")
            await asyncio.sleep(2)  # wait 2 seconds before deleting the confirmation message
            try:
                await msg.delete()
            except discord.errors.NotFound:
                pass  # message deja supprime

            # log the action
            try:
                await ctx.client.log_bot_action(
                    ctx.guild,
                    ctx.user,
                    "Clear Messages",
                    ctx.channel,
                    f"Deleted {deleted_count} messages in {ctx.channel.name}",
                )
            except Exception as log_error:
                print(f"Error while logging clear: {log_error}")

        else:
            # supprime les messages du user precis
            messages = [message async for message in ctx.channel.history(limit=1000)]  # limit to avoid timeouts
            user_messages = [message for message in messages if message.author == user]
            deleted_count = 0

            if user_messages:
                for message in user_messages:
                    try:
                        await message.delete()
                        deleted_count += 1
                    except discord.errors.NotFound:
                        # message deja supprime, on continue
                        pass
                    except discord.errors.Forbidden:
                        # no permission to delete this message, continue
                        pass

            # envoie le message de confirmation
            msg = await ctx.channel.send(f"✅ {deleted_count} messages from {user.display_name} have been deleted!")
            await asyncio.sleep(2)  # wait 2 seconds before deleting the confirmation message
            try:
                await msg.delete()
            except discord.errors.NotFound:
                pass  # message deja supprime

            # log the action
            try:
                await ctx.client.log_bot_action(
                    ctx.guild,
                    ctx.user,
                    "Clear Messages (User)",
                    user,
                    f"Deleted {deleted_count} messages from {user.display_name} in {ctx.channel.name}",
                )
            except Exception as log_error:
                print(f"Error while logging clear user: {log_error}")

    except Exception as e:
        # si une erreur arrive, on utilise followup car l'interaction a deja ete repondue
        try:
            await ctx.followup.send(f"❌ An error occurred while deleting messages: {e}", ephemeral=True)
        except:
            # if followup also fails, at least log the error
            print(f"Error during clear and followup: {e}")


def store_deleted_message(message):
    """Store a deleted message for the snipe command"""
    if not message.author.bot:  # stocke pas les messages du bot
        deleted_messages[message.channel.id] = {
            "content": message.content,
            "author": message.author,
            "avatar_url": message.author.display_avatar.url,
            "timestamp": datetime.now(),
            "attachments": [att.url for att in message.attachments] if message.attachments else [],
        }


async def snipe(ctx) -> None:
    """
    Show the last deleted message in this channel

    Parameters
    ----------
    ctx: :class:`discord.Interaction`
        The Discord interaction context

    Returns
    -------
    None
    """

    # check whether a deleted message exists for this channel
    if ctx.channel.id not in deleted_messages:
        await ctx.response.send_message("❌ No recent deleted message in this channel.", ephemeral=True)
        return

    msg_data = deleted_messages[ctx.channel.id]

    # cree l'embed pour afficher le message supprime
    embed = discord.Embed(
        title="🕵️ Deleted Message",
        description=msg_data["content"] if msg_data["content"] else "*[Message without text content]*",
        color=0xff6b6b,
        timestamp=msg_data["timestamp"],
    )

    embed.set_author(
        name=msg_data["author"].display_name,
        icon_url=msg_data["avatar_url"],
    )

    embed.set_footer(text=f"ID: {msg_data['author'].id}")

    # add attachments if any existed
    if msg_data["attachments"]:
        attachments_text = "\n".join([f"[Attachment]({url})" for url in msg_data["attachments"]])
        embed.add_field(name="📎 Attachments", value=attachments_text, inline=False)

    await ctx.response.send_message(embed=embed, ephemeral=True)
