import itertools
from datetime import date

import discord
from discord.ext import commands

from bot.bot import Bot
from bot.constants import Colours

# Rotate embed colours
COLORS = itertools.cycle([Colours.python_blue, Colours.python_yellow])

# Independence data (can later be moved to JSON or constants)
INDEPENDENCE_DAYS = {
    "usa": date(1776, 7, 4),
    "india": date(1947, 8, 15),
    "south korea": date(1945, 8, 15),
    "mexico": date(1810, 9, 16),
    "ghana": date(1957, 3, 6),
}

class Independence(commands.Cog):
    """Commands for checking Independence Day information."""

    @commands.command(name="independence_today", aliases=("ind_today",))
    async def independence_today(self, ctx: commands.Context) -> None:
        """Show countries celebrating independence today."""
        today = date.today()
        # collect all matches for today's month/day
        matches = [
            f"{country.title()} ({d.strftime('%Y')})"
            for country, d in INDEPENDENCE_DAYS.items()
            if d.month == today.month and d.day == today.day
        ]

        if matches:
            embed = discord.Embed(
                title="🎉 Independence Days Today",
                description=f"{today.strftime('%B %d')}",
                colour=next(COLORS),
            )
            embed.add_field(
                name="Countries",
                value="\n".join(matches),
                inline=False,
            )
        else:
            embed = discord.Embed(
                title="No Independence Days Today",
                description="Looks like no countries celebrate independence today.",
                colour=next(COLORS),
            )

        await ctx.send(embed=embed)

    @commands.command(name="independence_of", aliases=("ind_of",))
    async def independence_of(self, ctx: commands.Context, *, country: str) -> None:
        """Show the independence day of a given country."""
        key = country.lower()
        if key in INDEPENDENCE_DAYS:
            d = INDEPENDENCE_DAYS[key]
            embed = discord.Embed(
                title=f"Independence of {country.title()}",
                description=f"{country.title()} gained independence on {d.strftime('%B %d, %Y')}.",
                colour=next(COLORS),
            )
        else:
            embed = discord.Embed(
                title="❌ Not Found",
                description=f"I don't have data for {country.title()}.",
                colour=discord.Color.red(),
            )

        await ctx.send(embed=embed)


async def setup(bot: Bot) -> None:
    """Load the Independence Cog."""
    await bot.add_cog(Independence())
