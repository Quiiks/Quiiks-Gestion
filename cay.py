# =================================================================
# QUIIKS-GESTION - Version 4.0
# =================================================================
# Developed by Quiiks Solo - First Public Project
# =================================================================
# fonctions : niveaux XP, warns, meteo auto, aide interactive
# multi-serveur : support complet avec un stockage JSON separe par guild
# =================================================================

import random
import asyncio
import discord
import os
import subprocess
import sys
import time
import json
from discord.ext import commands, tasks
import datetime
import aiohttp
import pytz
from i18n import t
from config import DISCORD_TOKEN, MAIN_OWNER_ID

# =================================================================
# SYSTEME D'INSTALLATION AUTO DES DEPENDANCES
# =================================================================

def install_package(package):
    """Install a Python package with pip"""
    try:
        print(f"📦 Installing {package}...")
        result = subprocess.run([
            sys.executable, "-m", "pip", "install", "--upgrade", package
        ], capture_output=True, text=True, check=True)
        print(f"✅ {package} installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error while installing {package}: {e}")
        return False

def check_and_install_dependencies():
    """Check and automatically install the dependencies"""
    print("🔍 Checking dependencies...")
    
    # list of required dependencies
    dependencies = {
        'discord.py': 'discord',
        'aiohttp': 'aiohttp',
        'requests': 'requests',
        'psutil': 'psutil',
        'python-dotenv': 'dotenv',
        'asyncio-mqtt': 'asyncio_mqtt'
    }
    
    missing_packages = []
    
    # check chaque dependance
    for package_name, import_name in dependencies.items():
        try:
            __import__(import_name)
            print(f"✅ {package_name} - OK")
        except ImportError:
            print(f"❌ {package_name} - MISSING")
            missing_packages.append(package_name)
    
    # install the missing packages
    if missing_packages:
        print(f"🚀 Installing {len(missing_packages)} missing dependency(ies)...")
        
        for package in missing_packages:
            success = install_package(package)
            if not success:
                print(f"⚠️ Unable to install {package} automatically")
                print(f"💡 Install it manually with: pip install {package}")
    else:
        print("✅ All dependencies are installed!")
    
    # check discord.py en particulier
    try:
        import discord
        print(f"✅ Discord.py version: {discord.__version__}")
        
        # check whether it is a compatible version
        version_parts = discord.__version__.split('.')
        major, minor = int(version_parts[0]), int(version_parts[1])
        
        if major < 2 or (major == 2 and minor < 3):
            print("⚠️ Outdated Discord.py version detected")
            print("🔄 Updating to the latest version...")
            install_package("discord.py>=2.3.0")
            
    except ImportError:
        print("❌ Discord.py is not installed")
        print("🔄 Installing Discord.py...")
        install_package("discord.py>=2.3.0")
    
    print("🎯 Dependency check finished!")
    print("-" * 50)

# lance le check des dependances
check_and_install_dependencies()

async def check_for_updates():
    """Check for available updates for critical packages"""
    try:
        print("🔄 Checking for available updates...")
        critical_packages = ['discord.py', 'aiohttp', 'requests']
        
        for package in critical_packages:
            try:
                # check for available updates (without forcing installation)
                result = subprocess.run([
                    sys.executable, '-m', 'pip', 'list', '--outdated', '--format=json'
                ], capture_output=True, text=True, timeout=10)
                
                if result.returncode == 0 and result.stdout.strip():
                    import json
                    outdated = json.loads(result.stdout)
                    
                    for pkg in outdated:
                        if pkg['name'].lower() == package.lower():
                            print(f"🔄 Update available for {package}: {pkg['version']} → {pkg['latest_version']}")
                            
            except Exception as e:
                # ignore silencieusement les erreurs du check de maj
                pass
                
    except Exception as e:
        # silently ignore update check errors
        pass

# les imports de commandes sont geres par les extensions maintenant
# no need to import individual commands anymore
# la fonction store_deleted_message est integree directement

# storage of deleted messages for the snipe command
deleted_messages = {}

