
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
                "board": [{"white": 15, "black": 0}],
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

        args = connection.execute.call_args[0][1]
        import json
        saved_data = json.loads(args[1])

        self.assertIsNone(saved_data["players"]["white"])
        self.assertIsNone(saved_data["players"]["black"])

        self.assertEqual(
            saved_data["player_tokens"]["white"],
            "white-token"
        )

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
        self.assertEqual(
            rooms["ROOM1234"]["game"]["dice"],
            [3, 5]
        )

    @patch("storage.get_connection")
    def test_delete_room(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        storage.delete_room("ROOM1234")

        connection.execute.assert_called_once_with(
            "DELETE FROM rooms WHERE room_id = %s",
            ("ROOM1234",)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

