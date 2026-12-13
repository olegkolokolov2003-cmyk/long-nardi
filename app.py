
import os
import re
import secrets
import logging
import threading
from io import BytesIO
from urllib.request import Request as URLRequest, urlopen
from copy import deepcopy

from flask import Flask, render_template, request, send_file
from flask_socketio import SocketIO, emit

import game_engine as engine
import storage


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("long_nardi")


SECRET_KEY = os.environ.get("SECRET_KEY")

if not SECRET_KEY or len(SECRET_KEY) < 32:
    raise RuntimeError(
        "SECRET_KEY не настроен или слишком короткий. "
        "Добавь секрет длиной не менее 32 символов."
    )


app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY

socketio = SocketIO(
    app,
    cors_allowed_origins=None,
    async_mode="threading"
)

@app.after_request
def prevent_stale_html_cache(response):
    # Always fetch the current game shell so mobile browsers cannot keep
    # serving an older board layout after a deployment.
    if response.mimetype == "text/html" or request.path == "/health":
        response.headers["Cache-Control"] = (
            "no-store, no-cache, must-revalidate, max-age=0"
        )
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response



storage.initialize_database()

rooms = storage.load_rooms()
sid_to_room = {}
rooms_lock = threading.RLock()
bot_turns_pending = set()
BOT_SID = "LONG_NARDI_BOT"

WHITE = engine.WHITE
BLACK = engine.BLACK

ROOM_CODE_PATTERN = re.compile(r"^[A-F0-9]{8}$")
BUILD_ID = "20261214-material-finish-16"


def send_error(message):
    emit("game_error", {"message": message})


def get_player(room, sid):
    for color, player_sid in room["players"].items():
        if player_sid == sid:
            return color

    return None


def get_room_code(payload):
    if isinstance(payload, dict):
        value = payload.get("room_id") or payload.get("code") or ""
    else:
        value = payload or ""

    code = str(value).strip().upper()

    if not ROOM_CODE_PATTERN.fullmatch(code):
        return ""

    return code


def parse_integer(value):
    if isinstance(value, bool):
        return None

    if isinstance(value, int):
        return value

    if isinstance(value, str):
        value = value.strip()

        if value.isdecimal():
            return int(value)

    return None


def both_players_connected(room):
    if room.get("bot"):
        return bool(room["players"].get(WHITE)) and room["players"].get(BLACK) == BOT_SID
    return all(room["players"].get(color) for color in (WHITE, BLACK))


def normalize_move(move):
    if isinstance(move, dict):
        start = move.get(
            "from",
            move.get("start", move.get("start_point"))
        )

        die = move.get(
            "die",
            move.get("dice", move.get("dice_value"))
        )

    elif isinstance(move, (list, tuple)) and len(move) >= 2:
        start, die = move[0], move[1]

    else:
        return None

    start = parse_integer(start)
    die = parse_integer(die)

    if start is None or die is None:
        return None

    return {
        "from": start,
        "die": die
    }


def get_allowed_first_moves(game, player):
    """
    Возвращает только разрешённые первые ходы
    из максимально допустимых последовательностей.

    Дополнительно передаёт клиенту рассчитанный сервером
    пункт назначения и признак снятия шашки.
    """

    if game.get("status") != "playing":
        return []

    if game.get("turn") != player:
        return []

    sequences = engine.get_legal_turns(game, player)

    result = []
    seen = set()

    for sequence in sequences:
        if not sequence:
            continue

        move = normalize_move(sequence[0])

        if not move:
            continue

        key = (move["from"], move["die"])

        if key in seen:
            continue

        seen.add(key)

        bear_off = engine.can_bear_off(
            game,
            player,
            move["from"],
            move["die"]
        )

        destination = (
            None
            if bear_off
            else engine.get_destination(
                player,
                move["from"],
                move["die"]
            )
        )

        result.append({
            "from": move["from"],
            "die": move["die"],
            "to": destination,
            "bear_off": bear_off
        })

    return result


