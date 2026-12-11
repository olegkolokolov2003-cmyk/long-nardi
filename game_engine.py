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
    def get_destination(player, start_point, dice_value):
    """
    Возвращает пункт назначения.
    start_point — номер пункта от 1 до 24.
    """

    if not 1 <= start_point <= 24:
        raise ValueError("Неверный номер пункта")

    if not 1 <= dice_value <= 6:
        raise ValueError("Неверное значение кубика")

    if player == WHITE:
        destination = (start_point - 1 - dice_value) % 24

    elif player == BLACK:
        destination = (start_point - 1 + dice_value) % 24

    else:
        raise ValueError("Неизвестный игрок")

    return destination + 1


def can_move(game, player, start_point, dice_value):
    """Проверяет базовую возможность перемещения шашки."""

    if player not in (WHITE, BLACK):
        return False

    if not 1 <= start_point <= 24:
        return False

    if dice_value not in game["dice"]:
        return False

    board = game["board"]
    start = start_point - 1
    opponent = get_opponent(player)

    if board[start][player] <= 0:
        return False

    destination = get_destination(
        player,
        start_point,
        dice_value
    ) - 1

    # Нельзя ставить шашку на пункт соперника.
    if board[destination][opponent] > 0:
        return False

    return True


def move_checker(game, player, start_point, dice_value):
    """Выполняет базовый ход шашки."""

    if game["turn"] != player:
        raise ValueError("Сейчас не ваш ход")

    if not can_move(game, player, start_point, dice_value):
        raise ValueError("Недопустимый ход")

    start = start_point - 1

    destination = get_destination(
        player,
        start_point,
        dice_value
    ) - 1

    game["board"][start][player] -= 1
    game["board"][destination][player] += 1

    game["dice"].remove(dice_value)

    return game


def change_turn(game):
    """Передаёт ход другому игроку."""

    game["turn"] = get_opponent(game["turn"])
    game["dice"] = []
    game["used_dice"] = []

    return game
