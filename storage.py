
import json
import os
import threading
from copy import deepcopy

import psycopg
from psycopg.rows import dict_row


_storage_lock = threading.RLock()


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


def save_room(room_id, room):
    data = deepcopy(room)

    data["players"] = {
        "white": None,
        "black": None
    }

    serialized_data = json.dumps(
        data,
        ensure_ascii=False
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


def load_rooms():
    with _storage_lock:
        with get_connection() as connection:
            rows = connection.execute("""
                SELECT room_id, room_data
                FROM rooms
            """).fetchall()

    result = {}

    for row in rows:
        try:
            room = row["room_data"]

            if isinstance(room, str):
                room = json.loads(room)

            if not isinstance(room, dict):
                continue

            room["players"] = {
                "white": None,
                "black": None
            }

            if not isinstance(room.get("player_tokens"), dict):
                continue

            if not isinstance(room.get("game"), dict):
                continue

            result[row["room_id"]] = room

        except (TypeError, ValueError, KeyError):
            continue

    return result


def delete_room(room_id):
    with _storage_lock:
        with get_connection() as connection:
            connection.execute(
                "DELETE FROM rooms WHERE room_id = %s",
                (room_id,)
            )
