import os
import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
import random
from datetime import datetime, timezone, timedelta
from database import Database
# Keep-alive server removed for Render deployment
# Render keeps the bot alive automatically

intents = discord.Intents.all()
bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)
db = Database()

# Check for Discord token
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
if not DISCORD_TOKEN:
    print("ERROR: DISCORD_TOKEN environment variable not set!")
    print("Please set your Discord bot token in the Secrets tab.")
    exit(1)

# Global error handler to prevent crashes
@bot.event
async def on_error(event, *args, **kwargs):
    print(f"Bot error in {event}: {args}")
    # Don't crash the bot, just log the error

COLORS = {
    'red': 0xFF0066,
    'green': 0x00FF7F,
    'blue': 0x5865F2,
    'yellow': 0xFFD700,
    'purple': 0x800080,
    'pink': 0xFF69B4,
    'orange': 0xFFAA00
}

EMOJIS = {
    'wave': '👋',
    'trophy': '🏆',
    'party': '🎉',
    'chart': '📊',
    'arrow_up': '⬆️', 
    'arrow_down': '⬇️',
    'gift': '🎁',
    'tada': '🎊',
    'ticket': '🎫',
    'check': '✅',
    'cross': '❌'
}

TICKET_LINK = "https://discord.com/channels/1369990699042213918/1384085106561515560"

class GiveawayModal(discord.ui.Modal, title='Create Giveaway'):
    def __init__(self):
        super().__init__()

    duration = discord.ui.TextInput(
        label='Duration',
        placeholder='Ex: 10 minutes',
        required=True,
        max_length=100
    )

    winners = discord.ui.TextInput(
        label='Number Of Winners',
        placeholder='1',
        required=True,
        max_length=2
    )

    prize = discord.ui.TextInput(
        label='Prize',
        placeholder='Enter the prize',
        required=True,
        max_length=256
    )

    description = discord.ui.TextInput(
        label='Description',
        placeholder='Enter giveaway description (optional)',
        required=False,
        max_length=1000,
        style=discord.TextStyle.paragraph
    )

    async def on_submit(self, interaction: discord.Interaction):
        # Parse duration
        duration_str = self.duration.value.lower()
        
        # Extract number and unit
        import re
        match = re.search(r'(\d+)\s*(minute|minutes|min|hour|hours|hr|day|days|d|week|weeks|w)', duration_str)
        
        if not match:
            await interaction.response.send_message("❌ Invalid duration format. Use format like '10 minutes', '2 hours', '1 day'", ephemeral=True)
            return
        
        amount = int(match.group(1))
        unit = match.group(2)
        
        # Convert to minutes
        if unit in ['minute', 'minutes', 'min']:
            duration_minutes = amount
        elif unit in ['hour', 'hours', 'hr']:
            duration_minutes = amount * 60
        elif unit in ['day', 'days', 'd']:
            duration_minutes = amount * 60 * 24
        elif unit in ['week', 'weeks', 'w']:
            duration_minutes = amount * 60 * 24 * 7
        else:
            await interaction.response.send_message("❌ Invalid duration unit. Use minutes, hours, days, or weeks", ephemeral=True)
            return

        # Validate winners
        try:
            winner_count = int(self.winners.value)
            if winner_count < 1:
                await interaction.response.send_message("❌ Number of winners must be at least 1", ephemeral=True)
                return
        except ValueError:
            await interaction.response.send_message("❌ Invalid number of winners", ephemeral=True)
            return

        # Calculate end time
        end_time = datetime.now(timezone.utc) + timedelta(minutes=duration_minutes)
        
        # Create giveaway embed
        embed = discord.Embed(
            title=f"{EMOJIS['gift']} **GIVEAWAY** {EMOJIS['gift']}",
            description=f"**{self.prize.value}**",
            color=COLORS['red']
        )
        
        if self.description.value:
            embed.add_field(name="Description", value=self.description.value, inline=False)
        
        embed.add_field(name="Hosted by", value=interaction.user.mention, inline=True)
        embed.add_field(name="Entries", value="0", inline=True)
        embed.add_field(name="Winners", value=str(winner_count), inline=True)
        embed.add_field(name="Ends", value=f"<t:{int(end_time.timestamp())}:R>", inline=False)
        embed.add_field(name="", value="React with 🎉 to enter!", inline=False)
        
        embed.set_footer(text=f"Ends at")
        embed.timestamp = end_time

        await interaction.response.send_message(embed=embed)
        message = await interaction.original_response()
        
        # Add reaction
        await message.add_reaction("🎉")
        
        # Save to database
        giveaway_id = await db.create_giveaway(
            guild_id=interaction.guild.id,
            host_id=interaction.user.id,
            prize=self.prize.value,
            description=self.description.value or "",
            winners=winner_count,
            end_time=end_time.isoformat(),
            message_id=message.id,
            channel_id=interaction.channel.id
        )

