# Discord Invite Tracking Bot

## Overview

This is a Discord bot built with Python and discord.py that provides comprehensive invite tracking, giveaway management, staff administration, and server management tools for Discord servers. The bot tracks user invitations, manages server giveaways, provides moderation tools, and maintains detailed logs of server activities.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Backend Architecture
- **Language**: Python 3.x with discord.py framework
- **Architecture Pattern**: Event-driven bot with modular cog-based design
- **Bot Framework**: Discord.py with full intents for comprehensive server monitoring
- **Database Layer**: Custom SQLite wrapper class with threading locks for data consistency
- **Deployment**: Flask-based keep-alive server for hosting on platforms like Replit

### Core Design Decisions

**Event-Driven Invite Tracking**: The bot maintains an invite cache that tracks Discord invite usage by comparing invite statistics before and after member joins. This approach allows accurate attribution of new members to specific inviters without relying on Discord's limited invite event data.

**Modular Cog System**: All bot functionality is organized into cogs that handle specific domains - invite tracking, giveaways, staff management, and server administration. This design promotes code organization and allows for easy feature addition or removal.

**Threaded Database Access**: The Database class uses threading locks to ensure data consistency when multiple operations access SQLite concurrently. This prevents race conditions during high-activity periods when multiple users join simultaneously.

**Configuration-Driven UI**: Colors, emojis, and message templates are centralized in configuration dictionaries, allowing easy theming and consistent visual presentation across all bot interactions.

### Database Schema
- **user_invites**: Composite primary key (user_id, guild_id) tracking total invites, left invites, fake invites, bonus invites, and claimed invites
- **invite_codes**: Primary key (code, guild_id) storing invite metadata including inviter, usage counts, and creation timestamps
- **invite_relationships**: Auto-incrementing primary key tracking the relationship between inviters and invited users with join timestamps
- **giveaways**: Auto-incrementing primary key managing giveaway lifecycle, participant data, and winner selection
- **guild_settings**: Guild configuration for welcome channels, staff log channels, and moderation log channels

### Command Architecture
The bot implements slash commands as the primary user interface:

- **Invite Management**: `/invites`, `/claimcheck`, `/addclaims`, `/removeclaims`, `/leaderboard`, `/syncinvites`
- **Staff Tools**: `/promote`, `/demote`, `/setstafflog` with role management and logging
- **Giveaway System**: `/gcreate`, `/glist`, `/gend`, `/greroll`, `/ping` with automated management
- **Server Administration**: `/setwelcome`, `/setmodlogs` with comprehensive audit logging
- **Moderation Logging**: Real-time logging of channel updates, member departures, and message deletions

### Background Task System
The bot uses discord.py's task system for automated operations like giveaway monitoring and invite cache maintenance, ensuring consistent background processing without blocking user interactions.

## External Dependencies

### Core Dependencies
- **discord.py**: Primary framework for Discord bot functionality and API interactions
- **SQLite3**: Built-in Python database engine for persistent data storage
- **Flask**: Lightweight web framework for keep-alive server functionality
- **asyncio**: Python's asynchronous programming framework for handling concurrent operations

### Runtime Environment
- **Replit Hosting**: Designed for deployment on Replit with keep-alive server to prevent sleeping
- **Environment Variables**: Requires DISCORD_TOKEN environment variable for bot authentication
- **Python 3.x Runtime**: Compatible with modern Python versions supporting asyncio and discord.py

### Discord API Integration
- **Discord Bot Token**: Required for authentication with Discord's API
- **Discord Intents**: Uses privileged intents for member tracking and message content access
- **Slash Commands**: Implements Discord's modern slash command interface for user interactions