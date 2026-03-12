import os
import json
from typing import Dict, Any, Set

import discord
from discord.ext import commands, tasks
import feedparser
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0"))
FEED_URL = os.getenv("FEED_URL", "https://www.cheapies.nz/deals/feed")
CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "300"))
SEEN_FILE = "seen_deals.json"

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)


def load_seen() -> Set[str]:
    if not os.path.exists(SEEN_FILE):
        return set()
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return set(data)
    except Exception:
        return set()


def save_seen(seen: Set[str]) -> None:
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(seen)), f, indent=2)


seen_deals = load_seen()


def get_entry_id(entry: Dict[str, Any]) -> str:
    return entry.get("id") or entry.get("link") or entry.get("title", "")


def build_embed(entry: Dict[str, Any]) -> discord.Embed:
    title = entry.get("title", "New Cheapies Deal")
    cheapies_link = entry.get("link", "https://www.cheapies.nz/")

    # Default website link
    website_link = cheapies_link

    # Try to find external store link
    if "links" in entry:
        for link in entry.links:
            href = link.get("href", "")
            if "cheapies.nz" not in href:
                website_link = href
                break

    embed = discord.Embed(
        title=title,
        url=cheapies_link
    )

    embed.set_author(name="Cheapies")

    embed.add_field(
        name="Deal Info",
        value=f"[Click Here]({cheapies_link})",
        inline=True
    )

    embed.add_field(
        name="Website",
        value=f"[Click Here]({website_link})",
        inline=True
    )

    embed.set_footer(text="Collectable | Cheapies Monitor")

    return embed


@tasks.loop(seconds=CHECK_INTERVAL)
async def check_feed():
    await bot.wait_until_ready()

    try:
        channel = await bot.fetch_channel(CHANNEL_ID)

        feed = feedparser.parse(FEED_URL)
        new_entries = []

        for entry in reversed(feed.entries):
            deal_id = get_entry_id(entry)
            if deal_id and deal_id not in seen_deals:
                new_entries.append(entry)

        for entry in new_entries:
            deal_id = get_entry_id(entry)
            embed = build_embed(entry)
            await channel.send(embed=embed)
            seen_deals.add(deal_id)

        if new_entries:
            save_seen(seen_deals)

    except Exception as e:
        print(f"Error checking feed: {e}")


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    if not check_feed.is_running():
        check_feed.start()


@bot.command()
async def ping(ctx):
    await ctx.send("Pong!")


@bot.command()
async def checknow(ctx):
    await ctx.send("Checking Cheapies feed now...")
    await check_feed()


if not DISCORD_TOKEN:
    raise ValueError("DISCORD_TOKEN is missing in your .env file")

if CHANNEL_ID == 0:
    raise ValueError("CHANNEL_ID is missing or invalid in your .env file")

bot.run(DISCORD_TOKEN)