class InviteBot(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = db
        self.invite_cache = {}  # guild_id -> {code: uses}
        self.check_giveaways.start()

    def cog_unload(self):
        self.check_giveaways.cancel()

    async def cache_invites(self, guild):
        try:
            invites = await guild.invites()
            self.invite_cache[guild.id] = {i.code: i.uses for i in invites}
            for inv in invites:
                inviter_id = inv.inviter.id if inv.inviter else None
                await self.db.upsert_invite_code(inv.code, guild.id, inviter_id, inv.uses, inv.max_uses)
        except discord.Forbidden:
            print(f"No permission to view invites in {guild.name}")

    @commands.Cog.listener()
    async def on_ready(self):
        print(f"Bot ready: {self.bot.user} (ID: {self.bot.user.id})")
        await self.db.create_tables()
        # Cache invites for all guilds and upsert codes
        for g in self.bot.guilds:
            await self.cache_invites(g)
        # sync commands
        try:
            await self.bot.tree.sync()
            print("Slash commands synced")
        except Exception as e:
            print("Failed to sync:", e)

    @commands.Cog.listener()
    async def on_disconnect(self):
        print("Bot disconnected, will attempt to reconnect...")

    @commands.Cog.listener()
    async def on_resumed(self):
        print("Bot connection resumed")

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        await self.cache_invites(guild)

    @commands.Cog.listener()
    async def on_invite_create(self, invite):
        self.invite_cache.setdefault(invite.guild.id, {})[invite.code] = invite.uses
        await self.db.upsert_invite_code(invite.code, invite.guild.id, invite.inviter.id if invite.inviter else None, invite.uses, invite.max_uses)

    @commands.Cog.listener()
    async def on_invite_delete(self, invite):
        self.invite_cache.setdefault(invite.guild.id, {}).pop(invite.code, None)
        # we keep DB record for historical reasons

    @commands.Cog.listener()
    async def on_member_join(self, member):
        guild = member.guild
        try:
            current_invites = await guild.invites()
            current_map = {i.code: i.uses for i in current_invites}

            if guild.id not in self.invite_cache:
                await self.cache_invites(guild)

            used = None
            for inv in current_invites:
                old = self.invite_cache.get(guild.id, {}).get(inv.code, 0)
                if inv.uses > old:
                    used = inv
                    break

            # update cache and DB codes
            self.invite_cache[guild.id] = current_map
            for inv in current_invites:
                inviter_id = inv.inviter.id if inv.inviter else None
                await self.db.upsert_invite_code(inv.code, guild.id, inviter_id, inv.uses, inv.max_uses)

            if used and used.inviter:
                inviter = used.inviter
                
                # Enhanced fake detection logic
                account_age = datetime.now(timezone.utc) - member.created_at
                is_self = (inviter.id == member.id)  # Self-invite
                is_new = (account_age < timedelta(days=7))  # New account
                
                # Check if this user was previously invited and left (rejoining)
                was_previously_invited = await self.db.check_previous_invite_relationship(guild.id, inviter.id, member.id)
                
                if is_self or is_new:
                    # Mark as fake invite for self-invites or new accounts
                    await self.db.add_fake_invite(inviter.id, guild.id, member.id)
                elif was_previously_invited:
                    # This is a rejoiner - count as regular invite but the left count will balance it out
                    await self.db.add_invite(inviter.id, guild.id, member.id)
                else:
                    # Valid new invite
                    await self.db.add_invite(inviter.id, guild.id, member.id)
                
                # Send welcome message
                ch_id = await self.db.get_welcome_channel(guild.id)
                if ch_id:
                    ch = guild.get_channel(ch_id)
                    if ch:
                        account_age = datetime.now(timezone.utc) - member.created_at
                        account_age_days = account_age.days
                        
                        # Build welcome message
                        description = f"Welcome to **{guild.name}**,\n{member.mention}!\nInvited by: {inviter.mention}"
                        
                        # Add warning for new accounts (< 7 days)
                        if account_age_days < 7:
                            description += f"\n⚠️ Account is new (< {account_age_days} days old) — counted as a fake invite."
                        
                        embed = discord.Embed(title=f"{EMOJIS['wave']} Welcome!", description=description, color=COLORS['red'])
                        embed.add_field(name="", value=f"Member #{guild.member_count}", inline=False)
                        embed.set_thumbnail(url=member.display_avatar.url)
                        await ch.send(embed=embed)
            else:
                # Unknown inviter - could be vanity URL or direct join
                ch_id = await self.db.get_welcome_channel(guild.id)
                if ch_id:
                    ch = guild.get_channel(ch_id)
                    if ch:
                        description = f"Welcome to **{guild.name}**,\n{member.mention}!"
                        embed = discord.Embed(title=f"{EMOJIS['wave']} Welcome!", description=description, color=COLORS['red'])
                        embed.add_field(name="", value=f"Member #{guild.member_count}", inline=False)
                        embed.set_thumbnail(url=member.display_avatar.url)
                        await ch.send(embed=embed)
        except Exception as e:
            print("on_member_join error:", e)

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before, after):
        """Log channel updates to mod logs"""
        try:
            mod_log_channel_id = await self.db.get_mod_log_channel(after.guild.id)
            if not mod_log_channel_id:
                return
                
            mod_channel = after.guild.get_channel(mod_log_channel_id)
            if not mod_channel:
                return
            
            changes = []
            
            # Check for name changes
            if before.name != after.name:
                changes.append(f"Name changed: #{before.name} -> #{after.name}")
            
            # Check for permission changes
            if before.overwrites != after.overwrites:
                # Find which role/user had permission changes
                before_perms = set(before.overwrites.keys())
                after_perms = set(after.overwrites.keys())
                
                # New overwrites
                for target in after_perms - before_perms:
                    if isinstance(target, discord.Role):
                        changes.append(f"Permissions changed for {target.mention}:")
                        perms = after.overwrites[target]
                        if perms.add_reactions:
                            changes.append("• Add Reactions")
                
                # Modified overwrites
                for target in before_perms & after_perms:
                    before_overwrite = before.overwrites[target]
                    after_overwrite = after.overwrites[target]
                    if before_overwrite != after_overwrite:
                        changes.append(f"Permissions changed for {target.mention}:")
                        # Check specific permission changes
                        if before_overwrite.add_reactions != after_overwrite.add_reactions:
                            if after_overwrite.add_reactions:
                                changes.append("• Add Reactions")
            
            if changes:
                description = f"# {after.mention} was changed:\n\n" + "\n".join(changes)
                description += f"\n\nID: {after.id} • {datetime.now().strftime('%m/%d/%y, %I:%M %p')}"
                
                embed = discord.Embed(
                    title="Channel Updated",
                    description=description,
                    color=0x00FF00,  # Green color like in image
                    timestamp=datetime.now(timezone.utc)
                )
                await mod_channel.send(embed=embed)
                
        except Exception as e:
            print("on_guild_channel_update error:", e)

    @commands.Cog.listener()
    async def on_message_delete(self, message):
        """Log message deletions to mod logs"""
        try:
            if message.author.bot:
                return
                
            mod_log_channel_id = await self.db.get_mod_log_channel(message.guild.id)
            if not mod_log_channel_id:
                return
                
            mod_channel = message.guild.get_channel(mod_log_channel_id)
            if not mod_channel:
                return
            
            # Get message content (truncate if too long)
            content = message.content[:100] if message.content else "No content"
            if len(message.content) > 100:
                content += "..."
            
            description = f"Message sent by {message.author.mention} Deleted in {message.channel.mention}\n{content}\n\nAuthor: {message.author.id} | Message ID: {message.id} • {datetime.now().strftime('%m/%d/%y, %I:%M %p')}"
            
            embed = discord.Embed(
                title="",
                description=description,
                color=0xFF4500,  # Orange color like in image
                timestamp=datetime.now(timezone.utc)
            )
            embed.set_author(name=message.author.name, icon_url=message.author.display_avatar.url)
            await mod_channel.send(embed=embed)
            
        except Exception as e:
            print("on_message_delete error:", e)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        try:
            await self.db.handle_member_leave(member.guild.id, member.id)
            
            # Send mod log for member leave
            mod_log_channel_id = await self.db.get_mod_log_channel(member.guild.id)
            if mod_log_channel_id:
                mod_channel = member.guild.get_channel(mod_log_channel_id)
                if mod_channel:
                    embed = discord.Embed(
                        title="Member Left",
                        description=f"{member.mention} {member.name}\n\nID: {member.id} • {datetime.now().strftime('%m/%d/%y, %I:%M %p')}",
                        color=0xFF0000,  # Red color like in image
                        timestamp=datetime.now(timezone.utc)
                    )
                    embed.set_author(name=member.name, icon_url=member.display_avatar.url)
                    await mod_channel.send(embed=embed)
        except Exception as e:
            print("on_member_remove error:", e)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        """Handle giveaway entries when users react"""
        if payload.user_id == self.bot.user.id:
            return
            
        if str(payload.emoji) != "🎉":
            return
            
        try:
            # Check if this is a giveaway message
            giveaway = await self.db.get_giveaway_by_message(payload.message_id)
            if not giveaway or giveaway['status'] != 'active':
                return
                
            # Add user to giveaway
            success = await self.db.add_giveaway_entry(giveaway['id'], payload.user_id, payload.guild_id)
            
            if success:
                # Update the giveaway message with new entry count
                channel = self.bot.get_channel(payload.channel_id)
                if channel:
                    try:
                        message = await channel.fetch_message(payload.message_id)
                        entry_count = await self.db.get_giveaway_entry_count(giveaway['id'])
                        
                        # Update embed
                        embed = message.embeds[0]
                        # Find and update the Entries field
                        for i, field in enumerate(embed.fields):
                            if field.name == "Entries":
                                embed.set_field_at(i, name="Entries", value=str(entry_count), inline=True)
                                break
                        
                        await message.edit(embed=embed)
                    except:
                        pass
                        
        except Exception as e:
            print(f"Error in on_raw_reaction_add: {e}")

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload):
        """Handle giveaway exits when users remove reactions"""
        if payload.user_id == self.bot.user.id:
            return
            
        if str(payload.emoji) != "🎉":
            return
            
        try:
            # Check if this is a giveaway message
            giveaway = await self.db.get_giveaway_by_message(payload.message_id)
            if not giveaway or giveaway['status'] != 'active':
                return
                
            # Remove user from giveaway
            success = await self.db.remove_giveaway_entry(giveaway['id'], payload.user_id)
            
            if success:
                # Note: In Discord bots, we can't send ephemeral messages outside of slash commands
                # The "You have already entered this giveaway!" message would typically be shown
                # by Discord's UI when someone tries to react again, but since they're removing
                # the reaction, we just handle the database removal
                
                # Update the giveaway message with new entry count
                channel = self.bot.get_channel(payload.channel_id)
                if channel:
                    try:
                        message = await channel.fetch_message(payload.message_id)
                        entry_count = await self.db.get_giveaway_entry_count(giveaway['id'])
                        
                        # Update embed
                        embed = message.embeds[0]
                        # Find and update the Entries field
                        for i, field in enumerate(embed.fields):
                            if field.name == "Entries":
                                embed.set_field_at(i, name="Entries", value=str(entry_count), inline=True)
                                break
                        
                        await message.edit(embed=embed)
                    except:
                        pass
                        
        except Exception as e:
            print(f"Error in on_raw_reaction_remove: {e}")

    # -------------------- /invites command (preserve original formatting) --------------------
    @app_commands.command(name="invites", description="Show invite statistics for a user")
    @app_commands.describe(user="The user to check invites for (optional)")
    async def invites(self, interaction: discord.Interaction, user: discord.Member = None):
        target = user or interaction.user
        stats = await self.db.get_user_invites(target.id, interaction.guild.id)
        
        embed = discord.Embed(color=COLORS['blue'])
        embed.set_author(name=f"{target.display_name}'s invites in {interaction.guild.name}", icon_url=target.display_avatar.url)
        embed.add_field(name=f"{EMOJIS['chart']} Total", value=f"`{stats['total']}`", inline=True)
        embed.add_field(name=f"{EMOJIS['arrow_down']} Left", value=f"`{stats['left']}`", inline=True)
        embed.add_field(name=f"{EMOJIS['cross']} Fake", value=f"`{stats['fake']}`", inline=True)
        embed.add_field(name=f"{EMOJIS['arrow_up']} Bonus", value=f"`{stats['bonus']}`", inline=True)
        embed.add_field(name=f"{EMOJIS['ticket']} Claims", value=f"`{stats['claimed']}`", inline=True)
        embed.add_field(name=f"{EMOJIS['trophy']} Net", value=f"`{stats['net']}`", inline=True)
        
        await interaction.response.send_message(embed=embed)

    # -------------------- /claimcheck command --------------------
    @app_commands.command(name="claimcheck", description="Check available claims for a user")
    @app_commands.describe(user="The user to check claims for (optional)")
    async def claimcheck(self, interaction: discord.Interaction, user: discord.Member = None):
        target = user or interaction.user
        stats = await self.db.get_user_invites(target.id, interaction.guild.id)
        
        # Net invites (invites that can be claimed)
        available_claims = max(0, stats['net'] - stats['claimed'])
        
        embed = discord.Embed(
            title=f"{EMOJIS['ticket']} Claim Check",
            color=COLORS['green']
        )
        embed.set_author(name=target.display_name, icon_url=target.display_avatar.url)
        embed.add_field(name="Available Claims", value=f"`{available_claims}`", inline=True)
        embed.add_field(name="Used Claims", value=f"`{stats['claimed']}`", inline=True)
        embed.add_field(name="Net Invites", value=f"`{stats['net']}`", inline=True)
        
        await interaction.response.send_message(embed=embed)

    # -------------------- /addclaims command (staff only) --------------------
    @app_commands.command(name="addclaims", description="Add claims to a user (Staff only)")
    @app_commands.describe(user="The user to add claims to", amount="Amount of claims to add")
    async def addclaims(self, interaction: discord.Interaction, user: discord.Member, amount: int):
        # Check if user has admin or manage server permissions
        if not (interaction.user.guild_permissions.administrator or interaction.user.guild_permissions.manage_guild):
            await interaction.response.send_message("❌ You need admin or manage server permissions to use this command.", ephemeral=True)
            return
        
        if amount <= 0:
            await interaction.response.send_message("❌ Amount must be positive.", ephemeral=True)
            return
        
        await self.db.add_claims(user.id, interaction.guild.id, amount)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Claims Added",
            description=f"Added `{amount}` claims to {user.mention}",
            color=COLORS['green']
        )
        
        await interaction.response.send_message(embed=embed)

    # -------------------- /removeclaims command (staff only) --------------------
    @app_commands.command(name="removeclaims", description="Remove claims from a user (Staff only)")
    @app_commands.describe(user="The user to remove claims from", amount="Amount of claims to remove")
    async def removeclaims(self, interaction: discord.Interaction, user: discord.Member, amount: int):
        # Check if user has admin or manage server permissions
        if not (interaction.user.guild_permissions.administrator or interaction.user.guild_permissions.manage_guild):
            await interaction.response.send_message("❌ You need admin or manage server permissions to use this command.", ephemeral=True)
            return
        
        if amount <= 0:
            await interaction.response.send_message("❌ Amount must be positive.", ephemeral=True)
            return
        
        await self.db.remove_claims(user.id, interaction.guild.id, amount)
        
        embed = discord.Embed(
            title=f"{EMOJIS['cross']} Claims Removed",
            description=f"Removed `{amount}` claims from {user.mention}",
            color=COLORS['red']
        )
        
        await interaction.response.send_message(embed=embed)

    # -------------------- /leaderboard command --------------------
    @app_commands.command(name="leaderboard", description="Show the invite leaderboard")
    async def leaderboard(self, interaction: discord.Interaction):
        leaders = await self.db.get_invite_leaderboard(interaction.guild.id, 10)
        
        if not leaders:
            embed = discord.Embed(
                title=f"{EMOJIS['chart']} Invite Leaderboard",
                description="No invite data found.",
                color=COLORS['blue']
            )
            await interaction.response.send_message(embed=embed)
            return
        
        description = ""
        for i, leader in enumerate(leaders):
            try:
                user = interaction.guild.get_member(leader['user_id'])
                name = user.display_name if user else f"User#{leader['user_id']}"
                description += f"**{i+1}.** {name} - `{leader['net']}` invites\n"
            except:
                description += f"**{i+1}.** User#{leader['user_id']} - `{leader['net']}` invites\n"
        
        embed = discord.Embed(
            title=f"{EMOJIS['trophy']} Invite Leaderboard",
            description=description,
            color=COLORS['yellow']
        )
        
        await interaction.response.send_message(embed=embed)

    # -------------------- /syncinvites command (admin only) --------------------
    @app_commands.command(name="syncinvites", description="Sync historical invite data (Admin only)")
    async def syncinvites(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Only administrators can use this command.", ephemeral=True)
            return
        
        await interaction.response.defer()
        
        try:
            invites = await interaction.guild.invites()
            invite_data = {}
            
            for inv in invites:
                if inv.inviter and inv.uses > 0:
                    invite_data[inv.code] = {
                        'inviter_id': inv.inviter.id,
                        'uses': inv.uses,
                        'max_uses': inv.max_uses
                    }
            
            if invite_data:
                await self.db.sync_historical_invites(interaction.guild.id, invite_data)
                embed = discord.Embed(
                    title=f"{EMOJIS['check']} Sync Complete",
                    description=f"Synced {len(invite_data)} invite codes with historical data.",
                    color=COLORS['green']
                )
            else:
                embed = discord.Embed(
                    title=f"{EMOJIS['cross']} No Data",
                    description="No historical invite data found to sync.",
                    color=COLORS['yellow']
                )
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            embed = discord.Embed(
                title=f"{EMOJIS['cross']} Error",
                description=f"Failed to sync invites: {str(e)}",
                color=COLORS['red']
            )
            await interaction.followup.send(embed=embed)

    # -------------------- Staff Management Commands --------------------
    @app_commands.command(name="promote", description="Promote a user by giving them a role")
    @app_commands.describe(user="The user to promote", role="The role to give them")
    async def promote(self, interaction: discord.Interaction, user: discord.Member, role: discord.Role):
        # Check if user has manage roles permission
        if not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message("❌ You need manage roles permission to use this command.", ephemeral=True)
            return
        
        if role in user.roles:
            await interaction.response.send_message(f"❌ {user.mention} already has the {role.mention} role.", ephemeral=True)
            return
        
        try:
            await user.add_roles(role)
            
            embed = discord.Embed(
                title=f"{EMOJIS['arrow_up']} User Promoted",
                description=f"{user.mention} has been given the {role.mention} role.",
                color=COLORS['green']
            )
            
            await interaction.response.send_message(embed=embed)
            
            # Log to staff log channel
            staff_log_id = await self.db.get_staff_log_channel(interaction.guild.id)
            if staff_log_id:
                staff_channel = interaction.guild.get_channel(staff_log_id)
                if staff_channel:
                    log_embed = discord.Embed(
                        title="User Promoted",
                        description=f"{user.mention} was promoted by {interaction.user.mention}\nRole: {role.mention}",
                        color=COLORS['green'],
                        timestamp=datetime.now(timezone.utc)
                    )
                    await staff_channel.send(embed=log_embed)
        except discord.Forbidden:
            await interaction.response.send_message("❌ I don't have permission to add that role.", ephemeral=True)

    @app_commands.command(name="demote", description="Demote a user by removing a role")
    @app_commands.describe(user="The user to demote", role="The role to remove from them")
    async def demote(self, interaction: discord.Interaction, user: discord.Member, role: discord.Role):
        # Check if user has manage roles permission
        if not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message("❌ You need manage roles permission to use this command.", ephemeral=True)
            return
        
        if role not in user.roles:
            await interaction.response.send_message(f"❌ {user.mention} doesn't have the {role.mention} role.", ephemeral=True)
            return
        
        try:
            await user.remove_roles(role)
            
            embed = discord.Embed(
                title=f"{EMOJIS['arrow_down']} User Demoted",
                description=f"{user.mention} has been removed from the {role.mention} role.",
                color=COLORS['orange']
            )
            
            await interaction.response.send_message(embed=embed)
            
            # Log to staff log channel
            staff_log_id = await self.db.get_staff_log_channel(interaction.guild.id)
            if staff_log_id:
                staff_channel = interaction.guild.get_channel(staff_log_id)
                if staff_channel:
                    log_embed = discord.Embed(
                        title="User Demoted",
                        description=f"{user.mention} was demoted by {interaction.user.mention}\nRole: {role.mention}",
                        color=COLORS['orange'],
                        timestamp=datetime.now(timezone.utc)
                    )
                    await staff_channel.send(embed=log_embed)
        except discord.Forbidden:
            await interaction.response.send_message("❌ I don't have permission to remove that role.", ephemeral=True)

    @app_commands.command(name="setstafflog", description="Set the staff log channel")
    @app_commands.describe(channel="The channel to use for staff logs")
    async def setstafflog(self, interaction: discord.Interaction, channel: discord.TextChannel):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Only administrators can use this command.", ephemeral=True)
            return
        
        await self.db.set_staff_log_channel(interaction.guild.id, channel.id)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Staff Log Channel Set",
            description=f"Staff logs will now be sent to {channel.mention}",
            color=COLORS['green']
        )
        
        await interaction.response.send_message(embed=embed)

    # -------------------- Server Settings Commands --------------------
    @app_commands.command(name="setwelcome", description="Set the welcome channel")
    @app_commands.describe(channel="The channel where welcome messages will be sent")
    async def setwelcome(self, interaction: discord.Interaction, channel: discord.TextChannel):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Only administrators can use this command.", ephemeral=True)
            return
        
        await self.db.set_welcome_channel(interaction.guild.id, channel.id)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Welcome Channel Set",
            description=f"Welcome messages will now be sent to {channel.mention}",
            color=COLORS['green']
        )
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="setmodlogs", description="Set the moderation log channel")
    @app_commands.describe(channel="The channel where mod logs will be sent")
    async def setmodlogs(self, interaction: discord.Interaction, channel: discord.TextChannel):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Only administrators can use this command.", ephemeral=True)
            return
        
        await self.db.set_mod_log_channel(interaction.guild.id, channel.id)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Mod Log Channel Set",
            description=f"Moderation logs will now be sent to {channel.mention}",
            color=COLORS['green']
        )
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="testwelcome", description="Test the welcome message format")
    @app_commands.describe(member="Member to use for testing (optional)", inviter="Who invited them (optional)")
    async def testwelcome(self, interaction: discord.Interaction, member: discord.Member = None, inviter: discord.Member = None):
        """Test welcome message"""
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("❌ You don't have permission to test welcome messages!", ephemeral=True)
            return
            
        # Use provided member or default to command user
        test_member = member if member else interaction.user
        test_inviter = inviter if inviter else interaction.user
        
        # Create welcome embed exactly like the real one
        if inviter:
            embed = discord.Embed(
                title=f"{EMOJIS['wave']} Welcome!",
                description=f"Welcome {test_member.mention} to **{interaction.guild.name}**!\n\nInvited by: {test_inviter.mention}",
                color=COLORS['green']
            )
        else:
            embed = discord.Embed(
                title=f"{EMOJIS['wave']} Welcome!",
                description=f"Welcome {test_member.mention} to **{interaction.guild.name}**!",
                color=COLORS['green']
            )
        
        embed.set_thumbnail(url=test_member.display_avatar.url)
        embed.set_footer(text="This is a test welcome message")
        
        await interaction.response.send_message(embed=embed)

    # -------------------- Giveaway Commands --------------------
    @app_commands.command(name="gcreate", description="Create a new giveaway")
    async def gcreate(self, interaction: discord.Interaction):
        """Create a giveaway using a form modal"""
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("❌ You need manage messages permission to create giveaways.", ephemeral=True)
            return
            
        modal = GiveawayModal()
        await interaction.response.send_modal(modal)

    @app_commands.command(name="glist", description="List active giveaways")
    async def glist(self, interaction: discord.Interaction):
        """List all active giveaways in the server"""
        giveaways = await self.db.get_active_giveaways(interaction.guild.id)
        
        if not giveaways:
            embed = discord.Embed(
                title=f"{EMOJIS['gift']} Active Giveaways",
                description="No active giveaways found.",
                color=COLORS['red']
            )
            await interaction.response.send_message(embed=embed)
            return
        
        description = ""
        for i, giveaway in enumerate(giveaways[:10]):  # Limit to 10
            try:
                channel = interaction.guild.get_channel(giveaway['channel_id'])
                channel_mention = channel.mention if channel else f"#{giveaway['channel_id']}"
                
                end_time = datetime.fromisoformat(giveaway['end_time'])
                description += f"**{i+1}.** {giveaway['prize']}\n"
                description += f"• Channel: {channel_mention}\n"
                description += f"• Ends: <t:{int(end_time.timestamp())}:R>\n"
                description += f"• Winners: {giveaway['winners']}\n\n"
            except:
                description += f"**{i+1}.** {giveaway['prize']} (Error loading details)\n\n"
        
        embed = discord.Embed(
            title=f"{EMOJIS['gift']} Active Giveaways",
            description=description,
            color=COLORS['red']
        )
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="gend", description="End a giveaway early")
    @app_commands.describe(message_id="The message ID of the giveaway to end")
    async def gend(self, interaction: discord.Interaction, message_id: str):
        """End a giveaway early"""
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("❌ You need manage messages permission to end giveaways.", ephemeral=True)
            return
        
        try:
            msg_id = int(message_id)
        except ValueError:
            await interaction.response.send_message("❌ Invalid message ID.", ephemeral=True)
            return
        
        giveaway = await self.db.get_giveaway_by_message(msg_id)
        if not giveaway:
            await interaction.response.send_message("❌ Giveaway not found.", ephemeral=True)
            return
        
        if giveaway['status'] != 'active':
            await interaction.response.send_message("❌ This giveaway is not active.", ephemeral=True)
            return
        
        await self.end_giveaway_by_id(giveaway['id'])
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Giveaway Ended",
            description=f"Giveaway for **{giveaway['prize']}** has been ended early.",
            color=COLORS['green']
        )
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="greroll", description="Reroll winners for a giveaway")
    @app_commands.describe(message_id="The message ID of the giveaway to reroll")
    async def greroll(self, interaction: discord.Interaction, message_id: str):
        """Reroll winners for an ended giveaway"""
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("❌ You need manage messages permission to reroll giveaways.", ephemeral=True)
            return
        
        try:
            msg_id = int(message_id)
        except ValueError:
            await interaction.response.send_message("❌ Invalid message ID.", ephemeral=True)
            return
        
        giveaway = await self.db.get_giveaway_by_message(msg_id)
        if not giveaway:
            await interaction.response.send_message("❌ Giveaway not found.", ephemeral=True)
            return
        
        if giveaway['status'] != 'ended':
            await interaction.response.send_message("❌ This giveaway is still active or has not ended yet.", ephemeral=True)
            return
        
        # Get entries and select winners
        entries = await self.db.get_giveaway_entries(giveaway['id'])
        if not entries:
            await interaction.response.send_message("❌ No entries found for this giveaway.", ephemeral=True)
            return
        
        winners = random.sample(entries, min(len(entries), giveaway['winners']))
        
        # Create winner announcement
        winner_mentions = []
        for winner_id in winners:
            user = interaction.guild.get_member(winner_id)
            if user:
                winner_mentions.append(user.mention)
            else:
                winner_mentions.append(f"<@{winner_id}>")
        
        # Get host user mention
        host_user = interaction.guild.get_member(giveaway['host_id'])
        host_mention = host_user.mention if host_user else f"<@{giveaway['host_id']}>"
        
        embed = discord.Embed(
            title=f"{EMOJIS['party']} Congratulations!",
            color=COLORS['red']
        )
        embed.add_field(name="Prize:", value=f"{giveaway['prize']} each", inline=False)
        embed.add_field(name="Winner(s):", value=', '.join(winner_mentions), inline=False)
        embed.add_field(name="Hosted by:", value=host_mention, inline=False)
        embed.add_field(name="", value="─" * 25, inline=False)
        embed.add_field(name="", value=f"• Open a ticket in <#{TICKET_LINK.split('/')[-1]}> | tickets", inline=False)
        embed.add_field(name="", value="• Please take a screenshot of this message and send it in your claim ticket!", inline=False)
        
        # First respond with the embed
        await interaction.response.send_message(embed=embed)
        # Then ping the winners
        await interaction.followup.send(' '.join(winner_mentions))

    @app_commands.command(name="ping", description="Check bot latency")
    async def ping(self, interaction: discord.Interaction):
        """Simple ping command to check bot responsiveness"""
        latency = round(self.bot.latency * 1000)
        
        embed = discord.Embed(
            title="🏓 Pong!",
            description=f"Bot latency: `{latency}ms`",
            color=COLORS['green']
        )
        
        await interaction.response.send_message(embed=embed)

    # -------------------- Background Tasks --------------------
    @tasks.loop(minutes=1)
    async def check_giveaways(self):
        """Check for expired giveaways and end them"""
        try:
            for guild in self.bot.guilds:
                giveaways = await self.db.get_active_giveaways(guild.id)
                
                for giveaway in giveaways:
                    try:
                        end_time = datetime.fromisoformat(giveaway['end_time'])
                        if datetime.now(timezone.utc) >= end_time:
                            await self.end_giveaway_by_id(giveaway['id'])
                    except Exception as e:
                        print(f"Error checking giveaway {giveaway['id']}: {e}")
        except Exception as e:
            print(f"Error in check_giveaways task: {e}")

    async def end_giveaway_by_id(self, giveaway_id):
        """End a giveaway by its ID"""
        try:
            giveaway = await self.db.get_giveaway(giveaway_id)
            if not giveaway or giveaway['status'] != 'active':
                return
            
            # Mark as ended
            await self.db.end_giveaway(giveaway_id)
            
            # Get entries and select winners
            entries = await self.db.get_giveaway_entries(giveaway_id)
            
            # Get the channel and message
            guild = self.bot.get_guild(giveaway['guild_id'])
            if not guild:
                return
            
            channel = guild.get_channel(giveaway['channel_id'])
            if not channel:
                return
            
            try:
                message = await channel.fetch_message(giveaway['message_id'])
            except:
                return
            
            # Update the original message
            embed = message.embeds[0]
            embed.title = f"{EMOJIS['party']} **GIVEAWAY ENDED** {EMOJIS['party']}"
            embed.color = 0x808080  # Gray color for ended giveaway
            
            # Find and update the Entries field to show final count
            entry_count = len(entries)
            for i, field in enumerate(embed.fields):
                if field.name == "Entries":
                    embed.set_field_at(i, name="Entries", value=str(entry_count), inline=True)
                elif field.name == "":
                    if "React with" in field.value:
                        embed.set_field_at(i, name="", value="**This giveaway has ended!**", inline=False)
            
            await message.edit(embed=embed)
            
            # Announce winners
            if entries:
                winners = random.sample(entries, min(len(entries), giveaway['winners']))
                
                winner_mentions = []
                for winner_id in winners:
                    user = guild.get_member(winner_id)
                    if user:
                        winner_mentions.append(user.mention)
                    else:
                        winner_mentions.append(f"<@{winner_id}>")
                
                # First ping the winners
                await channel.send(' '.join(winner_mentions))
                
                # Get host user mention
                host_user = guild.get_member(giveaway['host_id'])
                host_mention = host_user.mention if host_user else f"<@{giveaway['host_id']}>"
                
                # Then send congratulations embed
                winner_embed = discord.Embed(
                    title=f"{EMOJIS['party']} Congratulations!",
                    color=COLORS['red']
                )
                winner_embed.add_field(name="Prize:", value=f"{giveaway['prize']} each", inline=False)
                winner_embed.add_field(name="Winner(s):", value=', '.join(winner_mentions), inline=False)
                winner_embed.add_field(name="Hosted by:", value=host_mention, inline=False)
                winner_embed.add_field(name="", value="─" * 25, inline=False)
                winner_embed.add_field(name="", value=f"• Open a ticket in <#{TICKET_LINK.split('/')[-1]}> | tickets", inline=False)
                winner_embed.add_field(name="", value="• Please take a screenshot of this message and send it in your claim ticket!", inline=False)
                
                await channel.send(embed=winner_embed)
            else:
                no_winner_embed = discord.Embed(
                    title=f"{EMOJIS['cross']} Giveaway Ended",
                    description=f"**Prize:** {giveaway['prize']}\n\nNo one entered this giveaway. No winners selected.",
                    color=COLORS['red']
                )
                
                await channel.send(embed=no_winner_embed)
                
        except Exception as e:
            print(f"Error ending giveaway {giveaway_id}: {e}")

# Add the cog to the bot
async def main():
    await bot.add_cog(InviteBot(bot))
    await bot.start(DISCORD_TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
