
import json
import unittest
from unittest.mock import patch, MagicMock

import storage


class TestStorage(unittest.TestCase):

    def setUp(self):
        self.room = {
            "players": {
                "white": "socket-white",
                "black": "socket-black"
            },
            "player_tokens": {
                "white": "white-token",
                "black": "black-token"
            },
            "game": {
                "board": [
    {
        "white": 15 if point == 11 else 0,
        "black": 0
    }
    for point in range(24)
],
                "off": {"white": 0, "black": 0},
                "turn": "white",
                "dice": [3, 5],
                "used_dice": [],
                "status": "playing",
                "winner": None
            }
        }

    @patch("storage.get_connection")
    def test_save_room_clears_socket_connections(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        storage.save_room("ROOM1234", self.room)

        connection.execute.assert_called_once()

        args = connection.execute.call_args[0][1]
        saved_data = json.loads(args[1])

        self.assertIsNone(saved_data["players"]["white"])
        self.assertIsNone(saved_data["players"]["black"])
        self.assertEqual(
            saved_data["player_tokens"]["white"],
            "white-token"
        )
        self.assertEqual(
            saved_data["player_tokens"]["black"],
            "black-token"
        )

    @patch("storage.get_connection")
    def test_save_room_does_not_modify_original(self, mock_connection):
        from copy import deepcopy

        original = deepcopy(self.room)

        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        storage.save_room("ROOM1234", self.room)

        self.assertEqual(self.room, original)

    @patch("storage.get_connection")
    def test_load_rooms_restores_room_data(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "ROOM1234",
                "room_data": self.room
            }
        ]

        rooms = storage.load_rooms()

        self.assertIn("ROOM1234", rooms)
        self.assertIsNone(rooms["ROOM1234"]["players"]["white"])
        self.assertIsNone(rooms["ROOM1234"]["players"]["black"])
        self.assertEqual(
            rooms["ROOM1234"]["game"]["dice"],
            [3, 5]
        )

    @patch("storage.get_connection")
    def test_load_rooms_accepts_json_string(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "ROOM1234",
                "room_data": json.dumps(self.room)
            }
        ]

        rooms = storage.load_rooms()

        self.assertIn("ROOM1234", rooms)
        self.assertEqual(
            rooms["ROOM1234"]["game"]["dice"],
            [3, 5]
        )

    @patch("storage.get_connection")
    def test_load_rooms_skips_room_without_tokens(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        invalid_room = {
            "players": {},
            "game": self.room["game"]
        }

        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "INVALID01",
                "room_data": invalid_room
            }
        ]

        rooms = storage.load_rooms()

        self.assertNotIn("INVALID01", rooms)

    @patch("storage.get_connection")
    def test_load_rooms_skips_room_without_game(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        invalid_room = {
            "players": {},
            "player_tokens": {
                "white": "white-token",
                "black": "black-token"
            }
        }

        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "INVALID01",
                "room_data": invalid_room
            }
        ]

        rooms = storage.load_rooms()

        self.assertNotIn("INVALID01", rooms)

    @patch("storage.get_connection")
    def test_delete_room(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        storage.delete_room("ROOM1234")

        connection.execute.assert_called_once_with(
            "DELETE FROM rooms WHERE room_id = %s",
            ("ROOM1234",)
        )

    @patch("storage.get_connection")
    def test_initialize_database_creates_rooms_table(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        storage.initialize_database()

        connection.execute.assert_called_once()
        query = connection.execute.call_args[0][0]

        self.assertIn("CREATE TABLE IF NOT EXISTS rooms", query)

    @patch("storage.get_connection")
    def test_database_connection_error_is_propagated(self, mock_connection):
        mock_connection.side_effect = RuntimeError("Database unavailable")

        with self.assertRaises(RuntimeError):
            storage.load_rooms()


if __name__ == "__main__":
    unittest.main(verbosity=2)