def get_allowed_turn_routes(game, player):
    """
    Возвращает допустимые непрерывные маршруты одной шашки.
    Каждый шаг всё равно проверяется движком отдельно, поэтому
    маршрут на сумму костей никогда не перепрыгивает закрытый пункт.
    """
    routes = {}
    for sequence in engine.get_legal_turns(game, player):
        if not sequence:
            continue

        simulated = deepcopy(game)
        start_point = sequence[0]["from"]
        current_point = start_point
        route_moves = []

        for raw_move in sequence:
            if raw_move["from"] != current_point:
                break

            die = raw_move["die"]
            bear_off = engine.can_bear_off(
                simulated, player, current_point, die
            )
            destination = (
                None if bear_off
                else engine.get_destination(player, current_point, die)
            )
            route_moves.append({
                "from": current_point,
                "die": die,
                "to": destination,
                "bear_off": bear_off
            })

            key = (
                start_point,
                destination,
                bear_off,
                tuple(move["die"] for move in route_moves)
            )
            routes[key] = {
                "from": start_point,
                "to": destination,
                "bear_off": bear_off,
                "dice": [move["die"] for move in route_moves],
                "moves": deepcopy(route_moves)
            }

            simulated = engine.move_checker(
                simulated, player, current_point, die
            )
            if bear_off:
                break
            current_point = destination

    return sorted(
        routes.values(),
        key=lambda route: (
            route["from"],
            route["to"] or 0,
            tuple(route["dice"])
        )
    )


def public_game_state(game):
    return {
        "board": deepcopy(game["board"]),
        "off": deepcopy(game["off"]),
        "turn": game.get("turn"),
        "dice": list(game.get("dice", [])),
        "used_dice": list(game.get("used_dice", [])),
        "status": game.get("status"),
        "winner": game.get("winner"),
        "head_moves": game.get("head_moves", 0),
        "turn_number": deepcopy(game.get("turn_number", {})),
        "opening": deepcopy(game.get("opening"))
    }


def broadcast_state(room_id):
    room = rooms.get(room_id)

    if not room:
        return

    game = room["game"]

    for color, sid in room["players"].items():
        if not sid or sid == BOT_SID:
            continue

        state = public_game_state(game)
        state["legal_moves"] = get_allowed_first_moves(
            game,
            color
        )
        legal_routes = get_allowed_turn_routes(
            game,
            color
        )

        socketio.emit(
            "game_state",
            {
                "room_id": room_id,
                "legal_routes": legal_routes,
                "player": color,
                "players": {
                    WHITE: bool(room["players"][WHITE]),
                    BLACK: bool(room["players"][BLACK])
                },
                "bot": bool(room.get("bot")),
                "game": state
            },
            to=sid
        )


def save_room_safely(room_id, room):
    try:
        result = storage.save_room(room_id, room)

        if result is False:
            logger.error(
                "База данных отклонила сохранение комнаты %s",
                room_id
            )
            return False

        return True

    except Exception:
        logger.exception(
            "Не удалось сохранить комнату %s",
            room_id
        )
        return False


def create_room():
    room_id = secrets.token_hex(4).upper()

    while room_id in rooms:
        room_id = secrets.token_hex(4).upper()

    game = engine.new_game()
    game["status"] = "waiting"

    room = {
        "players": {
            WHITE: None,
            BLACK: None
        },
        "player_tokens": {
            WHITE: secrets.token_urlsafe(32),
            BLACK: secrets.token_urlsafe(32)
        },
        "game": game
    }

    rooms[room_id] = room

    if not save_room_safely(room_id, room):
        rooms.pop(room_id, None)
        return None

    return room_id


def remove_player_from_current_room(sid):
    old_room_id = sid_to_room.pop(sid, None)

    if not old_room_id:
        return

    room = rooms.get(old_room_id)

    if not room:
        return

    color = get_player(room, sid)

    # Старое соединение могло быть заменено новым.
    if not color:
        return

    room["players"][color] = None

    for other_sid in room["players"].values():
        if other_sid:
            socketio.emit(
                "opponent_disconnected",
                {"message": "Соперник отключился"},
                to=other_sid
            )

    # Комната остаётся в базе для возвращения игроков.
    broadcast_state(old_room_id)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/invite/<room_id>")
