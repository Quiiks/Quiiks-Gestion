import discord
from discord.ext import commands
from datetime import datetime
import asyncio

from i18n import get_language, t

# define the userinfo command
@discord.app_commands.command(name="userinfo", description="Show a user's information")
@discord.app_commands.describe(
    show_permissions="Show the user's permissions (True or False)"
)
async def userinfo(interaction: discord.Interaction, user: discord.Member = None, show_permissions: bool = False):
    L = get_language(interaction)
    user = user or interaction.user  # si aucun user est donne, on prend l'auteur de la commande

    # get the server join date
    join_date = user.joined_at.strftime("%d/%m/%Y") if L == "fr" and user.joined_at else (user.joined_at.strftime("%B %d, %Y") if user.joined_at else "N/A")

    # recup la date de creation du compte discord
    discord_join_date = user.created_at.strftime("%d/%m/%Y") if L == "fr" else user.created_at.strftime("%B %d, %Y")

    # get the user's nickname
    nickname = user.nick if user.nick else t(L, "annonce.001")

    # recup les roles du user
    roles = ", ".join([role.mention for role in user.roles if role.name != "@everyone"]) or t(L, "userinfo.001")

    # create an embed to display the user's information
    embed = discord.Embed(
        title=t(L, "userinfo.002", v0=user.name),
        description=t(L, "userinfo.003", v0=user.mention),
        color=discord.Color.blue()
    )

    # ajoute les champs d'infos
    embed.add_field(name=t(L, "userinfo.004"), value=user.id, inline=True)
    embed.add_field(name=t(L, "userinfo.005"), value=join_date, inline=True)
    embed.add_field(name=t(L, "userinfo.006"), value=discord_join_date, inline=True)
    embed.add_field(name=t(L, "userinfo.007"), value=nickname, inline=True)
    embed.add_field(name=t(L, "help_optimized.005"), value=roles, inline=False)

    # if show_permissions is True, add the user's permissions
    if show_permissions:
        permissions = user.guild_permissions
        perms_list = [perm for perm, has in permissions if has]
        embed.add_field(name=t(L, "userinfo.030"),
                        value=", ".join(perms_list) if perms_list else t(L, "userinfo.042"),
                        inline=False)

    # ajoute l'image de profil du user
    embed.set_thumbnail(url=user.avatar.url if user.avatar else None)

    # add the user's banner if it exists
    if user.banner:
        embed.set_image(url=user.banner.url)

    # log l'action
    try:
        await interaction.client.log_bot_action(
            interaction.guild,
            interaction.user,
            "userinfo",
            user,
            t(L, "userinfo.031", v0=user.display_name)
        )
    except:
        pass  # do not break the command if logging fails

    await interaction.response.send_message(embed=embed)

