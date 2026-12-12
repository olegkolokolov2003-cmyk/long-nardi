
import random
from copy import deepcopy

WHITE = "white"
BLACK = "black"

PLAYERS = (WHITE, BLACK)
CHECKERS_PER_PLAYER = 15
POINTS_COUNT = 24

HEADS = {
    WHITE: 24,
    BLACK: 12,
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
        "rules_version": 2,
    }


def start_game():
    game = new_game()
    opening = opening_roll()

    game["turn"] = opening["first_player"]
    # The one-die opening roll only chooses who starts.
    # The first player then rolls a fresh pair for the actual turn.
    game["dice"] = roll_dice()
    game["status"] = "playing"
    game["opening"] = opening

    return game, opening


def get_destination(player, start_point, dice_value):
    if player not in PLAYERS:
        raise ValueError("Неизвестный игрок")

    if type(start_point) is not int:
        raise ValueError("Неверный пункт")

    if not 1 <= start_point <= POINTS_COUNT:
        raise ValueError("Неверный пункт")

    if type(dice_value) is not int:
        raise ValueError("Неверное значение кубика")

    if not 1 <= dice_value <= 6:
        raise ValueError("Неверное значение кубика")

    return ((start_point - 1 - dice_value) % POINTS_COUNT) + 1


def get_progress(player, point):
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
    if player not in PLAYERS:
        return False

    if type(start_point) is not int:
        return False

    if type(dice_value) is not int:
        return False

    if not 1 <= start_point <= POINTS_COUNT:
        return False

    if not 1 <= dice_value <= 6:
        return False

    if game["board"][start_point - 1][player] <= 0:
        return False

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

    # Большей костью можно снять шашку только
    # с самого дальнего от выхода занятого пункта.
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
    На первом личном ходу каждого игрока при дубле 3-3,
    4-4 или 6-6 разрешено вывести с головы до двух шашек.
    """

    if game["turn_number"][player] != 0:
        return 1

    # Include dice already used this turn. Otherwise the first move
    # shrinks a double from four dice to three and incorrectly removes
    # the two-checker opening exception before the second checker moves.
    dice = list(game["dice"]) + list(game.get("used_dice", []))
    if len(dice) == 4 and len(set(dice)) == 1:
        if dice[0] in (3, 4, 6):
            return 2

    return 1


def would_lock_all_opponent_checkers(board, player, off):
    opponent = get_opponent(player)

    opponent_on_board = sum(
        point[opponent] for point in board
    )

    if opponent_on_board != CHECKERS_PER_PLAYER:
        return False

    if off.get(opponent, 0) != 0:
        return False

    # Проверяем все возможные блоки из шести пунктов.
    for first in range(1, POINTS_COUNT + 1):
        block = [
            ((first - offset - 1) % POINTS_COUNT) + 1
            for offset in range(6)
        ]

        if not all(
            board[point - 1][player] > 0
            for point in block
        ):
            continue

        # Преобразуем пункты в систему движения соперника.
        progress_values = [
            get_progress(opponent, point)
            for point in block
        ]

        start_progress = progress_values[0]

        expected_progress = [
            (start_progress + offset) % POINTS_COUNT
            for offset in range(6)
        ]

        if progress_values != expected_progress:
            continue

        opponent_progress = [
            get_progress(opponent, point)
            for point in range(1, POINTS_COUNT + 1)
            for _ in range(board[point - 1][opponent])
        ]

        # Все шашки соперника должны находиться
        # перед началом блока по направлению движения.
        if opponent_progress and all(
            value < start_progress
            for value in opponent_progress
        ):
            return True

    return False


def can_move(game, player, start_point, dice_value):
    if game["status"] != "playing":
        return False

    if player not in PLAYERS:
        return False

    if player != game["turn"]:
        return False

    if type(start_point) is not int:
        return False

    if type(dice_value) is not int:
        return False

    if not 1 <= start_point <= POINTS_COUNT:
        return False

    if not 1 <= dice_value <= 6:
        return False

    if dice_value not in game["dice"]:
        return False

    if game["board"][start_point - 1][player] <= 0:
        return False

    # Ограничение движения с головы.
    if start_point == HEADS[player]:
        if game["head_moves"] >= get_head_limit(game, player):
            return False

    checker_is_home = is_in_home(player, start_point)
    all_checkers_home = all_in_home(game, player)

    if checker_is_home:
        # Шашка, уже пришедшая домой, никогда не должна
        # возвращаться на внешний круг, даже если остальные
        # шашки игрока ещё находятся в пути.
        distance_to_exit = (
            POINTS_COUNT
            - get_progress(player, start_point)
        )

        if dice_value >= distance_to_exit:
            if all_checkers_home and can_bear_off(
                game,
                player,
                start_point,
                dice_value
            ):
                return True

            # До сбора всех 15 шашек снятие запрещено;
            # после сбора нельзя перескакивать выход и
            # возвращаться на доску.
            return False

    destination = get_destination(
        player,
        start_point,
        dice_value
    )

    opponent = get_opponent(player)

    # В длинных нардах нельзя выбивать шашки.
    if game["board"][destination - 1][opponent] > 0:
        return False

    # Проверяем промежуточную позицию после перемещения.
    board = deepcopy(game["board"])

    board[start_point - 1][player] -= 1
    board[destination - 1][player] += 1

    if would_lock_all_opponent_checkers(
        board,
        player,
        game.get("off", {})
    ):
        return False

    return True


def move_checker(game, player, start_point, dice_value):
    if not can_move(
        game,
        player,
        start_point,
        dice_value
    ):
        raise ValueError("Недопустимый ход")

    result = deepcopy(game)

    result["board"][start_point - 1][player] -= 1

    if start_point == HEADS[player]:
        result["head_moves"] += 1

    if (
        all_in_home(game, player)
        and can_bear_off(
            game,
            player,
            start_point,
            dice_value
        )
    ):
        result["off"][player] += 1

    else:
        destination = get_destination(
            player,
            start_point,
            dice_value
        )

        result["board"][destination - 1][player] += 1

    result["dice"].remove(dice_value)
    result["used_dice"].append(dice_value)

    if result["off"][player] == CHECKERS_PER_PLAYER:
        result["status"] = "finished"
        result["winner"] = player
        # После победы оставшиеся кости больше не могут быть использованы.
        result["dice"] = []

    return result


def get_legal_moves(game, player):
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
    Генерирует все допустимые последовательности ходов.

    Учитывает:
    - максимально возможное количество использованных костей;
    - четыре хода при дубле;
    - обязательное использование большей кости,
      если из двух можно использовать только одну.
    """

    if (
        player not in PLAYERS
        or game["status"] != "playing"
        or game["turn"] != player
    ):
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
                move["die"]
            )

            search(
                next_state,
                sequence + [move]
            )

    search(deepcopy(game), [])

    max_length = max(
        (len(sequence) for sequence in sequences),
        default=0
    )

    sequences = [
        sequence
        for sequence in sequences
        if len(sequence) == max_length
    ]

    # Если можно использовать только одну из двух
    # разных костей, используется большая.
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

    current_player = game["turn"]

    if current_player not in PLAYERS:
        raise ValueError("Не определён игрок")

    if player is not None and player != current_player:
        raise ValueError("Сейчас ход другого игрока")

    # Нельзя повторно бросать кости до завершения хода.
    if game["dice"] or game["used_dice"]:
        raise ValueError("Предыдущий ход ещё не завершён")

    result = deepcopy(game)

    result["dice"] = roll_dice()
    result["used_dice"] = []
    result["head_moves"] = 0

    return result


def change_turn(game):
    if game["status"] != "playing":
        raise ValueError("Партия не активна")

    current_player = game["turn"]

    if current_player not in PLAYERS:
        raise ValueError("Не определён игрок")

    # Нельзя передать ход, не бросив кости.
    if not game["dice"] and not game["used_dice"]:
        raise ValueError("Сначала брось кости")

    legal_turns = get_legal_turns(
        game,
        current_player
    )

    if any(len(sequence) > 0 for sequence in legal_turns):
        raise ValueError(
            "Сначала выполни все доступные ходы"
        )

    result = deepcopy(game)

    next_player = get_opponent(current_player)

    result["turn_number"][current_player] += 1
    result["turn"] = next_player
    result["dice"] = []
    result["used_dice"] = []
    result["head_moves"] = 0

    return result
