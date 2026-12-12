
import json
import os
import re
import threading
from copy import deepcopy

import psycopg
from psycopg.rows import dict_row


_storage_lock = threading.RLock()

ROOM_CODE_PATTERN = re.compile(r"^[A-Z0-9]{8}$")
PLAYERS = ("white", "black")
GAME_STATUSES = ("waiting", "opening", "playing", "finished")
CHECKERS_PER_PLAYER = 15
POINTS_COUNT = 24


def get_connection():
    database_url = os.environ.get("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL не настроен")

    return psycopg.connect(
        database_url,
        row_factory=dict_row,
        connect_timeout=15
    )


def check_database():
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1")

        return True

    except Exception:
        return False


def initialize_database():
    with _storage_lock:
        with get_connection() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS rooms (
                    room_id TEXT PRIMARY KEY,
                    room_data JSONB NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)


def _validate_room_id(room_id):
    return (
        isinstance(room_id, str)
        and ROOM_CODE_PATTERN.fullmatch(room_id) is not None
    )


def _validate_player_tokens(tokens):
    if not isinstance(tokens, dict):
        return False

    for player in PLAYERS:
        token = tokens.get(player)

        if (
            not isinstance(token, str)
            or not token
            or len(token) > 128
        ):
            return False

    return True


def _validate_board(board):
    if not isinstance(board, list):
        return False

    if len(board) != 24:
        return False

    for point in board:
        if not isinstance(point, dict):
            return False

        for player in PLAYERS:
            count = point.get(player)

            if type(count) is not int or count < 0:
                return False

    return True


def _validate_off(off):
    if not isinstance(off, dict):
        return False

    for player in PLAYERS:
        count = off.get(player)

        if type(count) is not int or not 0 <= count <= 15:
            return False

    return True


def _validate_game(game):
    if not isinstance(game, dict):
        return False

    # Older saved games used the reversed white/black head orientation.
    # Do not silently resume them on the corrected board.
    if game.get("rules_version") != 2:
        return False

    if game.get("status") not in GAME_STATUSES:
        return False

    board = game.get("board")
    off = game.get("off")
    if not _validate_board(board) or not _validate_off(off):
        return False

    # Every saved position must account for all 15 checkers per player.
    for player in PLAYERS:
        if sum(point[player] for point in board) + off[player] != CHECKERS_PER_PLAYER:
            return False

    status = game["status"]

    turn = game.get("turn")
    if status in ("waiting", "opening"):
        if turn is not None and turn not in PLAYERS:
            return False
    elif turn not in PLAYERS:
        return False

    dice = game.get("dice")
    used_dice = game.get("used_dice")
    if not isinstance(dice, list) or not isinstance(used_dice, list):
        return False
    if len(dice) > 4 or len(used_dice) > 4:
        return False
    if any(type(value) is not int or not 1 <= value <= 6 for value in dice + used_dice):
        return False

    winner = game.get("winner")
    if status == "finished":
        if winner not in PLAYERS or off[winner] != CHECKERS_PER_PLAYER or dice:
            return False
    else:
        if winner is not None or any(off[p] == CHECKERS_PER_PLAYER for p in PLAYERS):
            return False

    if status in ("waiting", "opening") and (dice or used_dice):
        return False

    # An active turn starts with two dice (or four for doubles).
    # Used dice remain recorded until the turn is completed.
    if status == "playing" and (dice or used_dice):
        if len(dice) + len(used_dice) not in (2, 4):
            return False
        complete_dice = dice + used_dice
        if len(complete_dice) == 2 and complete_dice[0] == complete_dice[1]:
            return False
        if len(complete_dice) == 4 and len(set(complete_dice)) != 1:
            return False

    head_moves = game.get("head_moves", 0)
    if type(head_moves) is not int or not 0 <= head_moves <= 4:
        return False

    turn_number = game.get("turn_number", {p: 0 for p in PLAYERS})
    if not isinstance(turn_number, dict):
        return False
    if any(type(turn_number.get(p, 0)) is not int or turn_number.get(p, 0) < 0 for p in PLAYERS):
        return False

    return True


def _validate_room(room):
    if not isinstance(room, dict):
        return False

    players = room.get("players")
    if not isinstance(players, dict):
        return False
    if any(players.get(player) is not None and not isinstance(players.get(player), str) for player in PLAYERS):
        return False

    if not _validate_player_tokens(
        room.get("player_tokens")
    ):
        return False

    if not _validate_game(room.get("game")):
        return False

    return True


def save_room(room_id, room):
    if not _validate_room_id(room_id):
        raise ValueError("Некорректный код комнаты")

    if not _validate_room(room):
        raise ValueError("Некорректное или неполное состояние комнаты")

    data = deepcopy(room)

    data["players"] = {
        "white": None,
        "black": None
    }

    serialized_data = json.dumps(
        data,
        ensure_ascii=False,
        allow_nan=False
    )

    with _storage_lock:
        with get_connection() as connection:
            connection.execute("""
                INSERT INTO rooms (
                    room_id,
                    room_data,
                    updated_at
                )
                VALUES (%s, %s::jsonb, CURRENT_TIMESTAMP)
                ON CONFLICT (room_id)
                DO UPDATE SET
                    room_data = EXCLUDED.room_data,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                room_id,
                serialized_data
            ))

    return True


def load_rooms():
    with _storage_lock:
        with get_connection() as connection:
            rows = connection.execute("""
                SELECT room_id, room_data
                FROM rooms
                ORDER BY updated_at DESC
            """).fetchall()

    result = {}

    for row in rows:
        try:
            room_id = row["room_id"]

            if not _validate_room_id(room_id):
                continue

            room = row["room_data"]

            if isinstance(room, str):
                room = json.loads(room)

            if not _validate_room(room):
                continue

            room = deepcopy(room)
            room["players"] = {
                "white": None,
                "black": None
            }

            result[room_id] = room

        except (TypeError, ValueError, KeyError):
            continue

    return result


def delete_room(room_id):
    if not _validate_room_id(room_id):
        raise ValueError("Некорректный код комнаты")

    with _storage_lock:
        with get_connection() as connection:
            connection.execute(
                "DELETE FROM rooms WHERE room_id = %s",
                (room_id,)
            )

    return True
