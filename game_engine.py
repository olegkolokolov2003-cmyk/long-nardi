
import random
from copy import deepcopy

WHITE = "white"
BLACK = "black"

PLAYERS = (WHITE, BLACK)
CHECKERS_PER_PLAYER = 15
POINTS_COUNT = 24

HEADS = {
    WHITE: 12,
    BLACK: 24,
}


def get_opponent(player):
    if player == WHITE:
        return BLACK
    if player == BLACK:
        return WHITE
    raise ValueError("Неизвестный игрок")


def roll_die():
    return random.SystemRandom().randint(1, 6)


def roll_dice():
    first = roll_die()
    second = roll_die()

    if first == second:
        return [first] * 4

    return [first, second]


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


def new_game():
    board = [
        {WHITE: 0, BLACK: 0}
        for _ in range(POINTS_COUNT)
    ]

    board[HEADS[WHITE] - 1][WHITE] = CHECKERS_PER_PLAYER
    board[HEADS[BLACK] - 1][BLACK] = CHECKERS_PER_PLAYER

    return {
        "board": board,
        "off": {
            WHITE: 0,
            BLACK: 0,
        },
        "turn": None,
        "dice": [],
        "used_dice": [],
        "head_moves": 0,
        "turn_number": {
            WHITE: 0,
            BLACK: 0,
        },
        "status": "opening",
        "winner": None,
        "opening": None,
    }


def start_game():
    game = new_game()
    opening = opening_roll()

    game["turn"] = opening["first_player"]
    game["dice"] = opening["dice"].copy()
    game["status"] = "playing"
    game["opening"] = opening

    return game, opening


def get_destination(player, start_point, dice_value):
    if player not in PLAYERS:
        raise ValueError("Неизвестный игрок")

    if not 1 <= start_point <= POINTS_COUNT:
        raise ValueError("Неверный пункт")

    if not 1 <= dice_value <= 6:
        raise ValueError("Неверное значение кубика")

    return ((start_point - 1 - dice_value) % POINTS_COUNT) + 1


def get_progress(player, point):
    """
    Расстояние от головы игрока по направлению движения.
    """
    return (HEADS[player] - point) % POINTS_COUNT


def is_in_home(player, point):
    return get_progress(player, point) >= 18


def all_in_home(game, player):
    for point in range(1, POINTS_COUNT + 1):
        count = game["board"][point - 1][player]

        if count and not is_in_home(player, point):
            return False

    return True


def can_bear_off(game, player, start_point, dice_value):
    if not all_in_home(game, player):
        return False

    if not is_in_home(player, start_point):
        return False

    progress = get_progress(player, start_point)
    distance = POINTS_COUNT - progress

    if dice_value < distance:
        return False

    if dice_value == distance:
        return True

    # При перебросе нельзя снимать шашку,
    # если есть шашка дальше от выхода.
    for point in range(1, POINTS_COUNT + 1):
        count = game["board"][point - 1][player]

        if not count:
            continue

        other_progress = get_progress(player, point)

        if other_progress < progress:
            return False

    return True


def get_head_limit(game, player):
    """
    На первом обычном ходу игрока при дубле 3-3,
    4-4 или 6-6 допускается снять с головы две шашки.
    В остальных случаях — одну.
    """
    if game["turn_number"][player] != 0:
        return 1

    dice = game["dice"]

    if len(dice) == 4 and dice[0] in (3, 4, 6):
        return 2

    return 1


def can_move(game, player, start_point, dice_value):
    if game["status"] != "playing":
        return False

    if player != game["turn"]:
        return False

    if player not in PLAYERS:
        return False

    if not 1 <= start_point <= POINTS_COUNT:
        return False

    if dice_value not in game["dice"]:
        return False

    if game["board"][start_point - 1][player] <= 0:
        return False

    if start_point == HEADS[player]:
        if game["head_moves"] >= get_head_limit(game, player):
            return False

    if all_in_home(game, player):
        if can_bear_off(game, player, start_point, dice_value):
            return True

    destination = get_destination(
        player,
        start_point,
        dice_value,
    )

    opponent = get_opponent(player)

    # В длинных нардах нельзя выбивать шашки.
    # Пункт с шашками соперника закрыт.
    if game["board"][destination - 1][opponent] > 0:
        return False

    return True


def move_checker(game, player, start_point, dice_value):
    if not can_move(game, player, start_point, dice_value):
        raise ValueError("Недопустимый ход")

    result = deepcopy(game)

    result["board"][start_point - 1][player] -= 1

    if start_point == HEADS[player]:
        result["head_moves"] += 1

    if (
        all_in_home(game, player)
        and can_bear_off(game, player, start_point, dice_value)
    ):
        result["off"][player] += 1

    else:
        destination = get_destination(
            player,
            start_point,
            dice_value,
        )

        result["board"][destination - 1][player] += 1

    result["dice"].remove(dice_value)
    result["used_dice"].append(dice_value)

    if result["off"][player] == CHECKERS_PER_PLAYER:
        result["status"] = "finished"
        result["winner"] = player

    return result


def get_legal_moves(game, player):
    """
    Возвращает все допустимые одиночные ходы.
    """
    moves = []

    for point in range(1, POINTS_COUNT + 1):
        for die in sorted(set(game["dice"])):
            if can_move(game, player, point, die):
                moves.append({
                    "from": point,
                    "die": die,
                })

    return moves


def get_legal_turns(game, player):
    """
    Генерирует последовательности ходов с учётом:
    - максимально возможного количества использованных костей;
    - четырёх ходов при дубле;
    - обязательного использования большей кости,
      если из двух костей можно использовать только одну.
    """
    if game["status"] != "playing" or game["turn"] != player:
        return []

    sequences = []

    def search(state, sequence):
        moves = get_legal_moves(state, player)

        if not moves:
            sequences.append(sequence)
            return

        for move in moves:
            next_state = move_checker(
                state,
                player,
                move["from"],
                move["die"],
            )

            search(
                next_state,
                sequence + [move],
            )

    search(deepcopy(game), [])

    max_length = max(
        (len(sequence) for sequence in sequences),
        default=0,
    )

    sequences = [
        sequence
        for sequence in sequences
        if len(sequence) == max_length
    ]

    # Если можно использовать только одну из двух разных костей,
    # необходимо использовать большую.
    if max_length == 1 and len(game["dice"]) == 2:
        higher_die = max(game["dice"])

        if any(
            sequence[0]["die"] == higher_die
            for sequence in sequences
        ):
            sequences = [
                sequence
                for sequence in sequences
                if sequence[0]["die"] == higher_die
            ]

    return sequences


def begin_turn(game, player=None):
    if game["status"] != "playing":
        raise ValueError("Партия не активна")

    player = player or game["turn"]

    if player not in PLAYERS:
        raise ValueError("Неизвестный игрок")

    result = deepcopy(game)

    result["turn"] = player
    result["dice"] = roll_dice()
    result["used_dice"] = []
    result["head_moves"] = 0

    return result



def change_turn(game):
    if game["status"] != "playing":
        raise ValueError("Партия не активна")

    current_player = game["turn"]

    legal_turns = get_legal_turns(game, current_player)

    # Если остались доступные ходы, завершать ход нельзя.
    if any(len(sequence) > 0 for sequence in legal_turns):
        raise ValueError("Сначала выполни все доступные ходы")

    result = deepcopy(game)
    next_player = get_opponent(current_player)

    result["turn_number"][current_player] += 1
    result["turn"] = next_player
    result["dice"] = []
    result["used_dice"] = []
    result["head_moves"] = 0

    return result