def invite(room_id):
    room_id = str(room_id).strip().upper()

    if not ROOM_CODE_PATTERN.fullmatch(room_id):
        return "Неверный код приглашения", 404

    return render_template(
        "index.html",
        invite_room=room_id
    )


_BOARD_IMAGE_URL = (
    "https://www.farrar-tanner.com/media/catalog/product/b/g/"
    "bgg1-inlaid-ebony-burl-backgammon-tournament8.jpg"
    "?height=700&image-type=image&store=default_us&width=700"
)
_board_image_bytes = None
_board_image_lock = threading.Lock()


@app.route("/board-art.jpg")
def board_art():
    global _board_image_bytes

    if _board_image_bytes is None:
        with _board_image_lock:
            if _board_image_bytes is None:
                try:
                    upstream_request = URLRequest(
                        _BOARD_IMAGE_URL,
                        headers={"User-Agent": "LONG-NARDI/1.0"}
                    )
                    with urlopen(upstream_request, timeout=12) as upstream:
                        image_bytes = upstream.read(5 * 1024 * 1024 + 1)
                        content_type = upstream.headers.get_content_type()

                    if content_type != "image/jpeg" or len(image_bytes) > 5 * 1024 * 1024:
                        raise ValueError("Некорректный ответ с фотографией доски.")

                    _board_image_bytes = image_bytes

                except Exception:
                    logger.exception("Не удалось получить фотографию игровой доски.")
                    return {"error": "Изображение доски временно недоступно."}, 502

    return send_file(
        BytesIO(_board_image_bytes),
        mimetype="image/jpeg",
        max_age=86400
    )


@app.route("/health")
def health():
    try:
        database_available = storage.check_database()

    except Exception:
        logger.exception(
            "Ошибка проверки доступности базы данных"
        )
        database_available = False

    if not database_available:
        return {
            "status": "error",
            "database": "unavailable",
            "build": BUILD_ID
        }, 503

    return {
        "status": "ok",
        "database": "ok",
        "build": BUILD_ID
    }, 200


@socketio.on("connect")
def on_connect():
    return True


@socketio.on("create_game")
def on_create_game(data=None):
    with rooms_lock:
        sid = request.sid

        if sid in sid_to_room:
            send_error("Ты уже находишься в комнате.")
            return

        room_id = create_room()

        if not room_id:
            send_error(
                "Не удалось создать комнату. "
                "Попробуй ещё раз немного позже."
            )
            return

        room = rooms[room_id]

        room["players"][WHITE] = sid
        sid_to_room[sid] = room_id

        player_token = room["player_tokens"][WHITE]

        invite_url = (
            request.host_url.rstrip("/")
            + "/invite/"
            + room_id
        )

        emit(
            "game_created",
            {
                "room_id": room_id,
                "player": WHITE,
                "player_token": player_token,
                "invite_url": invite_url
            }
        )

        broadcast_state(room_id)


@socketio.on("create_bot_game")
def on_create_bot_game(data=None):
    with rooms_lock:
        sid = request.sid
        if sid in sid_to_room:
            send_error("Ты уже находишься в комнате.")
            return

        room_id = secrets.token_hex(4).upper()
        while room_id in rooms:
            room_id = secrets.token_hex(4).upper()

        try:
            game, opening = engine.start_game()
            room = {
                "players": {WHITE: sid, BLACK: BOT_SID},
                "player_tokens": {
                    WHITE: secrets.token_urlsafe(32),
                    BLACK: secrets.token_urlsafe(32)
                },
                "game": game,
                "bot": True
            }
            rooms[room_id] = room
            if not save_room_safely(room_id, room):
                rooms.pop(room_id, None)
                send_error("Не удалось создать игру с ботом. Попробуй ещё раз.")
                return

            sid_to_room[sid] = room_id
            emit("game_created", {
                "room_id": room_id,
                "player": WHITE,
                "player_token": room["player_tokens"][WHITE],
                "bot": True
            })
            broadcast_state(room_id)
            if game["turn"] == BLACK:
                schedule_bot_turn(room_id)
        except (ValueError, KeyError):
            rooms.pop(room_id, None)
            logger.exception("Не удалось создать игру с ботом")
            send_error("Не удалось начать игру с ботом.")


