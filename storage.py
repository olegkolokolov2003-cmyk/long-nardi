
import json
import os
import re
import threading
from copy import deepcopy

import psycopg
from psycopg.rows import dict_row


_storage_lock = threading.RLock()

ROOM_CODE_PATTERN = re.compile(r"^[A-F0-9]{8}$")
PLAYERS = ("white", "black")
GAME_STATUSES = ("waiting", "opening", "playing", "finished")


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

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_rooms_updated_at
                ON rooms (updated_at)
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

        if not isinstance(token, str) or not token:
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

        if type(count) is not int or count < 0 or count > 15:
            return False

    return True


def _validate_game(game):
    if not isinstance(game, dict):
        return False

    status = game.get("status")

    if status not in GAME_STATUSES:
        return False

    if "board" in game and not _validate_board(game["board"]):
        return False

    if "off" in game and not _validate_off(game["off"]):
        return False

    turn = game.get("turn")

    if turn is not None and turn not in PLAYERS:
        return False

    for field in ("dice", "used_dice"):
        values = game.get(field, [])

        if not isinstance(values, list):
            return False

        if any(
            type(value) is not int or not 1 <= value <= 6
            for value in values
        ):
            return False

    return True


def _validate_room(room):
    if not isinstance(room, dict):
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

    if not isinstance(room, dict):
        raise ValueError("Некорректные данные комнаты")

    data = deepcopy(room)

    # SID соединений нельзя сохранять:
    # после перезапуска сервера они недействительны.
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

            # Старые сетевые соединения после перезапуска
            # не восстанавливаются.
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
