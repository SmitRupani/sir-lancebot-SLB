import random
from collections.abc import Callable

import discord
from discord.ext.commands import Cog, Context, check, group
from discord.ui import Button, View

from bot.bot import Bot
from bot.constants import Emojis


def check_win(board: dict[int, str]) -> bool:
    """Check if any player has won the game."""
    return any(
        (
            # Horizontal
            board[1] == board[2] == board[3],
            board[4] == board[5] == board[6],
            board[7] == board[8] == board[9],
            # Vertical
            board[1] == board[4] == board[7],
            board[2] == board[5] == board[8],
            board[3] == board[6] == board[9],
            # Diagonal
            board[1] == board[5] == board[9],
            board[3] == board[5] == board[7],
        )
    )


class Player:
    """Human player."""

    def __init__(self, user: discord.User, ctx: Context, symbol: str):
        self.user = user
        self.ctx = ctx
        self.symbol = symbol

    def __str__(self) -> str:
        return self.user.mention


class AI:
    """Simple Tic Tac Toe AI opponent."""

    def __init__(self, bot_user: discord.Member, symbol: str):
        self.user = bot_user
        self.symbol = symbol

    async def get_move(self, board: dict[int, str]) -> int:
        """Get move from AI using a simple blocking/winning strategy."""
        possible_moves = [i for i, emoji in board.items() if emoji in list(Emojis.number_emojis.values())]

        for symbol in (Emojis.o_square, Emojis.x_square):
            for move in possible_moves:
                board_copy = board.copy()
                board_copy[move] = symbol
                if check_win(board_copy):
                    return move

        corners = [i for i in possible_moves if i in (1, 3, 7, 9)]
        if corners:
            return random.choice(corners)

        if 5 in possible_moves:
            return 5

        edges = [i for i in possible_moves if i in (2, 4, 6, 8)]
        return random.choice(edges)

    def __str__(self) -> str:
        return self.user.mention


