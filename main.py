import config
from dotenv import load_dotenv
import os
import discord
import aiosqlite
import re
from discord.ext import commands

bot = commands.Bot(command_prefix = '$', intents = discord.Intents.all())

load_dotenv()

async def load_cogs():
    for folder in ('commands', 'listeners'):
        for filename in os.listdir(f'./{folder}'):
            if filename.endswith('.py'):
                await bot.load_extension(f'{folder}.{filename[:-3]}')
    print('Cogs loaded')

async def load_database():
    async with aiosqlite.connect(config.database) as database:
        await database.execute("""
            CREATE TABLE IF NOT EXISTS cooldowns (
                user_id INTEGER PRIMARY KEY,
                expiry_time REAL
            )                    
        """)

        await database.execute("""
            CREATE TABLE IF NOT EXISTS pending_submissions (
                submission_id INTEGER PRIMARY KEY,
                user_id INTEGER,
                song TEXT,
                submission_time REAL
            )
        """)

        await database.commit()
        print('Database loaded')

async def migrate_pending_submissions():
    channel = bot.get_channel(1546791867625246761)

    if not channel:
        print("Migration failed: Channel not found.")
        return

    count = 0

    async with aiosqlite.connect(config.database) as database:
        async for message in channel.history(limit=None, oldest_first=True):
            # Only process messages from the specified user
            if message.author.id != 1470156445352984659:
                continue

            try:
                # Extract submitter ID
                user_id = int(message.content.split("\n")[0])

                # Extract title and artist
                code = re.search(
                    r"```lua\s*(.*?)```",
                    message.content,
                    re.DOTALL
                ).group(1)

                title = re.search(
                    r'Title\s*=\s*"([^"]*)"',
                    code
                ).group(1)

                artist = re.search(
                    r'Artist\s*=\s*"([^"]*)"',
                    code
                ).group(1)

                song = f"{title} - {artist}"

                # Insert into database
                await database.execute("""
                    INSERT OR IGNORE INTO pending_submissions
                    (submission_id, user_id, song, submission_time)
                    VALUES (?, ?, ?, ?)
                """, (
                    message.id,
                    user_id,
                    song,
                    int(message.created_at.timestamp())
                ))

                count += 1

            except (ValueError, AttributeError, IndexError) as e:
                print(f"Skipping message {message.id}: {e}")

        await database.commit()

    print(f"Migration complete. Processed {count} messages.")

@bot.event
async def on_ready():
    await load_database()
    await migrate_pending_submissions()
    await load_cogs()
    synced = await bot.tree.sync()
    await bot.change_presence(status=discord.Status.online, activity=discord.Game(name="Join our group!"))
    print(f'{bot.user} is now online, synced {len(synced)} commands.')

@bot.event
async def on_guild_join(guild: discord.Guild):
    if guild.id not in config.servers:
        await guild.leave()

@bot.event
async def on_app_command_error(interaction, error):
    print(repr(error))

##==- Load Bot -==##
bot.run(os.getenv("DISCORD_BOT"))