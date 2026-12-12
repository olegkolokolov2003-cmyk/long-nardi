
import unittest
from copy import deepcopy
from unittest.mock import patch

import app as server


class TestLongNardiDisconnect(unittest.TestCase):

    def setUp(self):
        server.rooms.clear()
        server.sid_to_room.clear()

        self.save_patcher = patch(
            "app.storage.save_room",
            return_value=None
        )
        self.save_patcher.start()
        self.addCleanup(self.save_patcher.stop)

        self.clients = []
        self.addCleanup(self.disconnect_clients)

    def disconnect_clients(self):
        for client in self.clients:
            if client.is_connected():
                client.disconnect()

    def new_client(self):
        client = server.socketio.test_client(server.app)
        self.clients.append(client)
        return client

    def get_event(self, client, event_name):
        for event in client.get_received():
            if event["name"] == event_name:
                return event["args"][0]

        return None

    def create_two_players(self):
        white = self.new_client()
        black = self.new_client()

        white.emit("create_game")

        created = self.get_event(white, "game_created")
        self.assertIsNotNone(created)

        room_id = created["room_id"]

        black.emit("join_game", {"room_id": room_id})

        joined = self.get_event(black, "game_joined")
        self.assertIsNotNone(joined)

        self.get_event(white, "game_joined")

        return white, black, room_id

    def test_disconnect_preserves_game_state(self):
        white, black, room_id = self.create_two_players()

        saved_game = deepcopy(server.rooms[room_id]["game"])

        black.disconnect()

        self.assertIn(room_id, server.rooms)
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )
        self.assertIsNone(
            server.rooms[room_id]["players"]["black"]
        )

    def test_connected_player_cannot_move_without_opponent(self):
        white, black, room_id = self.create_two_players()

        black.disconnect()

        game = server.rooms[room_id]["game"]
        current_player = game["turn"]

        current = white if current_player == "white" else black

        if not current.is_connected():
            current = white

        saved_game = deepcopy(server.rooms[room_id]["game"])

        current.emit("roll_dice")

        error = self.get_event(current, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )

    def test_returning_player_restores_same_game(self):
        white, black, room_id = self.create_two_players()

        black_token = server.rooms[room_id]["player_tokens"]["black"]
        saved_game = deepcopy(server.rooms[room_id]["game"])

        black.disconnect()

        returning_client = self.new_client()

        returning_client.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": black_token
            }
        )

        result = self.get_event(
            returning_client,
            "game_rejoined"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["player"], "black")

        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )
    def test_return_to_menu_allows_creating_new_game(self):
        white, black, room_id = self.create_two_players()

        white.disconnect()

        self.assertIn(room_id, server.rooms)
        self.assertIsNone(
            server.rooms[room_id]["players"]["white"]
        )

        returning_client = self.new_client()
        returning_client.emit("create_game")

        created = self.get_event(
            returning_client,
            "game_created"
        )

        self.assertIsNotNone(created)
        self.assertNotEqual(created["room_id"], room_id)
    def test_old_connection_cannot_disconnect_replacement(self):
        white, black, room_id = self.create_two_players()

        white_token = server.rooms[room_id]["player_tokens"]["white"]
        saved_game = deepcopy(server.rooms[room_id]["game"])

        replacement = self.new_client()

        replacement.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": white_token
            }
        )

        result = self.get_event(replacement, "game_rejoined")
        self.assertIsNotNone(result)

        replacement_sid = server.rooms[room_id]["players"]["white"]

        self.assertEqual(
            server.sid_to_room.get(replacement_sid),
            room_id
        )

        # Отключаем старое соединение после замены.
        white.disconnect()

        # Новое соединение должно остаться активным.
        self.assertTrue(replacement.is_connected())

        self.assertEqual(
            server.rooms[room_id]["players"]["white"],
            replacement_sid
        )

        self.assertEqual(
            server.sid_to_room.get(replacement_sid),
            room_id
        )

        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
