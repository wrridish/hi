# Discord Bot Deployment Guide

## Files Included
- `main.py` - Main bot file with all commands
- `database.py` - Database handler for SQLite
- `keep_alive.py` - Flask server for hosting
- `deploy-requirements.txt` - Dependencies (rename to requirements.txt)
- `runtime.txt` - Python version specification
- `Procfile` - Process file for Heroku/Render
- `pyproject.toml` - Project configuration

## For Render Deployment

1. **Upload Files**: Upload all files to your Render service
2. **Rename File**: Change `deploy-requirements.txt` to `requirements.txt`
3. **Environment Variables**: 
   - Add `DISCORD_TOKEN` with your bot token
4. **Build Command**: `pip install -r requirements.txt`
5. **Start Command**: `python main.py`

## Bot Commands

### Invite Management
- `/invites [user]` - Show invite stats
- `/leaderboard` - Top inviters
- `/addclaims <user> <amount>` - Add claims (Staff)
- `/removeclaims <user> <amount>` - Remove claims (Staff)
- `/claimcheck [user]` - Check available claims
- `/syncinvites` - Sync invite data (Admin)

### Giveaways (Red Theme)
- `/gcreate` - Create giveaway with form
- `/glist` - List active giveaways
- `/gend <message_id>` - End giveaway early
- `/greroll <message_id>` - Reroll winners

### Staff Management
- `/promote <user> <role>` - Give role
- `/demote <user> <role>` - Remove role
- `/setstafflog <channel>` - Set staff log channel

### Server Settings
- `/setwelcome <channel>` - Set welcome channel
- `/setmodlogs <channel>` - Set mod log channel

### Utility
- `/ping` - Check bot latency

## Features
- Complete invite tracking with fake invite detection
- Red-themed giveaway system with proper entry counting
- Form-based giveaway creation
- Winner announcements with ticket channel integration
- Automatic moderation logging
- Staff management with logging
- SQLite database with proper threading

## Bot Permissions Required
- Manage Messages
- Manage Roles
- View Channels
- Send Messages
- Use Slash Commands
- Read Message History
- Add Reactions