class TicTacToeView(View):
    def __init__(self, game: "Game"):
        super().__init__(timeout=60)
        self.game = game
        self.update_buttons()

    def update_buttons(self):
        self.clear_items()
        for row in range(3):
            for col in range(3):
                idx = row * 3 + col + 1
                label = self.game.board[idx]
                disabled = label in (Emojis.x_square, Emojis.o_square) or self.game.over

                button = Button(
                    style=discord.ButtonStyle.secondary,
                    label=" " if label in Emojis.number_emojis.values() else label,
                    custom_id=str(idx),
                    disabled=disabled,
                    row=row
                )

            async def button_callback(interaction: discord.Interaction, idx=idx):
                await self.interaction_handler(interaction)

            button.callback = button_callback
            self.add_item(button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if self.game.over:
            await interaction.response.send_message("The game is over.", ephemeral=True)
            return False
        if isinstance(self.game.current, Player) and interaction.user.id != self.game.current.user.id:
            await interaction.response.send_message("It's not your turn!", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        self.game.over = True
        self.game.canceled = True
        if self.game.message:
            await self.game.message.edit(content="⏰ Game timed out!", view=None)

    async def interaction_handler(self, interaction: discord.Interaction):
        pos = int(interaction.data["custom_id"])
        self.game.board[pos] = self.game.current.symbol
        self.update_buttons()

        embed = discord.Embed(description=self.game.format_board())
        await interaction.response.edit_message(embed=embed, view=self)

        if check_win(self.game.board):
            self.game.winner, self.game.loser = self.game.current, self.game.next
            self.game.over = True
            await self.game.ctx.send(f":tada: {self.game.current} won this game! :tada:")
            self.stop()
            return

        # Switch turns
        self.game.current, self.game.next = self.game.next, self.game.current

        # AI move
        if isinstance(self.game.current, AI):
            ai_move = await self.game.current.get_move(self.game.board)
            self.game.board[ai_move] = self.game.current.symbol
            self.update_buttons()

            embed = discord.Embed(description=self.game.format_board())
            await self.game.message.edit(embed=embed, view=self)

            if check_win(self.game.board):
                self.game.winner, self.game.loser = self.game.current, self.game.next
                self.game.over = True
                await self.game.ctx.send(f":tada: {self.game.current} won this game! :tada:")
                self.stop()
                return

            self.game.current, self.game.next = self.game.next, self.game.current

        # Draw check
        if all(v in (Emojis.x_square, Emojis.o_square) for v in self.game.board.values()):
            self.game.draw = True
            self.game.over = True
            await self.game.ctx.send("It's a DRAW!")
            self.stop()


class Game:
    def __init__(self, players: list[Player | AI], ctx: Context):
        self.players = players
        self.ctx = ctx
        self.channel = ctx.channel
        self.board = {i: Emojis.number_emojis[i] for i in range(1, 10)}

        self.current = self.players[0]
        self.next = self.players[1]

        self.winner: Player | AI | None = None
        self.loser: Player | AI | None = None
        self.over = False
        self.canceled = False
        self.draw = False
        self.message: discord.Message | None = None

    def format_board(self) -> str:
        board = list(self.board.values())
        return "\n".join(
            f"{board[line]} {board[line + 1]} {board[line + 2]}"
            for line in range(0, len(board), 3)
        )

    async def play(self):
        await self.ctx.send("It's time for the game! Let's begin.")
        view = TicTacToeView(self)
        embed = discord.Embed(description=self.format_board())
        self.message = await self.ctx.send(embed=embed, view=view)
        view.game.message = self.message



def is_channel_free() -> Callable:
    """Check is channel where command will be invoked free."""
    async def predicate(ctx: Context) -> bool:
        return all(game.channel != ctx.channel for game in ctx.cog.games if not game.over)
    return check(predicate)


def is_requester_free() -> Callable:
    """Check is requester not already in any game."""
    async def predicate(ctx: Context) -> bool:
        return all(
            ctx.author not in (player.user for player in game.players) for game in ctx.cog.games if not game.over
        )
    return check(predicate)


class TicTacToe(Cog):
    """TicTacToe cog contains tic-tac-toe game commands."""

    def __init__(self):
        self.games: list[Game] = []

    @is_channel_free()
    @is_requester_free()
    @group(name="tictactoe", aliases=("ttt", "tic"), invoke_without_command=True)
    async def tic_tac_toe(self, ctx: Context, opponent: discord.User | None) -> None:
        """Tic Tac Toe game. Play against friends or AI. Use reactions to add your mark to field."""
        if opponent == ctx.author:
            await ctx.send("You can't play against yourself.")
            return
        if opponent is not None and not all(
            opponent not in (player.user for player in g.players) for g in ctx.cog.games if not g.over
        ):
            await ctx.send("Opponent is already in game.")
            return
        if opponent is None:
            game = Game(
                [Player(ctx.author, ctx, Emojis.x_square), AI(ctx.me, Emojis.o_square)],
                ctx
            )
        else:
            game = Game(
                [Player(ctx.author, ctx, Emojis.x_square), Player(opponent, ctx, Emojis.o_square)],
                ctx
            )
        self.games.append(game)
        if opponent is not None:
            if opponent.bot:  # check whether the opponent is a bot or not
                await ctx.send("You can't play Tic-Tac-Toe with bots!")
                return

            confirmed, msg = await game.get_confirmation()

            if not confirmed:
                if msg:
                    await ctx.send(msg)
                return
        await game.play()

    @tic_tac_toe.group(name="history", aliases=("log",), invoke_without_command=True)
    async def tic_tac_toe_logs(self, ctx: Context) -> None:
        """Show most recent tic-tac-toe games."""
        if len(self.games) < 1:
            await ctx.send("No recent games.")
            return
        log_games = []
        for i, game in enumerate(self.games):
            if game.over and not game.canceled:
                if game.draw:
                    log_games.append(
                        f"**#{i+1}**: {game.players[0]} vs {game.players[1]} (draw)"
                    )
                else:
                    log_games.append(
                        f"**#{i+1}**: {game.winner} :trophy: vs {game.loser}"
                    )
        await LinePaginator.paginate(
            log_games,
            ctx,
            discord.Embed(title="Most recent Tic Tac Toe games")
        )

    @tic_tac_toe_logs.command(name="show", aliases=("s",))
    async def show_tic_tac_toe_board(self, ctx: Context, game_id: int) -> None:
        """View game board by ID (ID is possible to get by `.tictactoe history`)."""
        if len(self.games) < game_id:
            await ctx.send("Game don't exist.")
            return
        game = self.games[game_id - 1]

        if game.draw:
            description = f"{game.players[0]} vs {game.players[1]} (draw)\n\n{game.format_board()}"
        else:
            description = f"{game.winner} :trophy: vs {game.loser}\n\n{game.format_board()}"

        embed = discord.Embed(
            title=f"Match #{game_id} Game Board",
            description=description,
        )
        await ctx.send(embed=embed)


async def setup(bot: Bot) -> None:
    """Load the TicTacToe cog."""
    await bot.add_cog(TicTacToe())
