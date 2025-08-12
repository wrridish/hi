# Pure Python Discord Bot - No Flask Required

## Files for Render Deployment
- `main.py` - Main bot file (17 commands)
- `database.py` - SQLite database handler
- `simple-requirements.txt` - Only discord.py required
- `runtime.txt` - Python 3.11
- `Procfile` - Worker process (not web)

## Render Setup
1. Upload files to Render
2. Rename `simple-requirements.txt` to `requirements.txt`
3. Set service type to **Background Worker** (not Web Service)
4. Build Command: `pip install -r requirements.txt`
5. Start Command: `python main.py`
6. Add environment variable: `DISCORD_TOKEN`

## All 17 Bot Commands Work:

### Invite Management (6)
- `/invites [user]` - Show invite stats
- `/leaderboard` - Top inviters
- `/addclaims <user> <amount>` - Add claims (Staff)
- `/removeclaims <user> <amount>` - Remove claims (Staff)
- `/claimcheck [user]` - Check available claims
- `/syncinvites` - Sync invite data (Admin)

### Giveaways Red Theme (4)
- `/gcreate` - Create giveaway with form
- `/glist` - List active giveaways
- `/gend <message_id>` - End giveaway early
- `/greroll <message_id>` - Reroll winners

### Staff Management (3)
- `/promote <user> <role>` - Give role
- `/demote <user> <role>` - Remove role  
- `/setstafflog <channel>` - Set staff log channel

### Server Settings (3)
- `/setwelcome <channel>` - Set welcome channel
- `/setmodlogs <channel>` - Set mod log channel
- `/testwelcome [member] [inviter]` - Test welcome message

### Utility (1)
- `/ping` - Check bot latency

## Key Changes Made
- Removed Flask dependency completely
- No keep-alive server needed (Render handles this)
- Pure Python Discord bot
- Changed Procfile from "web" to "worker" process