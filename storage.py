
import json
import os
import sqlite3
import threading
from copy import deepcopy


DATABASE_PATH = os.environ.get(
    "DATABASE_PATH",
    "long_nardi.db"
)

_storage_lock = threading.RLock()


def get_connection():
    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=30
    )
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    directory = os.path.dirname(
        os.path.abspath(DATABASE_PATH)
    )
    os.makedirs(directory, exist_ok=True)

    with _storage_lock:
        connection = get_connection()

        try:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS rooms (
                    room_id TEXT PRIMARY KEY,
                    room_data TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            connection.commit()
        finally:
            connection.close()


def save_room(room_id, room):
    data = deepcopy(room)

    # Сетевые подключения нельзя сохранять.
    data["players"] = {
        "white": None,
        "black": None
    }

    serialized = json.dumps(
        data,
        ensure_ascii=False
    )

    with _storage_lock:
        connection = get_connection()

        try:
            connection.execute("""
                INSERT INTO rooms (room_id, room_data, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(room_id)
                DO UPDATE SET
                    room_data = excluded.room_data,
                    updated_at = CURRENT_TIMESTAMP
            """, (room_id, serialized))

            connection.commit()
        finally:
            connection.close()


def load_rooms():
    with _storage_lock:
        connection = get_connection()

        try:
            rows = connection.execute(
                "SELECT room_id, room_data FROM rooms"
            ).fetchall()

            result = {}

            for row in rows:
                try:
                    room = json.loads(row["room_data"])

                    room["players"] = {
                        "white": None,
                        "black": None
                    }

                    result[row["room_id"]] = room

                except (TypeError, ValueError, KeyError):
                    continue

            return result

        finally:
            connection.close()


def delete_room(room_id):
    with _storage_lock:
        connection = get_connection()

        try:
            connection.execute(
                "DELETE FROM rooms WHERE room_id = ?",
                (room_id,)
            )
            connection.commit()
        finally:
            connection.close()
