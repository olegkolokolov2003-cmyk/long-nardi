
import unittest
from copy import deepcopy
from unittest.mock import patch

import app as server


class TestLongNardiReliability(unittest.TestCase):

    def setUp(self):
        server.rooms.clear()
        server.sid_to_room.clear()

        self.save_patcher = patch(
            "app.storage.save_room",
            return_value=None
        )
        self.mock_save = self.save_patcher.start()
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
        white_token = created["player_token"]

        black.emit("join_game", {"room_id": room_id})

        joined = self.get_event(black, "game_joined")
        self.assertIsNotNone(joined)

        self.get_event(white, "game_joined")

        black_token = joined["player_token"]

        return white, black, room_id, white_token, black_token

    def test_disconnect_does_not_delete_room(self):
        white, black, room_id, white_token, black_token = (
            self.create_two_players()
        )

        saved_game = deepcopy(server.rooms[room_id]["game"])

        black.disconnect()

        self.assertIn(room_id, server.rooms)
        self.assertIsNone(
            server.rooms[room_id]["players"]["black"]
        )
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )

        notification = self.get_event(
            white,
            "opponent_disconnected"
        )
        self.assertIsNotNone(notification)

    def test_disconnected_player_can_return(self):
        white, black, room_id, white_token, black_token = (
            self.create_two_players()
        )

        saved_game = deepcopy(server.rooms[room_id]["game"])

        black.disconnect()

        reconnect = self.new_client()
        reconnect.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": black_token
            }
        )

        result = self.get_event(reconnect, "game_rejoined")

        self.assertIsNotNone(result)
        self.assertEqual(result["player"], "black")
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )
        self.assertIsNotNone(
            server.rooms[room_id]["players"]["black"]
        )

    def test_new_connection_replaces_old_connection(self):
        white, black, room_id, white_token, black_token = (
            self.create_two_players()
        )

        old_sid = server.rooms[room_id]["players"]["white"]

        reconnect = self.new_client()
        reconnect.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": white_token
            }
        )

        result = self.get_event(reconnect, "game_rejoined")
        self.assertIsNotNone(result)

        replaced = self.get_event(white, "session_replaced")
        self.assertIsNotNone(replaced)

        new_sid = server.rooms[room_id]["players"]["white"]

        self.assertIsNotNone(new_sid)
        self.assertNotEqual(old_sid, new_sid)
        self.assertNotIn(old_sid, server.sid_to_room)
        self.assertEqual(
            server.sid_to_room.get(new_sid),
            room_id
        )

    def test_old_connection_disconnect_does_not_remove_replacement(self):
        white, black, room_id, white_token, black_token = (
            self.create_two_players()
        )

        saved_game = deepcopy(server.rooms[room_id]["game"])

        reconnect = self.new_client()
        reconnect.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": white_token
            }
        )

        result = self.get_event(reconnect, "game_rejoined")
        self.assertIsNotNone(result)

        new_sid = server.rooms[room_id]["players"]["white"]

        white.disconnect()

        self.assertTrue(reconnect.is_connected())

        self.assertEqual(
            server.rooms[room_id]["players"]["white"],
            new_sid
        )
        self.assertEqual(
            server.sid_to_room.get(new_sid),
            room_id
        )
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )

    def test_failed_reconnect_save_keeps_old_connection(self):
        white, black, room_id, white_token, black_token = (
            self.create_two_players()
        )

        saved_room = deepcopy(server.rooms[room_id])
        saved_sid_to_room = deepcopy(server.sid_to_room)

        reconnect = self.new_client()

        self.mock_save.side_effect = RuntimeError(
            "Database unavailable"
        )

        reconnect.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": white_token
            }
        )

        error = self.get_event(reconnect, "game_error")
        self.assertIsNotNone(error)

        self.assertEqual(
            server.rooms[room_id],
            saved_room
        )
        self.assertEqual(
            server.sid_to_room,
            saved_sid_to_room
        )

        self.assertTrue(white.is_connected())
        self.assertTrue(black.is_connected())
        self.assertTrue(reconnect.is_connected())

        self.assertIsNone(
            self.get_event(white, "session_replaced")
        )

    def test_third_player_cannot_join_active_game(self):
        white, black, room_id, white_token, black_token = (
            self.create_two_players()
        )

        third = self.new_client()
        third.emit("join_game", {"room_id": room_id})

        error = self.get_event(third, "game_error")
        self.assertIsNotNone(error)

        self.assertEqual(
            server.rooms[room_id]["game"]["status"],
            "playing"
        )

    def test_room_is_saved_when_second_player_joins(self):
        white = self.new_client()
        black = self.new_client()

        white.emit("create_game")

        created = self.get_event(white, "game_created")
        room_id = created["room_id"]

        black.emit("join_game", {"room_id": room_id})

        self.get_event(black, "game_joined")

        self.assertTrue(self.mock_save.called)

        saved_room = self.mock_save.call_args[0][1]

        self.assertEqual(
            saved_room["game"]["status"],
            "playing"
        )
        self.assertTrue(
            saved_room["player_tokens"]["white"]
        )
        self.assertTrue(
            saved_room["player_tokens"]["black"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