def store_deleted_message(message):
    """Store a deleted message for the snipe command"""
    if message.guild and not message.author.bot:
        deleted_messages[message.channel.id] = {
            'content': message.content,
            'author': message.author,
            'created_at': message.created_at,
            'attachments': [att.url for att in message.attachments]
        }

# config des intents optimisee pour reduire la latence
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.guild_messages = True
intents.guild_reactions = True
intents.members = True  # only if needed for user commands
intents.presences = True  # requis pour detecter les changements de statut
# audit logs are accessible with the appropriate bot permissions, no special intent

# config du bot avec des optimisations de perf
bot = commands.Bot(
    command_prefix='!', 
    intents=intents,
    chunk_guilds_at_startup=True,  # enable to have member data
    member_cache_flags=discord.MemberCacheFlags.from_intents(intents),  # cache minimal base sur les intents
    max_messages=1000,  # limit the message cache
    heartbeat_timeout=60.0,  # timeout plus court
    guild_ready_timeout=2.0,  # guild sync timeout
    enable_debug_events=False,
    case_insensitive=True
)
bot.last_ping_time = None

# ajoute le storage au bot pour que les extensions y accedent
bot.deleted_messages = deleted_messages

# variables to avoid infinite loops in the protection system
bot.bot_channel_moves = set()  # stocke les IDs des salons que le bot restaure

# locking system to avoid double notifications
bot.processing_events = set()  # stocke les events en cours de traitement

# using the command tree
tree = bot.tree

# ajoute un error handler pour le command tree slash
@tree.error
async def on_app_command_error(interaction: discord.Interaction, error: discord.app_commands.AppCommandError):
    """Error handler for slash commands"""
    if isinstance(error, discord.app_commands.CommandInvokeError):
        original_error = error.original
        if isinstance(original_error, discord.HTTPException) and "Invalid emoji" in str(original_error):
            print(f"⚠️ Emoji error in slash command {interaction.command.name} ignored: {original_error}")
            try:
                if not interaction.response.is_done():
                    await interaction.response.send_message(t(interaction, "cay.001"), ephemeral=True)
            except:
                pass  # ignore if we can't respond
            return
    
    print(f"❌ Slash command error {interaction.command.name if interaction.command else 'unknown'}: {error}")

# fonction globale pour log les actions du bot
async def log_bot_action(guild, user, action, target=None, details=""):
    """Global function to log actions performed via the bot"""
    try:
        logs_cog = bot.get_cog("LogsSystem")
        if logs_cog:
            await logs_cog.log_bot_action(guild, user, action, target, details)
    except Exception as e:
        # silent logging to avoid breaking commands
        print(f"Error while logging bot action: {e}")

# ajoute la fonction au bot pour qu'elle soit accessible partout
bot.log_bot_action = log_bot_action

# commands are now handled by their respective extensions
# pas besoin d'ajouter les commandes a la main avec tree.add_command

# optimized command to check performance
@tree.command(name="ping", description="🏓 Show the bot performance and latency")
async def ping(interaction: discord.Interaction):
    """Show the bot performance statistics"""
    import time
    
    start_time = time.time()
    
    # infos sur la latence
    latency_ms = round(bot.latency * 1000, 2)
    
    # discord information
    guild_count = len(bot.guilds)
    user_count = len(bot.users)
    
    # temps de reponse de l'API
    api_response_time = round((time.time() - start_time) * 1000, 2)
    
    embed = discord.Embed(
        title="🏓 Bot Ping & Performance",
        color=0x00ff88 if latency_ms < 150 else 0xffaa00 if latency_ms < 300 else 0xff0000
    )
    
    embed.add_field(
        name="🏓 Discord latency",
        value=f"{latency_ms}ms",
        inline=True
    )
    
    embed.add_field(
        name="⚡ API response time",
        value=f"{api_response_time}ms",
        inline=True
    )
    
    embed.add_field(
        name="🏠 Servers",
        value=f"{guild_count}",
        inline=True
    )
    
    embed.add_field(
        name="👥 Users",
        value=f"{user_count}",
        inline=True
    )
    
    # performance evaluation
    if latency_ms < 100:
        status = "🟢 Excellent"
        recommendations = "✅ Optimal performance!"
    elif latency_ms < 200:
        status = "🟡 Good"
        recommendations = "👍 Decent performance"
    elif latency_ms < 400:
        status = "🟠 Average"
        recommendations = "⚠️ Restart recommended"
    else:
        status = "🔴 Slow"
        recommendations = "🚨 Restart required"
    
    embed.add_field(
        name="📈 Overall status",
        value=status,
        inline=True
    )
    
    embed.add_field(
        name="💡 Recommendations",
        value=recommendations,
        inline=True
    )
    
    embed.set_footer(text=t(interaction, "cay.002"))
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