def evaluate_bot_position(game, player=BLACK):
    """Оценивает позицию: снятые шашки, пункты, связные блоки и дом."""
    board = game["board"]
    score = game["off"][player] * 1000

    progress_counts = [0] * engine.POINTS_COUNT
    for point_number, point in enumerate(board, start=1):
        count = point[player]
        if not count:
            continue

        progress = engine.get_progress(player, point_number)
        progress_counts[progress] = count
        score += count * progress * 2

        if engine.is_in_home(player, point_number):
            score += count * 12

        # Даже одна шашка занимает пункт и мешает сопернику
        # остановиться на нём; в длинных нардах это не «битая» шашка.
        score += 8
        if count >= 2:
            score += 20 + min(count - 2, 4) * 2

        if point_number == engine.HEADS[player]:
            score -= count * 14

    # Связные занятые пункты помогают строить длинные блоки.
    for progress in range(engine.POINTS_COUNT):
        next_progress = (progress + 1) % engine.POINTS_COUNT
        if progress_counts[progress] >= 2 and progress_counts[next_progress] >= 2:
            score += 9

    return score


def choose_bot_turn(game):
    player = BLACK
    sequences = engine.get_legal_turns(game, player)
    if not sequences:
        return []

    scored = []
    best_score = None
    for sequence in sequences:
        candidate = game
        for move in sequence:
            candidate = engine.move_checker(candidate, player, move["from"], move["die"])
        score = evaluate_bot_position(candidate, player)
        if best_score is None or score > best_score:
            best_score = score
            scored = [sequence]
        elif score == best_score:
            scored.append(sequence)

    return scored[secrets.randbelow(len(scored))]


def schedule_bot_turn(room_id):
    if room_id in bot_turns_pending:
        return
    bot_turns_pending.add(room_id)
    socketio.start_background_task(run_bot_turn, room_id)


