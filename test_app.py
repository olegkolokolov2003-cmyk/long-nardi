
import os
import unittest
from copy import deepcopy
from unittest.mock import patch

os.environ.setdefault(
    "SECRET_KEY",
    "test-secret-key-for-long-nardi-123456789"
)

import storage

# Не подключаем настоящую базу при загрузке тестового сервера.
with patch("storage.initialize_database"), \
     patch("storage.load_rooms", return_value={}):
    import app as server


class TestLongNardiApp(unittest.TestCase):

    def setUp(self):
        self.client = server.app.test_client()

        self.original_rooms = deepcopy(server.rooms)
        self.original_sid_to_room = deepcopy(server.sid_to_room)

        server.rooms.clear()
        server.sid_to_room.clear()

    def tearDown(self):
        server.rooms.clear()
        server.rooms.update(self.original_rooms)

        server.sid_to_room.clear()
        server.sid_to_room.update(self.original_sid_to_room)

    def test_home_page(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)

    def test_invalid_invite_code(self):
        response = self.client.get("/invite/INVALID")

        self.assertEqual(response.status_code, 404)

    def test_valid_invite_page(self):
        response = self.client.get("/invite/ABCDEF12")

        self.assertEqual(response.status_code, 200)

    def test_invite_page_does_not_create_room(self):
        rooms_before = deepcopy(server.rooms)

        response = self.client.get("/invite/ABCDEF12")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(server.rooms, rooms_before)

    def test_invalid_room_code_cannot_join(self):
        socket_client = server.socketio.test_client(server.app)

        try:
            socket_client.emit(
                "join_game",
                {"room_id": "INVALID"}
            )

            events = socket_client.get_received()

            errors = [
                event for event in events
                if event["name"] == "game_error"
            ]

            self.assertTrue(errors)

        finally:
            socket_client.disconnect()

    @patch("app.storage.check_database", return_value=True)
    def test_health_database_ok(self, mock_database):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "ok")
        self.assertEqual(response.json["database"], "ok")

    @patch("app.storage.check_database", return_value=False)
    def test_health_database_unavailable(self, mock_database):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["status"], "error")
        self.assertEqual(
            response.json["database"],
            "unavailable"
        )

    @patch("app.storage.save_room", return_value=None)
    def test_create_room(self, mock_save):
        room_id = server.create_room()

        self.assertIsNotNone(room_id)
        self.assertEqual(len(room_id), 8)
        self.assertIn(room_id, server.rooms)

        room = server.rooms[room_id]

        self.assertEqual(room["game"]["status"], "waiting")
        self.assertIsNone(room["players"]["white"])
        self.assertIsNone(room["players"]["black"])

        self.assertTrue(room["player_tokens"]["white"])
        self.assertTrue(room["player_tokens"]["black"])

        mock_save.assert_called_once()

    @patch(
        "app.storage.save_room",
        side_effect=RuntimeError("Database unavailable")
    )
    def test_create_room_database_failure(self, mock_save):
        rooms_before = deepcopy(server.rooms)

        room_id = server.create_room()

        self.assertIsNone(room_id)
        self.assertEqual(server.rooms, rooms_before)
        mock_save.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