# les extensions sont chargees auto dans load_extensions()

# add the persoremove command directly via the bot
async def load_extensions():
    """Load the extensions with automatic dependency checking"""
    
    # dependances specifiques aux extensions
    extension_dependencies = {
        'meteo': ['requests', 'aiohttp'],
        'welcomer': ['PIL'],  # removed 'Pillow' to avoid double checking
        'levels': ['matplotlib', 'numpy'],
        'RichPresence': ['psutil'],
        'timeout': ['datetime'],
        'warn': ['json'],
        'emojis': ['requests', 'aiohttp'],
        'records_system': ['PIL', 'aiohttp'],
        'support_system': ['PIL', 'aiohttp']
    }
    
    def install_extension_deps(extension_name):
        """Install an extension's dependencies"""
        if extension_name in extension_dependencies:
            deps = extension_dependencies[extension_name]
            print(f"🔍 Checking dependencies for {extension_name}...")
            
            for dep in deps:
                try:
                    if dep == 'PIL':
                        # check special pour PIL/Pillow
                        from PIL import Image
                        print(f"  ✅ {dep} - OK")
                    elif dep == 'Pillow':
                        # pillow is already installed if PIL works
                        from PIL import Image
                        print(f"  ✅ {dep} - OK")
                    else:
                        __import__(dep)
                        print(f"  ✅ {dep} - OK")
                except ImportError:
                    print(f"  ❌ {dep} - Installing...")
                    if dep in ['PIL', 'Pillow']:
                        install_package('Pillow')
                    else:
                        install_package(dep)
    
    extensions_to_load = [
        # extensions qui marchent (avec une fonction setup)
        "help_optimized", "annonce",
        "logs", "RichPresence", "userinfo", "roleperso", 
        "slowmode", "say", "vc", "emojis", "tempvc", "levels", "levelroles",
        "timeout", "meteo", "warn", "welcomer", "Giveaway", "botconfig", "ticket", "roleall", "clearuser", "moderation_advanced", "role_management", "message_cleanup", "support_system", "massdm", "remove_sanctions", "role_embed_system", "records_system", "rank_system", "autorole", "language"
    ]
    
    # deprecated extensions (without a setup function) - now integrated into other commands
    # "ban", "kick", "clear", "pinmsg", "unban", "nick", "channel", "infoserver", "membercount"
    
    print("📦 Loading extensions with dependency checking...")
    
    for extension in extensions_to_load:
        try:
            # check and install the extension dependencies
            install_extension_deps(extension)
            
            # charge l'extension
            await bot.load_extension(extension)
            print(f"✅ Extension {extension}.py loaded successfully")
            
        except Exception as e:
            print(f"⚠️ Error while loading {extension}.py: {e}")
            print(f"💡 The {extension} extension will be skipped but the bot will continue")
    
    # try to load owner.py but continue if there is an error
    try:
        await bot.load_extension("owner")
        print("✅ Extension owner.py loaded successfully")
    except Exception as owner_error:
        print(f"⚠️ Error while loading owner.py: {owner_error}")
        print("✅ The bot continues without the full owner extension")
        
    print("✅ Main extensions loaded successfully")
    
    # check les maj apres le chargement
    await check_for_updates()

