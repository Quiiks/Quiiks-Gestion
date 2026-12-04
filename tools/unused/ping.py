import discord
from discord import app_commands

from i18n import tr

# configuration of the ping command
ping_command = {
    'name': 'ping',
    'description': '🏓 Show the bot latency'
}

async def ping(interaction: discord.Interaction):
    """Show the bot latency"""
    import time

    start_time = time.time()

    # infos sur la latence
    latency_ms = round(interaction.client.latency * 1000, 2)

    # discord information
    guild_count = len(interaction.client.guilds)
    user_count = len(interaction.client.users)

    # temps de reponse de l'API
    api_response_time = round((time.time() - start_time) * 1000, 2)

    embed = discord.Embed(
        title=tr(interaction, en="🏓 Bot Ping & Performance", fr="🏓 Ping & Performances du Bot"),
        color=0x00ff88 if latency_ms < 150 else 0xffaa00 if latency_ms < 300 else 0xff0000
    )

    embed.add_field(
        name=tr(interaction, en="🏓 Discord latency", fr="🏓 Latence Discord"),
        value=f"{latency_ms}ms",
        inline=True
    )

    embed.add_field(
        name=tr(interaction, en="⚡ API response time", fr="⚡ Temps de réponse API"),
        value=f"{api_response_time}ms",
        inline=True
    )

    embed.add_field(
        name=tr(interaction, en="🏠 Servers", fr="🏠 Serveurs"),
        value=f"{guild_count}",
        inline=True
    )

    embed.add_field(
        name=tr(interaction, en="👥 Users", fr="👥 Utilisateurs"),
        value=f"{user_count}",
        inline=True
    )

    # checking the performance
    if latency_ms < 100:
        status = tr(interaction, en="🟢 Excellent", fr="🟢 Excellent")
        recommendations = tr(interaction, en="✅ Optimal performance!", fr="✅ Performance optimale !")
    elif latency_ms < 200:
        status = tr(interaction, en="🟡 Good", fr="🟡 Bon")
        recommendations = tr(interaction, en="👍 Decent performance", fr="👍 Performance correcte")
    elif latency_ms < 400:
        status = tr(interaction, en="🟠 Average", fr="🟠 Moyen")
        recommendations = tr(interaction, en="⚠️ Restart recommended", fr="⚠️ Redémarrage recommandé")
    else:
        status = tr(interaction, en="🔴 Slow", fr="🔴 Lent")
        recommendations = tr(interaction, en="🚨 Restart required", fr="🚨 Redémarrage nécessaire")

    embed.add_field(
        name=tr(interaction, en="📈 Overall status", fr="📈 État général"),
        value=status,
        inline=True
    )

    embed.add_field(
        name=tr(interaction, en="💡 Recommendations", fr="💡 Recommandations"),
        value=recommendations,
        inline=True
    )

    embed.set_footer(text=tr(
        interaction,
        en="🔧 Use this command regularly to monitor performance",
        fr="🔧 Utilisez cette commande régulièrement pour surveiller les performances",
    ))

    await interaction.response.send_message(embed=embed, ephemeral=True)

async def setup(bot):
    """Setup function for the Cog (if needed)"""
    bot.tree.add_command(ping)