def run_bot_turn(room_id):
    try:
        socketio.sleep(1.0)

        # First publish the bot's dice. The player should see the bot begin
        # its turn instead of receiving one unexplained final position.
        with rooms_lock:
            room = rooms.get(room_id)
            if (not room or not room.get("bot") or not both_players_connected(room)
                    or room["game"].get("status") != "playing"
                    or room["game"].get("turn") != BLACK):
                return

            previous_game = deepcopy(room["game"])
            try:
                game = room["game"]
                if not game["dice"] and not game["used_dice"]:
                    game = engine.begin_turn(game, BLACK)
                room["game"] = game
                if not save_room_safely(room_id, room):
                    room["game"] = previous_game
                    socketio.emit("game_error", {
                        "message": "Не удалось сохранить бросок бота. Попробуй обновить игру."
                    }, to=room["players"].get(WHITE))
                    return
                broadcast_state(room_id)
            except (ValueError, KeyError, IndexError):
                room["game"] = previous_game
                logger.exception("Ошибка броска бота в комнате %s", room_id)
                socketio.emit("game_error", {
                    "message": "Не удалось выполнить бросок бота."
                }, to=room["players"].get(WHITE))
                return

        socketio.sleep(1.5)

        with rooms_lock:
            room = rooms.get(room_id)
            if (not room or not room.get("bot") or not both_players_connected(room)
                    or room["game"].get("status") != "playing"
                    or room["game"].get("turn") != BLACK):
                return
            sequence = choose_bot_turn(room["game"])

        # Apply and publish every checker movement separately, with a short
        # pause so the board visibly animates the bot's turn.
        for move in sequence:
            socketio.sleep(1.25)
            with rooms_lock:
                room = rooms.get(room_id)
                if (not room or not room.get("bot") or not both_players_connected(room)
                        or room["game"].get("status") != "playing"
                        or room["game"].get("turn") != BLACK):
                    return

                previous_game = deepcopy(room["game"])
                try:
                    game = engine.move_checker(
                        room["game"], BLACK, move["from"], move["die"]
                    )
                    room["game"] = game
                    if not save_room_safely(room_id, room):
                        room["game"] = previous_game
                        socketio.emit("game_error", {
                            "message": "Не удалось сохранить ход бота."
                        }, to=room["players"].get(WHITE))
                        return
                    broadcast_state(room_id)
                    if game["status"] == "finished":
                        return
                except (ValueError, KeyError, IndexError):
                    room["game"] = previous_game
                    logger.exception("Ошибка хода бота в комнате %s", room_id)
                    socketio.emit("game_error", {
                        "message": "Не удалось выполнить ход бота."
                    }, to=room["players"].get(WHITE))
                    return

        # Let the final checker animation finish before switching the turn.
        socketio.sleep(1.0)

        with rooms_lock:
            room = rooms.get(room_id)
            if (not room or not room.get("bot") or not both_players_connected(room)
                    or room["game"].get("status") != "playing"
                    or room["game"].get("turn") != BLACK):
                return

            previous_game = deepcopy(room["game"])
            try:
                game = engine.change_turn(room["game"])
                room["game"] = game
                if not save_room_safely(room_id, room):
                    room["game"] = previous_game
                    socketio.emit("game_error", {
                        "message": "Не удалось завершить ход бота."
                    }, to=room["players"].get(WHITE))
                    return
                broadcast_state(room_id)
            except (ValueError, KeyError, IndexError):
                room["game"] = previous_game
                logger.exception("Ошибка завершения хода бота в комнате %s", room_id)
                socketio.emit("game_error", {
                    "message": "Не удалось завершить ход бота."
                }, to=room["players"].get(WHITE))
    finally:
        bot_turns_pending.discard(room_id)

@socketio.on("join_game")
def on_join_game(data=None):
    with rooms_lock:
        sid = request.sid

        if sid in sid_to_room:
            send_error("Ты уже находишься в комнате.")
            return

        room_id = get_room_code(data)

        if not room_id:
            send_error("Неверный код комнаты.")
            return

        room = rooms.get(room_id)

        if not room:
            send_error("Комната не найдена.")
            return

        if room["game"].get("status") != "waiting":
            send_error(
                "Партия уже началась. "
                "Для возвращения используй личный ключ игрока."
            )
            return

        if room["players"][BLACK] is not None:
            send_error("В этой комнате уже два игрока.")
            return

        previous_room = deepcopy(room)

        try:
            game, opening = engine.start_game()

            room["players"][BLACK] = sid
            room["game"] = game

        except (ValueError, KeyError) as error:
            rooms[room_id] = previous_room
            send_error(str(error))
            return

        if not save_room_safely(room_id, room):
            rooms[room_id] = previous_room
            send_error(
                "Не удалось сохранить начало партии. "
                "Попробуй подключиться ещё раз."
            )
            return

        sid_to_room[sid] = room_id

        player_token = room["player_tokens"][BLACK]

        emit(
            "game_joined",
            {
                "room_id": room_id,
                "player": BLACK,
                "player_token": player_token
            }
        )

        first_sid = room["players"][WHITE]

        if first_sid:
            socketio.emit(
                "game_joined",
                {
                    "room_id": room_id,
                    "player": WHITE
                },
                to=first_sid
            )

        broadcast_state(room_id)