# definit la commande banner
@discord.app_commands.command(name="banner", description="Show a user's banner")
@discord.app_commands.describe(user="The user whose banner you want to see")
async def banner(interaction: discord.Interaction, user: discord.Member = None):
    L = get_language(interaction)
    target_user = user or interaction.user  # if no user is provided, use the command author

    # faut fetch le user complet pour avoir la banniere
    try:
        # fetch the full user from the discord api to access the banner
        full_user = await interaction.client.fetch_user(target_user.id)

        if full_user.banner:
            # cree l'embed pour afficher la banniere
            embed = discord.Embed(
                title=t(L, "userinfo.043", v0=full_user.display_name),
                description=t(L, "userinfo.044", v0=target_user.mention),
                color=discord.Color.purple()
            )

            # add the banner image
            embed.set_image(url=full_user.banner.url)

            # ajoute l'avatar en miniature
            embed.set_thumbnail(url=target_user.display_avatar.url)

            # add additional information
            embed.set_footer(text=f"ID: {target_user.id}")

            await interaction.response.send_message(embed=embed)
        else:
            # si le user a pas de banniere
            embed = discord.Embed(
                title=t(L, "userinfo.045"),
                description=t(L, "userinfo.046", v0=target_user.mention),
                color=discord.Color.red()
            )
            embed.set_thumbnail(url=target_user.display_avatar.url)

            await interaction.response.send_message(embed=embed, ephemeral=True)

    except discord.NotFound:
        # if the user is not found
        embed = discord.Embed(
            title=t(L, "userinfo.047"),
            description=t(L, "userinfo.048"),
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
    except Exception as e:
        # erreur generale
        embed = discord.Embed(
            title=t(L, "botconfig.030"),
            description=t(L, "moderation_advanced.047", v0=str(e)),
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

@discord.app_commands.command(name="avatar", description="🖼️ Show a user's avatar")
@discord.app_commands.describe(user="The user whose avatar you want to see")
async def avatar(interaction: discord.Interaction, user: discord.Member = None):
    """Show a user's avatar in high resolution"""
    L = get_language(interaction)
    target_user = user or interaction.user

    embed = discord.Embed(
        title=t(L, "userinfo.008", v0=target_user.display_name),
        description=t(L, "userinfo.009", v0=target_user.mention),
        color=discord.Color.blue()
    )

    # use the profile avatar or the default avatar
    avatar_url = target_user.display_avatar.url
    embed.set_image(url=avatar_url)

    # ajoute des infos en plus
    embed.add_field(name=t(L, "remove_sanctions.033"), value=target_user.mention, inline=True)
    embed.add_field(name="🆔 ID", value=str(target_user.id), inline=True)
    embed.add_field(name=t(L, "userinfo.010"), value="1024x1024", inline=True)

    # add download links
    avatar_formats = []
    if target_user.display_avatar.is_animated():
        avatar_formats.append(f"[GIF]({target_user.display_avatar.with_format('gif').with_size(1024).url})")
    avatar_formats.extend([
        f"[PNG]({target_user.display_avatar.with_format('png').with_size(1024).url})",
        f"[JPG]({target_user.display_avatar.with_format('jpg').with_size(1024).url})",
        f"[WEBP]({target_user.display_avatar.with_format('webp').with_size(1024).url})"
    ])

    embed.add_field(
        name=t(L, "userinfo.011"),
        value=" • ".join(avatar_formats),
        inline=False
    )

    embed.set_footer(text=t(L, "userinfo.012", v0=interaction.user.display_name))

    await interaction.response.send_message(embed=embed)

@discord.app_commands.command(name="serverinfo", description="ℹ️ Detailed server information")
async def serverinfo(interaction: discord.Interaction):
    """Show complete server information"""
    L = get_language(interaction)
    guild = interaction.guild

    # calcule les stats des membres
    total_members = guild.member_count
    humans = len([m for m in guild.members if not m.bot])
    bots = len([m for m in guild.members if m.bot])
    online_members = len([m for m in guild.members if m.status != discord.Status.offline])

    # channel statistics
    text_channels = len(guild.text_channels)
    voice_channels = len(guild.voice_channels)
    categories = len(guild.categories)

    # infos sur les roles
    total_roles = len(guild.roles)

    # emoji information
    total_emojis = len(guild.emojis)
    animated_emojis = len([e for e in guild.emojis if e.animated])
    static_emojis = total_emojis - animated_emojis

    # cree l'embed principal
    embed = discord.Embed(
        title=t(L, "userinfo.013"),
        description=f"**{guild.name}**",
        color=discord.Color.blue(),
        timestamp=datetime.utcnow()
    )

    # add the server icon
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)

    # infos generales
    embed.add_field(
        name=t(L, "userinfo.014"),
        value=t(L, "userinfo.015", v0=guild.id, v1=guild.owner_id, v2=int(guild.created_at.timestamp()), v3=guild.verification_level.name.replace('_', ' ').title()),
        inline=False
    )

    # member statistics
    embed.add_field(
        name=t(L, "role_management.002"),
        value=t(L, "userinfo.016", v0=total_members, v1=humans, v2=bots, v3=online_members),
        inline=True
    )

    # stats des salons
    embed.add_field(
        name=t(L, "userinfo.017"),
        value=t(L, "userinfo.018", v0=text_channels, v1=voice_channels, v2=categories, v3=text_channels + voice_channels),
        inline=True
    )

    # other statistics
    embed.add_field(
        name=t(L, "userinfo.019"),
        value=t(L, "userinfo.020", v0=total_roles, v1=total_emojis, v2=animated_emojis, v3=static_emojis),
        inline=True
    )

    # features du serveur
    features = []
    if guild.premium_tier > 0:
        features.append(t(L, "userinfo.021", v0=guild.premium_tier))
    if guild.premium_subscription_count:
        features.append(t(L, "userinfo.022", v0=guild.premium_subscription_count))
    if "COMMUNITY" in guild.features:
        features.append(t(L, "userinfo.023"))
    if "PARTNERED" in guild.features:
        features.append(t(L, "userinfo.024"))
    if "VERIFIED" in guild.features:
        features.append(t(L, "userinfo.025"))
    if "VANITY_URL" in guild.features:
        features.append(t(L, "userinfo.026"))

    if features:
        embed.add_field(
            name=t(L, "help_optimized.163"),
            value="\n".join([f"• {feature}" for feature in features]),
            inline=False
        )

    # add the banner if it exists
    if guild.banner:
        embed.set_image(url=guild.banner.url)

    days = (datetime.utcnow() - guild.created_at.replace(tzinfo=None)).days
    embed.set_footer(text=t(L, "userinfo.027", v0=days))

    # log l'action
    try:
        await interaction.client.log_bot_action(
            interaction.guild,
            interaction.user,
            "serverinfo",
            None,
            t(L, "userinfo.032", v0=guild.name)
        )
    except:
        pass  # do not break the command if logging fails

    await interaction.response.send_message(embed=embed)

@discord.app_commands.command(name="nick", description="✏️ Change a member's nickname")
@discord.app_commands.describe(
    member="Member to rename",
    nickname="New nickname (empty to remove)"
)
async def change_nickname(interaction: discord.Interaction, member: discord.Member, nickname: str = None):
    """Change a member's nickname"""
    L = get_language(interaction)

    if not interaction.user.guild_permissions.manage_nicknames:
        await interaction.response.send_message(
            t(L, "userinfo.033"),
            ephemeral=True
        )
        return

    if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
        await interaction.response.send_message(t(L, "userinfo.034"), ephemeral=True)
        return

    if member.top_role >= interaction.guild.me.top_role:
        await interaction.response.send_message(t(L, "userinfo.035"), ephemeral=True)
        return

    try:
        old_nick = member.display_name
        await member.edit(nick=nickname)

        if nickname is None:
            action = t(L, "userinfo.028")
        else:
            action = t(L, "userinfo.029", v0=nickname)

        embed = discord.Embed(
            title=t(L, "userinfo.036"),
            description=t(L, "userinfo.037", v0=member.mention, v1=action),
            color=0x00ff88
        )
        embed.add_field(name=t(L, "userinfo.038"), value=old_nick, inline=True)
        embed.add_field(name=t(L, "userinfo.039"), value=nickname or member.name, inline=True)
        embed.add_field(name=t(L, "message_cleanup.009"), value=interaction.user.mention, inline=True)

        await interaction.response.send_message(embed=embed)

    except discord.Forbidden:
        await interaction.response.send_message(t(L, "userinfo.049"), ephemeral=True)
    except discord.HTTPException as e:
        await interaction.response.send_message(t(L, "userinfo.050", v0=e), ephemeral=True)

@discord.app_commands.command(name="removenick", description="🗑️ Remove the nickname from one or more members")
@discord.app_commands.describe(
    member="Member whose nickname should be removed (leave empty for all members)"
)
async def remove_nickname(interaction: discord.Interaction, member: discord.Member = None):
    """Remove the nickname from one member or from all members"""
    L = get_language(interaction)

    if not interaction.user.guild_permissions.manage_nicknames:
        await interaction.response.send_message(
            t(L, "userinfo.033"),
            ephemeral=True
        )
        return

    if member:
        # enleve le pseudo d'un membre precis
        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(t(L, "userinfo.034"), ephemeral=True)
            return

        if member.top_role >= interaction.guild.me.top_role:
            await interaction.response.send_message(t(L, "userinfo.035"), ephemeral=True)
            return

        try:
            old_nick = member.display_name
            await member.edit(nick=None)

            embed = discord.Embed(
                title=t(L, "userinfo.051"),
                description=t(L, "userinfo.052", v0=member.mention),
                color=0x00ff88
            )
            embed.add_field(name=t(L, "userinfo.038"), value=old_nick, inline=True)
            embed.add_field(name=t(L, "userinfo.053"), value=member.name, inline=True)
            embed.add_field(name=t(L, "message_cleanup.009"), value=interaction.user.mention, inline=True)

            await interaction.response.send_message(embed=embed)

        except discord.Forbidden:
            await interaction.response.send_message(t(L, "userinfo.049"), ephemeral=True)
        except discord.HTTPException as e:
            await interaction.response.send_message(t(L, "userinfo.063", v0=e), ephemeral=True)

    else:
        # remove nicknames from all members
        await interaction.response.defer()

        members_to_process = []
        for guild_member in interaction.guild.members:
            if (guild_member.nick and
                guild_member.top_role < interaction.user.top_role and
                guild_member.top_role < interaction.guild.me.top_role and
                not guild_member.bot):
                members_to_process.append(guild_member)

        if not members_to_process:
            embed = discord.Embed(
                title=t(L, "userinfo.054"),
                description=t(L, "userinfo.055"),
                color=0x3498db
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        # confirmation pour le retrait en masse
        confirmation_embed = discord.Embed(
            title=t(L, "userinfo.040"),
            description=t(L, "userinfo.041", v0=len(members_to_process)),
            color=0xff9900
        )

        view = discord.ui.View(timeout=30)

        async def confirm_callback(confirm_interaction):
            if confirm_interaction.user != interaction.user:
                await confirm_interaction.response.send_message(t(L, "clearuser.021"), ephemeral=True)
                return

            await confirm_interaction.response.defer()

            success_count = 0
            error_count = 0

            progress_embed = discord.Embed(
                title=t(L, "userinfo.056"),
                description=t(L, "userinfo.057", v0=len(members_to_process)),
                color=0x3498db
            )

            await confirm_interaction.edit_original_response(embed=progress_embed, view=None)

            for guild_member in members_to_process:
                try:
                    await guild_member.edit(nick=None)
                    success_count += 1
                except:
                    error_count += 1

                # small pause to avoid rate limits
                await asyncio.sleep(0.1)

            # resultat final
            result_embed = discord.Embed(
                title=t(L, "userinfo.058"),
                description=t(L, "userinfo.059"),
                color=0x00ff88
            )
            result_embed.add_field(name=t(L, "userinfo.060"), value=str(success_count), inline=True)
            result_embed.add_field(name=t(L, "massdm.011"), value=str(error_count), inline=True)
            result_embed.add_field(name=t(L, "userinfo.061"), value=str(len(members_to_process)), inline=True)
            result_embed.set_footer(text=t(L, "clearuser.017", v0=interaction.user.display_name))

            await confirm_interaction.edit_original_response(embed=result_embed)

        async def cancel_callback(cancel_interaction):
            if cancel_interaction.user != interaction.user:
                await cancel_interaction.response.send_message(t(L, "clearuser.023"), ephemeral=True)
                return

            cancel_embed = discord.Embed(
                title=t(L, "roleall.016"),
                description=t(L, "userinfo.062"),
                color=0xe74c3c
            )
            await cancel_interaction.response.edit_message(embed=cancel_embed, view=None)

        confirm_button = discord.ui.Button(label=t(L, "clearuser.007"), style=discord.ButtonStyle.danger)
        cancel_button = discord.ui.Button(label=t(L, "annonce.054"), style=discord.ButtonStyle.secondary)

        confirm_button.callback = confirm_callback
        cancel_button.callback = cancel_callback

        view.add_item(confirm_button)
        view.add_item(cancel_button)

        await interaction.followup.send(embed=confirmation_embed, view=view)

# add the commands to the bot's command tree
async def setup(bot):
    bot.tree.add_command(userinfo)
    bot.tree.add_command(banner)
    bot.tree.add_command(avatar)
    bot.tree.add_command(serverinfo)
    bot.tree.add_command(change_nickname)
    bot.tree.add_command(remove_nickname)
