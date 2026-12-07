import asyncio, json, os, subprocess
from pathlib import Path
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN", "")
OWNER_ID = int(os.getenv("DISCORD_OWNER_ID", "0"))
REPO = Path(os.getenv("REPO_PATH", "./workspace")).expanduser().resolve()
STATE = Path(os.getenv("STATE_FILE", "./data/settings.json")).expanduser().resolve()
intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)


def load_settings():
    STATE.parent.mkdir(parents=True, exist_ok=True)
    try:
        return json.loads(STATE.read_text()) if STATE.exists() else {"auto": False, "minutes": 15}
    except (OSError, json.JSONDecodeError):
        return {"auto": False, "minutes": 15}


settings = load_settings()


def save_settings():
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(settings, indent=2))


def owner(interaction):
    return OWNER_ID != 0 and interaction.user.id == OWNER_ID


async def git(*args):
    def run():
        return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, timeout=60)
    return await asyncio.to_thread(run)


async def ready():
    if not REPO.is_dir():
        return False, "Repository folder not found: " + str(REPO)
    result = await git("rev-parse", "--is-inside-work-tree")
    return (result.returncode == 0, "" if result.returncode == 0 else "Configured folder is not a Git repository")


async def commit_changes():
    ok, error = await ready()
    if not ok:
        return False, error, ""
    status = await git("status", "--porcelain")
    if status.returncode or not status.stdout.strip():
        return False, "No real file changes found. Empty commits are disabled.", ""
    staged = await git("add", "-A")
    if staged.returncode:
        return False, staged.stderr.strip(), ""
    diff = await git("diff", "--cached", "--quiet")
    if diff.returncode == 0:
        return False, "No staged changes to commit.", ""
    message = "chore: update repository (" + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC") + ")"
    result = await git("commit", "-m", message)
    if result.returncode:
        return False, result.stderr.strip() or "Commit failed", ""
    pushed = await git("push")
    if pushed.returncode:
        return False, "Commit created locally, but push failed: " + (pushed.stderr.strip() or pushed.stdout.strip()), ""
    sha = await git("rev-parse", "--short", "HEAD")
    return True, message, sha.stdout.strip()


async def check_owner(interaction):
    if not owner(interaction):
        await interaction.response.send_message("Only the configured bot owner can use this command.", ephemeral=True)
        return False
    return True


@tasks.loop(minutes=15)
async def auto_loop():
    if settings.get("auto", False):
        ok, message, sha = await commit_changes()
        if ok:
            print("[AUTO] pushed " + sha + ": " + message)
        elif "No real file changes" not in message:
            print("[AUTO] " + message)


@auto_loop.before_loop
async def before_auto():
    await bot.wait_until_ready()


@bot.event
async def on_ready():
    if not auto_loop.is_running():
        auto_loop.change_interval(minutes=int(settings.get("minutes", 15)))
        auto_loop.start()
    synced = await bot.tree.sync()
    print("Synced " + str(len(synced)) + " slash commands")
    print("Ready as " + str(bot.user) + "; watching " + str(REPO))


@bot.tree.command(name="commit", description="Commit and push actual pending file changes")
async def commit_cmd(interaction: discord.Interaction):
    if not await check_owner(interaction):
        return
    await interaction.response.defer(ephemeral=True)
    ok, message, sha = await commit_changes()
    await interaction.followup.send(("Success: " + sha + " — " + message) if ok else ("Not completed: " + message))


@bot.tree.command(name="auto", description="Enable or disable automatic commits")
async def auto_cmd(interaction: discord.Interaction, enabled: bool):
    if not await check_owner(interaction):
        return
    settings["auto"] = enabled
    save_settings()
    await interaction.response.send_message("Auto commit " + ("enabled" if enabled else "disabled") + ".", ephemeral=True)


@bot.tree.command(name="interval", description="Set check interval from 5 to 1440 minutes")
async def interval_cmd(interaction: discord.Interaction, minutes: app_commands.Range[int, 5, 1440]):
    if not await check_owner(interaction):
        return
    settings["minutes"] = int(minutes)
    save_settings()
    auto_loop.change_interval(minutes=int(minutes))
    await interaction.response.send_message("Check interval set to " + str(minutes) + " minutes.", ephemeral=True)


@bot.tree.command(name="status", description="Show bot and repository status")
async def status_cmd(interaction: discord.Interaction):
    if not await check_owner(interaction):
        return
    ok, error = await ready()
    pending = 0
    if ok:
        result = await git("status", "--short")
        pending = len(result.stdout.splitlines())
    embed = discord.Embed(title="VANTERION COMMIT BOT", color=0x7C3AED)
    embed.add_field(name="Auto", value="ON" if settings.get("auto") else "OFF")
    embed.add_field(name="Interval", value=str(settings.get("minutes", 15)) + " min")
    embed.add_field(name="Pending files", value=str(pending))
    embed.add_field(name="Repository", value=str(REPO), inline=False)
    if error:
        embed.add_field(name="Error", value=error, inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="history", description="Show the latest five commits")
async def history_cmd(interaction: discord.Interaction):
    if not await check_owner(interaction):
        return
    ok, error = await ready()
    if not ok:
        await interaction.response.send_message(error, ephemeral=True)
        return
    result = await git("log", "-5", "--pretty=format:%h %s (%cr)")
    await interaction.response.send_message(result.stdout[:1800] or "No commits yet.", ephemeral=True)


async def main():
    if not TOKEN or OWNER_ID == 0:
        raise RuntimeError("Set DISCORD_TOKEN and DISCORD_OWNER_ID in .env before starting.")
    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
