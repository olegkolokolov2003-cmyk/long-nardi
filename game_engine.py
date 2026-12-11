import random

WHITE = "white"
BLACK = "black"

CHECKERS_PER_PLAYER = 15
POINTS_COUNT = 24


def new_game():
    """
    Создаёт начальную позицию длинных нард.
    Белые начинают на пункте 1.
    Чёрные начинают на пункте 13.
    """

    board = [
        {WHITE: 0, BLACK: 0}
        for _ in range(POINTS_COUNT)
    ]

    board[0][WHITE] = CHECKERS_PER_PLAYER
    board[12][BLACK] = CHECKERS_PER_PLAYER

    return {
        "board": board,
        "turn": None,
        "dice": [],
        "used_dice": [],
        "status": "opening",
        "winner": None,
    }


def roll_die():
    """Бросок одного шестигранного кубика."""
    return random.SystemRandom().randint(1, 6)


def opening_roll():
    """
    Начальный бросок.
    Игрок с большим результатом ходит первым.
    При равенстве бросок повторяется.
    """

    white = roll_die()
    black = roll_die()

    while white == black:
        white = roll_die()
        black = roll_die()

    if white > black:
        first_player = WHITE
    else:
        first_player = BLACK

    return {
        "white": white,
        "black": black,
        "first_player": first_player,
        "dice": [white, black],
    }


def roll_dice():
    """Обычный бросок двух кубиков."""

    first = roll_die()
    second = roll_die()

    if first == second:
        dice = [first, first, first, first]
    else:
        dice = [first, second]

    return dice


def get_opponent(player):
    if player == WHITE:
        return BLACK

    if player == BLACK:
        return WHITE

    raise ValueError("Неизвестный игрок")


def get_initial_position():
    """Возвращает читаемое описание начальной позиции."""

    return {
        "white": {
            "head": 1,
            "checkers": 15,
        },
        "black": {
            "head": 13,
            "checkers": 15,
        },
    }
