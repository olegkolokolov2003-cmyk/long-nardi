
import random

WHITE = "white"
BLACK = "black"

CHECKERS_PER_PLAYER = 15
POINTS_COUNT = 24

# Нумерация пунктов: от 1 до 24.
# Белые начинают с пункта 12.
# Чёрные начинают с пункта 24.
HEADS = {
    WHITE: 12,
    BLACK: 24,
}


def new_game():
    board = [
        {WHITE: 0, BLACK: 0}
        for _ in range(POINTS_COUNT)
    ]

    board[HEADS[WHITE] - 1][WHITE] = 15
    board[HEADS[BLACK] - 1][BLACK] = 15

    return {
        "board": board,
        "turn": None,
        "dice": [],
        "used_dice": [],
        "head_moves": 0,
        "status": "opening",
        "winner": None,
    }


def roll_die():
    return random.SystemRandom().randint(1, 6)


def get_opponent(player):
    if player == WHITE:
        return BLACK
    if player == BLACK:
        return WHITE
    raise ValueError("Неизвестный игрок")


def opening_roll():
    white = roll_die()
    black = roll_die()

    while white == black:
        white = roll_die()
        black = roll_die()

    first_player = WHITE if white > black else BLACK

    return {
        "white": white,
        "black": black,
        "first_player": first_player,
        "dice": [white, black],
    }


def roll_dice():
    first = roll_die()
    second = roll_die()

    if first == second:
        return [first, first, first, first]

    return [first, second]


def start_game():
    game = new_game()
    opening = opening_roll()

    game["turn"] = opening["first_player"]
    game["dice"] = opening["dice"].copy()
    game["status"] = "playing"

    return game, opening


def get_destination(player, start_point, dice_value):
    if not 1 <= start_point <= 24:
        raise ValueError("Неверный пункт")

    if not 1 <= dice_value <= 6:
        raise ValueError("Неверный кубик")

    if player == WHITE:
        destination = (start_point - 1 + dice_value) % 24
    elif player == BLACK:
        destination = (start_point - 1 + dice_value) % 24
    else:
        raise ValueError("Неизвестный игрок")

    return destination + 1


def can_move(game, player, start_point, dice_value):
    if game["status"] != "playing":
        return False

    if game["turn"] != player:
        return False

    if not 1 <= start_point <= 24:
        return False

    if dice_value not in game["dice"]:
        return False

    start = start_point - 1

    if game["board"][start][player] <= 0:
        return False

    if start_point == HEADS[player]:
        if game["head_moves"] >= 1:
            return False

    destination = get_destination(
        player,
        start_point,
        dice_value
    ) - 1

    opponent = get_opponent(player)

    if game["board"][destination][opponent] > 0:
        return False

    return True


def move_checker(game, player, start_point, dice_value):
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
    game["used_dice"].append(dice_value)

    if start_point == HEADS[player]:
        game["head_moves"] += 1

    return game


def change_turn(game):
    game["turn"] = get_opponent(game["turn"])
    game["dice"] = []
    game["used_dice"] = []
    game["head_moves"] = 0

    return game


def begin_turn(game):
    game["dice"] = roll_dice()
    game["used_dice"] = []
    game["head_moves"] = 0

    return game
