
import unittest
from copy import deepcopy
from unittest.mock import patch

import app as server


class TestLongNardiDatabaseErrors(unittest.TestCase):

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

        black.emit("join_game", {"room_id": room_id})

        joined = self.get_event(black, "game_joined")
        self.assertIsNotNone(joined)

        self.get_event(white, "game_joined")

        return white, black, room_id

    def test_failed_roll_restores_previous_game(self):
        white, black, room_id = self.create_two_players()

        game = server.rooms[room_id]["game"]
        current = white if game["turn"] == "white" else black

        saved_game = deepcopy(game)

        self.mock_save.side_effect = RuntimeError(
            "Database unavailable"
        )

        current.emit("roll_dice")

        error = self.get_event(current, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )

    def test_failed_move_restores_previous_game(self):
        white, black, room_id = self.create_two_players()

        game = server.rooms[room_id]["game"]
        player = game["turn"]
        current = white if player == "white" else black

        moves = server.get_allowed_first_moves(game, player)
        self.assertTrue(moves)

        move = moves[0]
        saved_game = deepcopy(game)

        self.mock_save.side_effect = RuntimeError(
            "Database unavailable"
        )

        current.emit(
            "move_checker",
            {
                "from": move["from"],
                "die": move["die"]
            }
        )

        error = self.get_event(current, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )

    def test_failed_turn_finish_restores_previous_game(self):
        white, black, room_id = self.create_two_players()

        game = server.rooms[room_id]["game"]
        player = game["turn"]
        current = white if player == "white" else black

        saved_game = deepcopy(game)

        with patch.object(
            server.engine,
            "get_legal_turns",
            return_value=[]
        ):
            self.mock_save.side_effect = RuntimeError(
                "Database unavailable"
            )

            current.emit("finish_turn")

        error = self.get_event(current, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )

    def test_failed_room_join_restores_waiting_room(self):
        white = self.new_client()
        black = self.new_client()

        white.emit("create_game")

        created = self.get_event(white, "game_created")
        self.assertIsNotNone(created)

        room_id = created["room_id"]

        saved_game = deepcopy(
            server.rooms[room_id]["game"]
        )
        saved_players = deepcopy(
            server.rooms[room_id]["players"]
        )
        saved_sid_mapping = dict(server.sid_to_room)

        self.mock_save.side_effect = RuntimeError(
            "Database unavailable"
        )

        black.emit("join_game", {"room_id": room_id})

        error = self.get_event(black, "game_error")

        self.assertIsNotNone(error)

        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )

        self.assertEqual(
            server.rooms[room_id]["players"],
            saved_players
        )

        self.assertEqual(
            server.sid_to_room,
            saved_sid_mapping
        )

        self.assertIsNone(
            server.rooms[room_id]["players"]["black"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
