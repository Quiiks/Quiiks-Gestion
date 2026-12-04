# =================================================================
# SYSTEME DE GESTION DE L'EQUIPE STAFF
# =================================================================
# commandes /staff et /staffsetup pour afficher l'equipe staff
# =================================================================

import discord
from discord.ext import commands
from discord import app_commands
import json
import os
from datetime import datetime

class StaffSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config_file = "data/staff_config.json"
        self.load_config()

    def load_config(self):
        """Load staff configuration"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
            else:
                self.config = {}
        except Exception as e:
            print(f"Error while loading staff config: {e}")
            self.config = {}

    def save_config(self):
        """Save configuration"""
        try:
            os.makedirs("data", exist_ok=True)
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"Error while saving staff config: {e}")

    def clean_emoji(self, emoji_str):
        """Clean and validate an emoji for Discord"""
        if not emoji_str:
            return '👤'
        
        # remove problematic characters
        cleaned = emoji_str.replace('<', '').replace('>', '').strip()
        
        # si l'emoji nettoye est vide/invalide, on met l'emoji par defaut
        if not cleaned or len(cleaned) > 10:
            return '👤'
        
        # list of known problematic emojis
        problematic = ['𝟑', '<𝟑']
        if any(prob in cleaned for prob in problematic):
            return '❤️'
        
        return cleaned

    def get_guild_config(self, guild_id):
        """Get a server configuration"""
        guild_id = str(guild_id)
        if guild_id not in self.config:
            self.config[guild_id] = {
                "staff_roles": {},  # format : role_id: {"name": "name", "emoji": "emoji", "priority": int}
                "include_bots": False,
                "channel_id": None
            }
            self.save_config()
        return self.config[guild_id]

    @app_commands.command(name="staffsetup", description="📋 [ADMIN] Configure moderation staff display")
    @app_commands.checks.has_permissions(administrator=True)
    async def staffsetup(self, interaction: discord.Interaction):
        """Configure moderation staff display"""
        
        # create configuration view
        view = StaffSetupView(self, interaction.guild)
        
        embed = discord.Embed(
            title="⚙️ Moderation Staff Configuration",
            description="Use the buttons below to configure how your moderation team is displayed.",
            color=0x7289da
        )
        
        embed.add_field(
            name="📝 Setup steps",
            value="1️⃣ **Add roles** - Define team roles\n"
                  "2️⃣ **Set order** - Organize hierarchy\n"
                  "3️⃣ **Configure display** - Customize appearance\n"
                  "4️⃣ **Send embed** - Show final result",
            inline=False
        )
        
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @app_commands.command(name="staff", description="👥 Show moderation team")
    async def staff(self, interaction: discord.Interaction):
        """Display server moderation team"""
        
        guild_config = self.get_guild_config(interaction.guild.id)
        
        if not guild_config["staff_roles"]:
            await interaction.response.send_message(
                "❌ No staff roles configured! Use `/staffsetup` to configure the team.",
                ephemeral=True
            )
            return

        embed = await self.create_staff_embed(interaction.guild, guild_config)
        await interaction.response.send_message(embed=embed)

    async def create_staff_embed(self, guild, config):
        """Create moderation team embed"""
        
        embed = discord.Embed(
            title="👥 Server Staff",
            color=0x7289da,
            timestamp=datetime.utcnow()
        )

        # trie les roles par priorite (1 = premier, 2 = deuxieme, etc.)
        sorted_roles = sorted(
            config["staff_roles"].items(),
            key=lambda x: x[1].get("priority", 999),  # roles without priority go to the end
            reverse=False  # ordre croissant : 1, 2, 3, 4, ...
        )

        total_staff = 0
        bot_count = 0

        for role_id, role_config in sorted_roles:
            role = guild.get_role(int(role_id))
            if not role:
                continue

            # filter members based on bot display setting
            members = []
            for member in role.members:
                if member.bot:
                    bot_count += 1
                    # inclut les bots si l'option est activee
                    if config.get("include_bots", False):
                        members.append(member)
                else:
                    # always include human members
                    members.append(member)

            if members:
                # cree la liste des mentions de membres
                member_list = []
                for member in members[:20]:  # limit to 20 members per role
                    member_list.append(f"• {member.mention}")
                
                if len(members) > 20:
                    member_list.append(f"• ... and {len(members) - 20} more")

                # ajoute un champ avec l'emoji et le nom du role
                role_emoji = self.clean_emoji(role_config.get("emoji", "👤"))
                role_name = role_config.get("name", role.name)
                
                embed.add_field(
                    name=f"{role_emoji} {role_name} ({len(members)})",
                    value="\n".join(member_list) if member_list else "• No members",
                    inline=False
                )
                
                total_staff += len(members)

        # add statistics
        embed.add_field(
            name=f"📊 Total: {total_staff} staff members" + 
                  (f" (including {bot_count} bots)" if config.get("include_bots", False) and bot_count > 0 else ""),
            value="• Real-time display\n• Members sorted by priority",
            inline=False
        )

        embed.set_footer(text=f"Server: {guild.name}")
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        return embed

class StaffSetupView(discord.ui.View):
    def __init__(self, staff_system, guild):
        super().__init__(timeout=300)
        self.staff_system = staff_system
        self.guild = guild

    @discord.ui.button(label="➕ Add role", style=discord.ButtonStyle.primary, emoji="👤")
    async def add_role(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = RoleSelectionView(self.staff_system, self.guild, 0, "")
        
        embed = discord.Embed(
            title="🔧 Moderation Team Configuration",
            description="**Search:** `All roles`\n"
                       "Select a role to configure from the dropdown menu.\n"
                       "Use the **🔍 Search** button to filter roles.",
            color=0x2B2D31
        )
        
        embed.add_field(
            name="💡 Tip",
            value="• Roles with ✅ are already configured\n"
                  "• Roles with 👤 are available\n"
                  "• Use search to quickly find a role",
            inline=False
        )
        
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @discord.ui.button(label="📝 View configuration", style=discord.ButtonStyle.secondary, emoji="📋")
    async def view_config(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = self.staff_system.get_guild_config(self.guild.id)
        
        if not config["staff_roles"]:
            await interaction.response.send_message("❌ No roles configured.", ephemeral=True)
            return

        embed = discord.Embed(
            title="📋 Current configuration",
            color=0x7289da
        )

        sorted_roles = sorted(
            config["staff_roles"].items(),
            key=lambda x: x[1].get("priority", 999),
            reverse=False  # ordre croissant
        )

        config_text = ""
        for role_id, role_config in sorted_roles:
            role = self.guild.get_role(int(role_id))
            role_name = role.name if role else "Deleted role"
            config_text += f"**Position {role_config.get('priority', '?')}** | {self.staff_system.clean_emoji(role_config.get('emoji', '👤'))} {role_config.get('name', role_name)}\n"

        embed.add_field(name="Configured roles (Position 1 = shown first)", value=config_text or "None", inline=False)
        embed.add_field(name="Include bots", value="✅ Yes" if config.get("include_bots") else "❌ No", inline=True)

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🤖 Bots ON/OFF", style=discord.ButtonStyle.secondary, emoji="⚙️")
    async def toggle_bots(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = self.staff_system.get_guild_config(self.guild.id)
        config["include_bots"] = not config.get("include_bots", False)
        self.staff_system.save_config()
        
        status = "enabled" if config["include_bots"] else "disabled"
        await interaction.response.send_message(f"✅ Bot inclusion {status}!", ephemeral=True)

    @discord.ui.button(label="📤 Send embed", style=discord.ButtonStyle.success, emoji="✨")
    async def send_embed(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = self.staff_system.get_guild_config(self.guild.id)
        
        if not config["staff_roles"]:
            await interaction.response.send_message("❌ Configure at least one role before sending the embed.", ephemeral=True)
            return

        embed = await self.staff_system.create_staff_embed(self.guild, config)
        await interaction.response.send_message("✅ Team embed sent!", embed=embed)

class RoleSelectionView(discord.ui.View):
    def __init__(self, staff_system, guild, page=0, search_term=""):
        super().__init__(timeout=300)
        self.staff_system = staff_system
        self.guild = guild
        self.page = page
        self.search_term = search_term.lower()
        
        # filter and paginate the roles
        filtered_roles = self.filter_roles()
        total_pages = (len(filtered_roles) - 1) // 20 + 1 if filtered_roles else 1
        
        # ajoute le dropdown avec les roles de la page actuelle
        self.add_item(RoleSelectMenu(staff_system, guild, filtered_roles, page))
        
        # add navigation buttons if necessary
        if total_pages > 1:
            self.add_item(NavigationButton("⬅️", "previous", page > 0))
            self.add_item(PageButton(f"Page {page + 1}/{total_pages}"))
            self.add_item(NavigationButton("➡️", "next", page < total_pages - 1))
        
        # bouton de recherche
        self.add_item(SearchButton())
    
    def filter_roles(self):
        """Filter the roles based on the criteria"""
        filtered = []
        for role in sorted(self.guild.roles, key=lambda x: x.name.lower()):
            if role.name == "@everyone" or role.managed:
                continue
            if self.search_term and self.search_term not in role.name.lower():
                continue
            filtered.append(role)
        return filtered

class RoleSelectMenu(discord.ui.Select):
    def __init__(self, staff_system, guild, filtered_roles, page):
        self.staff_system = staff_system
        self.guild = guild
        
        # take the roles for this page (20 max per page)
        start_idx = page * 20
        end_idx = start_idx + 20
        page_roles = filtered_roles[start_idx:end_idx]
        
        # cree les options
        options = []
        config = staff_system.get_guild_config(guild.id)
        
        for role in page_roles:
            # check if the role is already configured
            is_configured = str(role.id) in config["staff_roles"]
            emoji = "✅" if is_configured else "👤"
            
            options.append(discord.SelectOption(
                label=role.name,
                description=f"Members: {len(role.members)} | {'Already configured' if is_configured else 'Not configured'}",
                emoji=emoji,
                value=str(role.id)
            ))
        
        # si pas de role, on ajoute une option par defaut
        if not options:
            options.append(discord.SelectOption(
                label="No role found",
                description="No role matches the criteria",
                emoji="❌",
                value="none"
            ))
        
        super().__init__(
            placeholder="Choose a role to configure...",
            options=options,
            max_values=1
        )
    
    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "none":
            await interaction.response.send_message("❌ No selectable role.", ephemeral=True)
            return
            
        role_id = self.values[0]
        role = self.guild.get_role(int(role_id))
        
        if not role:
            await interaction.response.send_message("❌ Role not found.", ephemeral=True)
            return
        
        # open the configuration modal for this role
        modal = RoleConfigModal(self.staff_system, self.guild, role)
        await interaction.response.send_modal(modal)

class NavigationButton(discord.ui.Button):
    def __init__(self, emoji, action, enabled):
        super().__init__(
            emoji=emoji,
            style=discord.ButtonStyle.primary if enabled else discord.ButtonStyle.secondary,
            disabled=not enabled
        )
        self.action = action
    
    async def callback(self, interaction: discord.Interaction):
        view = self.view
        if self.action == "previous" and view.page > 0:
            view.page -= 1
        elif self.action == "next":
            view.page += 1
        
        # recree la view avec la nouvelle page
        new_view = RoleSelectionView(view.staff_system, view.guild, view.page, view.search_term)
        await interaction.response.edit_message(view=new_view)

class PageButton(discord.ui.Button):
    def __init__(self, label):
        super().__init__(
            label=label,
            style=discord.ButtonStyle.secondary,
            disabled=True
        )

class SearchButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="🔍 Search",
            style=discord.ButtonStyle.success
        )
    
    async def callback(self, interaction: discord.Interaction):
        modal = SearchModal(self.view.staff_system, self.view.guild, self.view.search_term)
        await interaction.response.send_modal(modal)

class SearchModal(discord.ui.Modal):
    def __init__(self, staff_system, guild, current_search=""):
        super().__init__(title="Search for a role")
        self.staff_system = staff_system
        self.guild = guild
        
        self.search_input = discord.ui.TextInput(
            label="Name of the role to search",
            placeholder="Type the role name (leave empty to show all)",
            required=False,
            default=current_search
        )
        self.add_item(self.search_input)
    
    async def on_submit(self, interaction: discord.Interaction):
        search_term = self.search_input.value.strip()
        new_view = RoleSelectionView(self.staff_system, self.guild, 0, search_term)
        
        embed = discord.Embed(
            title="🔧 Moderation Team Configuration",
            description=f"**Search:** `{search_term if search_term else 'All roles'}`\n"
                       "Select a role to configure from the dropdown menu.",
            color=0x2B2D31
        )
        
        await interaction.response.edit_message(embed=embed, view=new_view)

class RoleConfigModal(discord.ui.Modal):
    def __init__(self, staff_system, guild, role):
        super().__init__(title=f"Configuration: {role.name}")
        self.staff_system = staff_system
        self.guild = guild
        self.role = role
        
        # load the existing configuration if it exists
        config = staff_system.get_guild_config(guild.id)
        existing_config = config["staff_roles"].get(str(role.id), {})
    
    display_name = discord.ui.TextInput(
        label="Display name (optional)",
        placeholder="Ex: Moderator (if different from the role name)",
        required=False
    )
    
    emoji = discord.ui.TextInput(
        label="Emoji",
        placeholder="Ex: 👮, 👑, 🛡️, 🔧",
        required=True,
        max_length=10
    )
    
    priority = discord.ui.TextInput(
        label="Priority (1-99, higher = higher up)",
        placeholder="Ex: 99 for Founder, 50 for Moderator, 10 for Helper",
        required=True
    )

    async def on_submit(self, interaction: discord.Interaction):
        try:
            priority_value = int(self.priority.value)
            if priority_value < 1 or priority_value > 99:
                raise ValueError()
        except ValueError:
            await interaction.response.send_message("❌ The priority must be a number between 1 and 99.", ephemeral=True)
            return

        # sauvegarde la config
        config = self.staff_system.get_guild_config(self.guild.id)
        config["staff_roles"][str(self.role.id)] = {
            "name": self.display_name.value or self.role.name,
            "emoji": self.emoji.value,
            "priority": priority_value
        }
        self.staff_system.save_config()

        await interaction.response.send_message(
            f"✅ Role **{self.role.name}** configured successfully!\n"
            f"📝 Name: {self.display_name.value or self.role.name}\n"
            f"🎭 Emoji: {self.emoji.value}\n"
            f"🔢 Priority: {priority_value}",
            ephemeral=True
        )

class HierarchyManagementView(discord.ui.View):
    def __init__(self, staff_system, guild):
        super().__init__(timeout=300)
        self.staff_system = staff_system
        self.guild = guild
        self.current_page = 0
        
        # add the navigation buttons
        self.add_item(RoleHierarchySelect(staff_system, guild))
    
    async def create_hierarchy_embed(self):
        config = self.staff_system.get_guild_config(self.guild.id)
        
        embed = discord.Embed(
            title="🔄 Hierarchy Management",
            description="Select a role from the dropdown menu to change its position in the hierarchy.\n"
                       "**Position 1** = Shown first (highest priority)",
            color=0x7289da
        )
        
        # affiche l'ordre actuel
        sorted_roles = sorted(
            config["staff_roles"].items(),
            key=lambda x: x[1].get("priority", 0),
            reverse=True
        )
        
        hierarchy_text = ""
        for i, (role_id, role_config) in enumerate(sorted_roles, 1):
            role = self.guild.get_role(int(role_id))
            role_name = role.name if role else "Deleted role"
            hierarchy_text += f"**Position {i}** | {self.staff_system.clean_emoji(role_config.get('emoji', '👤'))} {role_config.get('name', role_name)} `(Priority: {role_config.get('priority', 0)})`\n"
        
        embed.add_field(
            name="📋 Current display order",
            value=hierarchy_text or "No role configured",
            inline=False
        )
        
        embed.add_field(
            name="💡 How does it work?",
            value="• **Position 1** = Shown FIRST in the staff embed\n"
                  "• **Position 2** = Shown second, etc.\n"
                  "• **Move up ⬆️** = Toward position 1 (higher in the embed)\n"
                  "• **Move down ⬇️** = Toward the next positions (lower in the embed)",
            inline=False
        )
        
        return embed

class RoleHierarchySelect(discord.ui.Select):
    def __init__(self, staff_system, guild):
        self.staff_system = staff_system
        self.guild = guild
        
        config = staff_system.get_guild_config(guild.id)
        options = []
        
        # create the options for each configured role
        sorted_roles = sorted(
            config["staff_roles"].items(),
            key=lambda x: x[1].get("priority", 0),
            reverse=True
        )
        
        for role_id, role_config in sorted_roles:
            role = guild.get_role(int(role_id))
            if role:
                clean_emoji = self.staff_system.clean_emoji(role_config.get('emoji', '👤'))
                options.append(discord.SelectOption(
                    label=role_config.get('name', role.name),
                    description=f"Current priority: {role_config.get('priority', 0)}",
                    emoji=clean_emoji,
                    value=role_id
                ))
        
        super().__init__(
            placeholder="Choose a role to reposition...",
            options=options if options else [discord.SelectOption(label="No role", value="none")],
            max_values=1
        )
    
    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "none":
            await interaction.response.send_message("❌ No role configured.", ephemeral=True)
            return
            
        role_id = self.values[0]
        role = self.guild.get_role(int(role_id))
        
        if not role:
            await interaction.response.send_message("❌ Role not found.", ephemeral=True)
            return
        
        view = RolePositionView(self.staff_system, self.guild, role)
        embed = await view.create_position_embed()
        
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class RolePositionView(discord.ui.View):
    def __init__(self, staff_system, guild, role):
        super().__init__(timeout=300)
        self.staff_system = staff_system
        self.guild = guild
        self.role = role
        
    async def create_position_embed(self):
        config = self.staff_system.get_guild_config(self.guild.id)
        role_config = config["staff_roles"].get(str(self.role.id), {})
        
        embed = discord.Embed(
            title=f"📍 Position of {role_config.get('name', self.role.name)}",
            description=f"Use **⬆️ Move up** to move closer to position 1 (shown higher).\n"
                       f"Use **⬇️ Move down** to move away from position 1 (shown lower).\n"
                       f"**Current technical priority:** `{role_config.get('priority', 0)}`",
            color=0x7289da
        )
        
        # affiche l'ordre actuel avec le role selectionne en surbrillance
        sorted_roles = sorted(
            config["staff_roles"].items(),
            key=lambda x: x[1].get("priority", 0),
            reverse=True
        )
        
        hierarchy_text = ""
        for i, (role_id, rc) in enumerate(sorted_roles, 1):
            r = self.guild.get_role(int(role_id))
            name = rc.get('name', r.name if r else "Deleted role")
            emoji = self.staff_system.clean_emoji(rc.get('emoji', '👤'))
            
            if role_id == str(self.role.id):
                hierarchy_text += f"**➤ Position {i} | {emoji} {name}** ⬅️ SELECTED\n"
            else:
                hierarchy_text += f"Position {i} | {emoji} {name}\n"
        
        embed.add_field(
            name="📋 Display order preview",
            value=hierarchy_text,
            inline=False
        )
        
        return embed
    
    @discord.ui.button(label="⬆️ Move up", style=discord.ButtonStyle.primary, emoji="⬆️")
    async def move_up(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = self.staff_system.get_guild_config(self.guild.id)
        current_priority = config["staff_roles"][str(self.role.id)]["priority"]
        
        # find the role just above
        higher_roles = [
            (role_id, rc) for role_id, rc in config["staff_roles"].items()
            if rc["priority"] > current_priority
        ]
        
        if not higher_roles:
            await interaction.response.send_message("❌ This role is already at **Position 1** (shown first).", ephemeral=True)
            return
        
        # prend le role avec la plus petite priorite parmi ceux qui sont au-dessus
        target_role_id, target_config = min(higher_roles, key=lambda x: x[1]["priority"])
        
        # swap the priorities
        config["staff_roles"][str(self.role.id)]["priority"] = target_config["priority"]
        config["staff_roles"][target_role_id]["priority"] = current_priority
        
        self.staff_system.save_config()
        
        # met a jour l'embed
        embed = await self.create_position_embed()
        await interaction.response.edit_message(embed=embed, view=self)
    
    @discord.ui.button(label="⬇️ Move down", style=discord.ButtonStyle.primary, emoji="⬇️")
    async def move_down(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = self.staff_system.get_guild_config(self.guild.id)
        current_priority = config["staff_roles"][str(self.role.id)]["priority"]
        
        # find the role just below
        lower_roles = [
            (role_id, rc) for role_id, rc in config["staff_roles"].items()
            if rc["priority"] < current_priority
        ]
        
        if not lower_roles:
            await interaction.response.send_message("❌ This role is already at the **last position** (shown last).", ephemeral=True)
            return
        
        # prend le role avec la plus grande priorite parmi ceux en dessous
        target_role_id, target_config = max(lower_roles, key=lambda x: x[1]["priority"])
        
        # swap the priorities
        config["staff_roles"][str(self.role.id)]["priority"] = target_config["priority"]
        config["staff_roles"][target_role_id]["priority"] = current_priority
        
        self.staff_system.save_config()
        
        # met a jour l'embed
        embed = await self.create_position_embed()
        await interaction.response.edit_message(embed=embed, view=self)
    
    @discord.ui.button(label="🗑️ Remove", style=discord.ButtonStyle.danger, emoji="🗑️")
    async def remove_role(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = self.staff_system.get_guild_config(self.guild.id)
        
        if str(self.role.id) in config["staff_roles"]:
            del config["staff_roles"][str(self.role.id)]
            self.staff_system.save_config()
            
            await interaction.response.send_message(
                f"✅ Role **{self.role.name}** removed from the staff configuration.",
                ephemeral=True
            )
        else:
            await interaction.response.send_message("❌ This role was not configured.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(StaffSystem(bot))