@socketio.on("reconnect_game")
def on_reconnect_game(data=None):
    with rooms_lock:
        sid = request.sid

        if sid in sid_to_room:
            send_error(
                "Это соединение уже находится в комнате."
            )
            return

        if not isinstance(data, dict):
            send_error("Некорректные данные переподключения.")
            return

        room_id = get_room_code(data)
        raw_player_token = data.get("player_token")

        if (
            not room_id
            or not isinstance(raw_player_token, str)
            or not raw_player_token.strip()
            or len(raw_player_token) > 128
        ):
            send_error("Не хватает корректных данных для переподключения.")
            return

        player_token = raw_player_token.strip()

        room = rooms.get(room_id)

        if not room:
            send_error("Комната больше не существует.")
            return

        player = None

        for color in (WHITE, BLACK):
            saved_token = room["player_tokens"].get(color, "")

            if saved_token and secrets.compare_digest(
                player_token,
                saved_token
            ):
                player = color
                break

        if not player:
            send_error("Ключ игрока недействителен.")
            return

        previous_room = deepcopy(room)
        old_sid = room["players"].get(player)

        room["players"][player] = sid
        if room.get("bot"):
            room["players"][BLACK] = BOT_SID

        if not save_room_safely(room_id, room):
            rooms[room_id] = previous_room
            send_error(
                "Не удалось восстановить соединение. "
                "Попробуй ещё раз."
            )
            return

        if old_sid and old_sid != sid:
            if sid_to_room.get(old_sid) == room_id:
                sid_to_room.pop(old_sid, None)

            socketio.emit(
                "session_replaced",
                {
                    "message": (
                        "Игрок подключился с другого соединения."
                    )
                },
                to=old_sid
            )

        sid_to_room[sid] = room_id

        emit(
            "game_rejoined",
            {
                "room_id": room_id,
                "player": player,
                "bot": bool(room.get("bot"))
            }
        )

        broadcast_state(room_id)
        if room.get("bot") and room["game"].get("turn") == BLACK and room["game"].get("status") == "playing":
            schedule_bot_turn(room_id)


@socketio.on("roll_dice")
def on_roll_dice(data=None):
    with rooms_lock:
        sid = request.sid
        room_id = sid_to_room.get(sid)
        room = rooms.get(room_id)

        if not room:
            send_error("Комната не найдена.")
            return

        player = get_player(room, sid)

        if not player:
            send_error("Игрок не найден.")
            return

        if not both_players_connected(room):
            send_error("Ожидаем подключения второго игрока.")
            return

        game = room["game"]

        if game.get("status") != "playing":
            send_error("Партия сейчас не активна.")
            return

        if game.get("turn") != player:
            send_error("Сейчас ход соперника.")
            return

        if game.get("dice") or game.get("used_dice"):
            send_error("Сначала заверши текущий ход.")
            return

        previous_game = deepcopy(game)

        try:
            room["game"] = engine.begin_turn(game, player)

        except (ValueError, KeyError) as error:
            send_error(str(error))
            return

        if not save_room_safely(room_id, room):
            room["game"] = previous_game
            send_error(
                "Не удалось сохранить бросок. "
                "Попробуй ещё раз."
            )
            return

        broadcast_state(room_id)


@socketio.on("move_checker")
def on_move_checker(data=None):
    with rooms_lock:
        sid = request.sid
        room_id = sid_to_room.get(sid)
        room = rooms.get(room_id)

        if not room:
            send_error("Комната не найдена.")
            return

        player = get_player(room, sid)

        if not player:
            send_error("Игрок не найден.")
            return

        if not both_players_connected(room):
            send_error("Ожидаем подключения второго игрока.")
            return

        if not isinstance(data, dict):
            send_error("Некорректные данные хода.")
            return

        start = parse_integer(data.get("from"))
        die = parse_integer(data.get("die"))

        if start is None or die is None:
            send_error("Некорректный пункт или значение кости.")
            return

        if not 1 <= start <= engine.POINTS_COUNT:
            send_error("Неверный пункт шашки.")
            return

        if not 1 <= die <= 6:
            send_error("Неверное значение кубика.")
            return

        game = room["game"]

        if game.get("status") != "playing":
            send_error("Партия не активна.")
            return

        if game.get("turn") != player:
            send_error("Сейчас ход соперника.")
            return

        allowed_moves = get_allowed_first_moves(game, player)

        allowed = any(
            move["from"] == start and move["die"] == die
            for move in allowed_moves
        )

        if not allowed:
            send_error("Этот ход сейчас запрещён правилами.")
            return

        previous_game = deepcopy(game)

        try:
            room["game"] = engine.move_checker(
                game,
                player,
                start,
                die
            )

        except (ValueError, KeyError, IndexError) as error:
            send_error(str(error))
            return

        if not save_room_safely(room_id, room):
            room["game"] = previous_game
            send_error(
                "Не удалось сохранить ход. "
                "Попробуй повторить его."
            )
            return

        broadcast_state(room_id)


