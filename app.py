
import os
import secrets
import threading
from copy import deepcopy

from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room

import game_engine as engine


app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    "long-nardi-development-key",
)

socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="threading",
)

rooms = {}
players = {}
sid_to_room = {}

rooms_lock = threading.RLock()


def public_game_state(game):
    """Формирует безопасное состояние партии для клиента."""
    return {
        "board": deepcopy(game["board"]),
        "off": deepcopy(game["off"]),
        "turn": game["turn"],
        "dice": game["dice"].copy(),
        "used_dice": game["used_dice"].copy(),
        "status": game["status"],
        "winner": game["winner"],
        "head_moves": game["head_moves"],
    }


def send_error(message):
    emit("game_error", {"message": message})


def get_player(room, sid):
    for color, player_sid in room["players"].items():
        if player_sid == sid:
            return color

    return None


def broadcast_state(room_id):
    room = rooms.get(room_id)

    if not room:
        return

    game = room["game"]

    for color, sid in room["players"].items():
        if sid:
            socketio.emit(
                "game_state",
                {
                    "room_id": room_id,
                    "player": color,
                    "players": {
                        "white": bool(room["players"][engine.WHITE]),
                        "black": bool(room["players"][engine.BLACK]),
                    },
                    "game": public_game_state(game),
                },
                to=sid,
            )


def create_room():
    while True:
        room_id = secrets.token_urlsafe(6)

        if room_id not in rooms:
            return room_id


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/invite/<room_id>")
def invite(room_id):
    with rooms_lock:
        room = rooms.get(room_id)

        if not room:
            return "Партия не найдена или уже завершена.", 404

        return render_template(
            "index.html",
            invite_room=room_id,
        )


@socketio.on("connect")
def on_connect():
    print("Player connected:", request.sid)


@socketio.on("create_game")
def on_create_game():
    with rooms_lock:
        if request.sid in sid_to_room:
            send_error("Ты уже находишься в партии.")
            return

        room_id = create_room()
        game, opening = engine.start_game()

        rooms[room_id] = {
            "game": game,
            "players": {
                engine.WHITE: request.sid,
                engine.BLACK: None,
            },
            "opening": opening,
            "created_at": socketio.server.eio.time(),
        }

        sid_to_room[request.sid] = room_id

        join_room(room_id)

        emit(
            "game_created",
            {
                "room_id": room_id,
                "invite_url": request.host_url.rstrip("/")
                + "/invite/"
                + room_id,
                "player": engine.WHITE,
                "opening": opening,
            },
        )

        broadcast_state(room_id)


@socketio.on("join_game")
def on_join_game(data):
    data = data or {}
    room_id = str(data.get("room_id", "")).strip()

    if not room_id:
        send_error("Не указан номер комнаты.")
        return

    with rooms_lock:
        if request.sid in sid_to_room:
            send_error("Ты уже находишься в партии.")
            return

        room = rooms.get(room_id)

        if not room:
            send_error("Партия не найдена.")
            return

        if room["players"][engine.BLACK] is not None:
            send_error("В этой партии уже есть два игрока.")
            return

        room["players"][engine.BLACK] = request.sid
        sid_to_room[request.sid] = room_id

        join_room(room_id)

        emit(
            "game_joined",
            {
                "room_id": room_id,
                "player": engine.BLACK,
            },
        )

        socketio.emit(
            "opponent_joined",
            {"player": engine.BLACK},
            to=room_id,
        )

        broadcast_state(room_id)


@socketio.on("roll_dice")
def on_roll_dice():
    with rooms_lock:
        room_id = sid_to_room.get(request.sid)
        room = rooms.get(room_id)

        if not room:
            send_error("Ты не находишься в партии.")
            return

        player = get_player(room, request.sid)
        game = room["game"]

        if player != game["turn"]:
            send_error("Сейчас ход соперника.")
            return

        if len(room["players"]) < 2:
            send_error("Ожидаем второго игрока.")
            return

        if game["status"] != "playing":
            send_error("Партия уже завершена.")
            return

        if game["dice"]:
            send_error("Сначала используй текущие кости.")
            return

        room["game"] = engine.begin_turn(game, player)

        broadcast_state(room_id)


@socketio.on("move_checker")
def on_move_checker(data):
    data = data or {}

    try:
        start_point = int(data.get("from"))
        die = int(data.get("die"))
    except (TypeError, ValueError):
        send_error("Некорректные данные хода.")
        return

    with rooms_lock:
        room_id = sid_to_room.get(request.sid)
        room = rooms.get(room_id)

        if not room:
            send_error("Партия не найдена.")
            return

        player = get_player(room, request.sid)

        if player != room["game"]["turn"]:
            send_error("Сейчас ход соперника.")
            return

        try:
            legal_turns = engine.get_legal_turns(
                room["game"],
                player,
            )

            if not any(
                sequence
                and sequence[0]["from"] == start_point
                and sequence[0]["die"] == die
                for sequence in legal_turns
            ):
                send_error("Этот ход сейчас недоступен.")
                return

            room["game"] = engine.move_checker(
                room["game"],
                player,
                start_point,
                die,
            )

        except ValueError as error:
            send_error(str(error))
            return

        broadcast_state(room_id)


@socketio.on("finish_turn")
def on_finish_turn():
    with rooms_lock:
        room_id = sid_to_room.get(request.sid)
        room = rooms.get(room_id)

        if not room:
            send_error("Партия не найдена.")
            return

        player = get_player(room, request.sid)

        if player != room["game"]["turn"]:
            send_error("Сейчас ход соперника.")
            return

        try:
            room["game"] = engine.change_turn(room["game"])
        except ValueError as error:
            send_error(str(error))
            return

        broadcast_state(room_id)


@socketio.on("disconnect")
def on_disconnect():
    with rooms_lock:
        room_id = sid_to_room.pop(request.sid, None)

        if not room_id:
            print("Player disconnected:", request.sid)
            return

        room = rooms.get(room_id)

        if not room:
            return

        player = get_player(room, request.sid)

        if player:
            room["players"][player] = None

            socketio.emit(
                "opponent_disconnected",
                {"player": player},
                to=room_id,
            )

        if not any(room["players"].values()):
            rooms.pop(room_id, None)

    print("Player disconnected:", request.sid)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))

    socketio.run(
        app,
        host="0.0.0.0",
        port=port,
        debug=False,
        allow_unsafe_werkzeug=True,
    )
