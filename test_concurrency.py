
import unittest
from copy import deepcopy
from unittest.mock import patch

import app as server


class TestLongNardiConcurrency(unittest.TestCase):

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

    def test_repeated_create_request_does_not_create_second_room(self):
        client = self.new_client()

        client.emit("create_game")
        created = self.get_event(client, "game_created")

        self.assertIsNotNone(created)

        room_id = created["room_id"]

        client.emit("create_game")
        error = self.get_event(client, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(len(server.rooms), 1)
        self.assertIn(room_id, server.rooms)

    def test_repeated_join_does_not_change_game(self):
        white = self.new_client()
        black = self.new_client()

        white.emit("create_game")
        created = self.get_event(white, "game_created")

        room_id = created["room_id"]

        black.emit("join_game", {"room_id": room_id})
        self.get_event(black, "game_joined")
        self.get_event(white, "game_joined")

        saved_game = deepcopy(server.rooms[room_id]["game"])

        black.emit("join_game", {"room_id": room_id})

        error = self.get_event(black, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )
        self.assertEqual(len(server.sid_to_room), 2)

    def test_two_players_cannot_create_duplicate_turns(self):
        white, black, room_id = self.create_two_players()

        game = server.rooms[room_id]["game"]
        current_player = game["turn"]

        current = white if current_player == "white" else black
        opponent = black if current_player == "white" else white

        current.emit("roll_dice")

        self.get_event(current, "game_state")
        self.get_event(opponent, "game_state")

        rolled_game = deepcopy(server.rooms[room_id]["game"])

        opponent.emit("roll_dice")

        error = self.get_event(opponent, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(
            server.rooms[room_id]["game"],
            rolled_game
        )

    def test_repeated_finish_turn_does_not_skip_opponent_turn(self):
        white, black, room_id = self.create_two_players()

        game = server.rooms[room_id]["game"]
        current_player = game["turn"]

        current = white if current_player == "white" else black
        opponent = black if current_player == "white" else white

        with patch.object(
            server.engine,
            "get_legal_turns",
            return_value=[]
        ):
            current.emit("finish_turn")

        self.get_event(current, "game_state")
        self.get_event(opponent, "game_state")

        new_game = deepcopy(server.rooms[room_id]["game"])
        new_turn = new_game["turn"]

        current.emit("finish_turn")

        error = self.get_event(current, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(
            server.rooms[room_id]["game"],
            new_game
        )
        self.assertEqual(
            server.rooms[room_id]["game"]["turn"],
            new_turn
        )

    
        def test_separate_rooms_do_not_affect_each_other(self):
        white_one, black_one, room_one = self.create_two_players()
        white_two, black_two, room_two = self.create_two_players()

        self.assertNotEqual(room_one, room_two)

        first_before = deepcopy(server.rooms[room_one]["game"])
        second_before = deepcopy(server.rooms[room_two]["game"])

        current_player = server.rooms[room_one]["game"]["turn"]

        current = (
            white_one if current_player == "white"
            else black_one
        )

        opponent = (
            black_one if current_player == "white"
            else white_one
        )

        with patch.object(
            server.engine,
            "get_legal_turns",
            return_value=[]
        ):
            current.emit("finish_turn")

        self.get_event(current, "game_state")
        self.get_event(opponent, "game_state")

        self.assertNotEqual(
            server.rooms[room_one]["game"],
            first_before
        )

        self.assertEqual(
            server.rooms[room_two]["game"],
            second_before
        )


    def test_invalid_move_does_not_change_game(self):
        white, black, room_id = self.create_two_players()

        game = server.rooms[room_id]["game"]
        current_player = game["turn"]

        current = white if current_player == "white" else black

        current.emit("roll_dice")
        self.get_event(current, "game_state")

        game_before = deepcopy(server.rooms[room_id]["game"])

        current.emit(
            "move_checker",
            {
                "from": 999,
                "die": 6
            }
        )

        error = self.get_event(current, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(
            server.rooms[room_id]["game"],
            game_before
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