@socketio.on("move_sequence")
def on_move_sequence(data=None):
    with rooms_lock:
        sid = request.sid
        room_id = sid_to_room.get(sid)
        room = rooms.get(room_id)

        if not room:
            send_error("Комната не найдена.")
            return

        player = get_player(room, sid)
        if not player:
            send_error("Игрок не найден.")
            return

        if not both_players_connected(room):
            send_error("Ожидаем подключения второго игрока.")
            return

        if not isinstance(data, dict) or not isinstance(data.get("moves"), list):
            send_error("Некорректный маршрут шашки.")
            return

        raw_moves = data["moves"]
        if not 1 <= len(raw_moves) <= 4:
            send_error("В маршруте должно быть от одного до четырёх шагов.")
            return

        parsed_moves = []
        for raw_move in raw_moves:
            move = normalize_move(raw_move)
            if not move or not 1 <= move["from"] <= engine.POINTS_COUNT or not 1 <= move["die"] <= 6:
                send_error("Некорректный шаг маршрута.")
                return
            parsed_moves.append(move)

        game = room["game"]
        if game.get("status") != "playing" or game.get("turn") != player:
            send_error("Сейчас нельзя выполнить этот маршрут.")
            return

        legal_sequences = engine.get_legal_turns(game, player)
        if not any(
            sequence[:len(parsed_moves)] == parsed_moves
            for sequence in legal_sequences
        ):
            send_error("Такой маршрут не соответствует правилам или доступным костям.")
            return

        previous_game = deepcopy(game)
        try:
            updated = game
            for move in parsed_moves:
                updated = engine.move_checker(
                    updated, player, move["from"], move["die"]
                )
                if updated.get("status") == "finished":
                    break

            room["game"] = updated
        except (ValueError, KeyError, IndexError) as error:
            room["game"] = previous_game
            send_error(str(error))
            return

        if not save_room_safely(room_id, room):
            room["game"] = previous_game
            send_error("Не удалось сохранить маршрут. Попробуй ещё раз.")
            return

        broadcast_state(room_id)


@socketio.on("finish_turn")
def on_finish_turn(data=None):
    with rooms_lock:
        sid = request.sid
        room_id = sid_to_room.get(sid)
        room = rooms.get(room_id)

        if not room:
            send_error("Комната не найдена.")
            return

        player = get_player(room, sid)

        if not player:
            send_error("Игрок не найден.")
            return

        if not both_players_connected(room):
            send_error("Ожидаем подключения второго игрока.")
            return

        game = room["game"]

        if game.get("status") != "playing":
            send_error("Партия не активна.")
            return

        if game.get("turn") != player:
            send_error("Сейчас ход соперника.")
            return

        previous_game = deepcopy(game)

        try:
            room["game"] = engine.change_turn(game)

        except (ValueError, KeyError) as error:
            send_error(str(error))
            return

        if not save_room_safely(room_id, room):
            room["game"] = previous_game
            send_error(
                "Не удалось сохранить завершение хода. "
                "Попробуй ещё раз."
            )
            return

        broadcast_state(room_id)
        if room.get("bot") and room["game"].get("turn") == BLACK and room["game"].get("status") == "playing":
            schedule_bot_turn(room_id)


@socketio.on("disconnect")
def on_disconnect(reason=None):
    with rooms_lock:
        remove_player_from_current_room(request.sid)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))

    socketio.run(
        app,
        host="0.0.0.0",
        port=port,
        debug=False,
        allow_unsafe_werkzeug=True
    )
