
import json
import os
import threading
from copy import deepcopy

import psycopg
from psycopg.rows import dict_row


DATABASE_URL = os.environ.get("DATABASE_URL")

_storage_lock = threading.RLock()


def get_connection():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL не настроен")

    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=15
    )


def initialize_database():
    with _storage_lock:
        with get_connection() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS rooms (
                    room_id TEXT PRIMARY KEY,
                    room_data JSONB NOT NULL,
                    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                )
            """)


def save_room(room_id, room):
    data = deepcopy(room)

    data["players"] = {
        "white": None,
        "black": None
    }

    with _storage_lock:
        with get_connection() as connection:
            connection.execute("""
                INSERT INTO rooms (room_id, room_data, updated_at)
                VALUES (%s, %s::jsonb, CURRENT_TIMESTAMP)
                ON CONFLICT(room_id)
                DO UPDATE SET
                    room_data = EXCLUDED.room_data,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                room_id,
                json.dumps(data, ensure_ascii=False)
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

            room["players"] = {
                "white": None,
                "black": None
            }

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