@bot.event
async def on_ready():
    print("=" * 60)
    print(f"🚀 {bot.user.name} is connecting...")
    print("🎯 Quiiks-Gestion ")
    print("📦 Dependency auto-installation system ACTIVE")
    print("=" * 60)
    
    # asynchronous loading of extensions for a faster startup
    print("📦 Loading extensions...")
    await load_extensions()
    
    # setup des commandes principales
    print("⚙️ Configuring commands...")
    # commands are now loaded automatically via the extensions
    
    # init le systeme de protection owner (si dispo)
    owner_cog = bot.get_cog("OwnerCommands")
    if owner_cog:
        print("✅ Owner extension loaded - Management system available")
    else:
        print("ℹ️ Protection extension not loaded - Simple restart available")
    
    # optimized command synchronization
    try:
        print("🔄 Synchronizing commands...")
        synced = await tree.sync()
        print(f"✅ {len(synced)} commands synchronized!")
        
        # une seule synchro globale
        await tree.sync(guild=None)
        print("🌐 Global synchronization finished!")
        
    except Exception as e:
        print(f"❌ Error during synchronization: {e}")
    
    # display the performance information
    latency_ms = round(bot.latency * 1000, 2)
    print("=" * 60)
    print(f"✅ {bot.user.name} ready! Latency: {latency_ms}ms")
    print(f"📡 Connected to {len(bot.guilds)} server(s)")
    print(f"👥 {len(bot.users)} users accessible")
    print("📦 Auto-installation: ENABLED")
    print("=" * 60)
    
    # optimisation de la session HTTP (fixee)
    try:
        if hasattr(bot, 'http') and hasattr(bot.http, 'connector'):
            # these attributes don't exist on TCPConnector, so we skip them
            pass
    except Exception as e:
        print(f"Note: HTTP configuration skipped - {e}")

@bot.event
async def on_disconnect():
    print("🔌 Connection lost - Attempting to reconnect...")
    # ferme proprement les sessions HTTP
    if hasattr(bot, 'session') and bot.session:
        await bot.session.close()

# event optimization to reduce load
@bot.event
async def on_message_delete(message):
    """Capture deleted messages for the snipe command (optimized)"""
    # evite de traiter les messages du bot pour pas charger
    if not message.author.bot:
        store_deleted_message(message)

# add a performance monitoring system
@bot.event
async def on_command_error(ctx, error):
    """Optimized error handling"""
    if isinstance(error, commands.CommandNotFound):
        return  # ignore silencieusement les commandes qui existent pas
    
    if isinstance(error, discord.HTTPException) and "Invalid emoji" in str(error):
        print(f"⚠️ Emoji error ignored: {error}")
        return  # ignore invalid emoji errors
    
    if isinstance(error, discord.app_commands.CommandInvokeError):
        original_error = error.original
        if isinstance(original_error, discord.HTTPException) and "Invalid emoji" in str(original_error):
            print(f"⚠️ Emoji error in slash command ignored: {original_error}")
            return
    
    print(f"❌ Command error: {error}")

# error handler global pour les interactions
@bot.event 
async def on_error(event_method, *args, **kwargs):
    """Global error handler to avoid crashes"""
    import traceback
    
    error_info = traceback.format_exc()
    
    # ignore invalid emoji errors
    if "Invalid emoji" in error_info:
        print(f"⚠️ Emoji error ignored in {event_method}")
        return
    
    # ignore les HTTPException 400 (Bad Request) lies aux emojis
    if "HTTPException: 400 Bad Request" in error_info and "emoji" in error_info.lower():
        print(f"⚠️ HTTP emoji error ignored in {event_method}")
        return
    
    # ignore CommandInvokeError errors with HTTPException on emojis
    if "CommandInvokeError" in error_info and "Invalid Form Body" in error_info and "emoji" in error_info.lower():
        print(f"⚠️ Emoji command error ignored in {event_method}")
        return
    
    print(f"❌ Error in {event_method}: {error_info}")

# lance le bot avec la config optimisee
if not DISCORD_TOKEN:
    raise SystemExit("DISCORD_TOKEN is missing: add it to the .env file")
if not MAIN_OWNER_ID:
    raise SystemExit("MAIN_OWNER_ID is missing: add your Discord user ID to the .env file")

bot.run(DISCORD_TOKEN)