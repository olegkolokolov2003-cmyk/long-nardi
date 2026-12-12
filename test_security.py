
import unittest
from copy import deepcopy
from unittest.mock import patch

import app as server


class TestLongNardiSecurity(unittest.TestCase):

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

    def test_stranger_cannot_join_active_game(self):
        white, black, room_id = self.create_two_players()

        stranger = self.new_client()

        room_before = deepcopy(server.rooms[room_id])
        mapping_before = dict(server.sid_to_room)

        stranger.emit("join_game", {"room_id": room_id})

        error = self.get_event(stranger, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(server.rooms[room_id], room_before)
        self.assertEqual(server.sid_to_room, mapping_before)

    def test_wrong_token_does_not_replace_player(self):
        white, black, room_id = self.create_two_players()

        room_before = deepcopy(server.rooms[room_id])
        mapping_before = dict(server.sid_to_room)

        stranger = self.new_client()

        stranger.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": "invalid-secret-token"
            }
        )

        error = self.get_event(stranger, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(server.rooms[room_id], room_before)
        self.assertEqual(server.sid_to_room, mapping_before)

    def test_stranger_cannot_roll_dice(self):
        white, black, room_id = self.create_two_players()

        stranger = self.new_client()

        old_game = deepcopy(server.rooms[room_id]["game"])
        mapping_before = dict(server.sid_to_room)

        stranger.emit("roll_dice")

        error = self.get_event(stranger, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(server.rooms[room_id]["game"], old_game)
        self.assertEqual(server.sid_to_room, mapping_before)

    def test_stranger_cannot_move_checkers(self):
        white, black, room_id = self.create_two_players()

        stranger = self.new_client()

        old_game = deepcopy(server.rooms[room_id]["game"])
        mapping_before = dict(server.sid_to_room)

        stranger.emit(
            "move_checker",
            {
                "from": 12,
                "die": 3
            }
        )

        error = self.get_event(stranger, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(server.rooms[room_id]["game"], old_game)
        self.assertEqual(server.sid_to_room, mapping_before)

    def test_stranger_cannot_finish_turn(self):
        white, black, room_id = self.create_two_players()

        stranger = self.new_client()

        old_game = deepcopy(server.rooms[room_id]["game"])
        mapping_before = dict(server.sid_to_room)

        stranger.emit("finish_turn")

        error = self.get_event(stranger, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(server.rooms[room_id]["game"], old_game)
        self.assertEqual(server.sid_to_room, mapping_before)

    def test_empty_reconnect_credentials_are_rejected(self):
        stranger = self.new_client()

        stranger.emit(
            "reconnect_game",
            {
                "room_id": "ABCDEF12",
                "player_token": ""
            }
        )

        error = self.get_event(stranger, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(len(server.sid_to_room), 0)

    def test_overlong_reconnect_token_is_rejected(self):
        white, black, room_id = self.create_two_players()

        stranger = self.new_client()

        room_before = deepcopy(server.rooms[room_id])
        mapping_before = dict(server.sid_to_room)

        stranger.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": "A" * 10000
            }
        )

        error = self.get_event(stranger, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(server.rooms[room_id], room_before)
        self.assertEqual(server.sid_to_room, mapping_before)

    def test_non_string_reconnect_token_is_rejected(self):
        white, black, room_id = self.create_two_players()

        stranger = self.new_client()

        room_before = deepcopy(server.rooms[room_id])
        mapping_before = dict(server.sid_to_room)

        stranger.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": 123456
            }
        )

        error = self.get_event(stranger, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(server.rooms[room_id], room_before)
        self.assertEqual(server.sid_to_room, mapping_before)

    def test_invalid_reconnect_payload_is_rejected(self):
        stranger = self.new_client()

        stranger.emit("reconnect_game", "INVALID")

        error = self.get_event(stranger, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(len(server.sid_to_room), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
