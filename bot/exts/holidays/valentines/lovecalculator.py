import bisect
import hashlib
import json
import random
from pathlib import Path

import discord
from discord import Member
from discord.ext import commands
from discord.ext.commands import BadArgument, Cog
from pydis_core.utils.logging import get_logger

from bot.bot import Bot
from bot.constants import Channels, Month, PYTHON_PREFIX, Roles
from bot.utils.decorators import in_month

log = get_logger(__name__)

LOVE_DATA = json.loads(Path("bot/resources/holidays/valentines/love_matches.json").read_text("utf8"))
LOVE_DATA = sorted((int(key), value) for key, value in LOVE_DATA.items())


class LoveCalculator(Cog):
    """A cog for calculating the love between two people."""

    @in_month(Month.FEBRUARY)
    @commands.command(aliases=("love_calculator", "love_calc"))
    @commands.cooldown(rate=1, per=5, type=commands.BucketType.user)
    async def love(self, ctx: commands.Context, who: Member, whom: Member | None = None) -> None:
        """
        Tells you how much the two love each other.

        This command requires at least one member as input, if two are given love will be calculated between
        those two users, if only one is given, the second member is assumed to be the invoker.
        Members are converted from:
          - User ID
          - Mention
          - name#discrim
          - name
          - nickname

        Any two arguments will always yield the same result, regardless of the order of arguments.
        """
        if (
            Roles.lovefest not in [role.id for role in who.roles]
            or (whom is not None and Roles.lovefest not in [role.id for role in whom.roles])
        ):
            raise BadArgument(
                "This command can only be ran against members with the lovefest role! "
                "This role be can assigned by running "
                f"`{PYTHON_PREFIX}subscribe` in <#{Channels.bot_commands}>."
            )

        if whom is None:
            whom = ctx.author

        # --- Calculation ---
        # Use IDs for stable love % regardless of nick/username changes
        who_id, whom_id = sorted([str(arg.id) for arg in (who, whom)])

        m = hashlib.sha256(who_id.encode() + whom_id.encode())
        love_percent = sum(m.digest()) % 101

        # --- Display ---
        def display_name(member: Member) -> str:
            return member.display_name  # prefers nickname, falls back to username

        who_name, whom_name = (display_name(who), display_name(whom))

        # Find appropriate love level text
        love_threshold = [threshold for threshold, _ in LOVE_DATA]
        index = bisect.bisect(love_threshold, love_percent) - 1
        _, data = LOVE_DATA[index]

        status = random.choice(data["titles"])
        embed = discord.Embed(
            title=status,
            description=f"{who_name} \N{HEAVY BLACK HEART} {whom_name} scored {love_percent}%!\n\u200b",
            color=discord.Color.dark_magenta()
        )
        embed.add_field(
            name="A letter from Dr. Love:",
            value=data["text"]
        )
        embed.set_footer(text=f"You can unsubscribe from lovefest by using {PYTHON_PREFIX}subscribe.")

        await ctx.send(embed=embed)


async def setup(bot: Bot) -> None:
    """Load the Love calculator Cog."""
    await bot.add_cog(LoveCalculator())
