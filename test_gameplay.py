
import unittest
from unittest.mock import patch

import app as server


class TestLongNardiGameplay(unittest.TestCase):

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

    def read_events(self, client):
        return client.get_received()

    def find_event(self, events, name):
        for event in events:
            if event["name"] == name:
                return event["args"][0]

        return None

    def start_game(self):
        white = self.new_client()
        black = self.new_client()

        white.emit("create_game")

        created = self.find_event(
            self.read_events(white),
            "game_created"
        )

        self.assertIsNotNone(created)

        room_id = created["room_id"]

        black.emit("join_game", {"room_id": room_id})

        self.read_events(white)
        self.read_events(black)

        return white, black, room_id

    def get_current_player(self, white, black, room_id):
        turn = server.rooms[room_id]["game"]["turn"]

        if turn == "white":
            return white, black

        return black, white

    def test_opening_position_has_legal_moves(self):
        white, black, room_id = self.start_game()

        game = server.rooms[room_id]["game"]

        self.assertEqual(game["status"], "playing")
        self.assertIn(game["turn"], ("white", "black"))
        self.assertTrue(game["dice"])

        moves = server.get_allowed_first_moves(
            game,
            game["turn"]
        )

        self.assertTrue(moves)

    def test_legal_move_is_synchronized(self):
        white, black, room_id = self.start_game()

        current, opponent = self.get_current_player(
            white,
            black,
            room_id
        )

        game = server.rooms[room_id]["game"]
        player = game["turn"]

        moves = server.get_allowed_first_moves(game, player)
        self.assertTrue(moves)

        move = moves[0]

        current.emit(
            "move_checker",
            {
                "from": move["from"],
                "die": move["die"]
            }
        )

        current_state = self.find_event(
            self.read_events(current),
            "game_state"
        )

        opponent_state = self.find_event(
            self.read_events(opponent),
            "game_state"
        )

        self.assertIsNotNone(current_state)
        self.assertIsNotNone(opponent_state)

        self.assertEqual(
            current_state["game"]["board"],
            opponent_state["game"]["board"]
        )

        self.assertEqual(
            current_state["game"]["board"],
            server.rooms[room_id]["game"]["board"]
        )

    def test_opponent_cannot_move_out_of_turn(self):
        white, black, room_id = self.start_game()

        current, opponent = self.get_current_player(
            white,
            black,
            room_id
        )

        game = server.rooms[room_id]["game"]

        moves = server.get_allowed_first_moves(
            game,
            game["turn"]
        )

        self.assertTrue(moves)

        move = moves[0]

        opponent.emit(
            "move_checker",
            {
                "from": move["from"],
                "die": move["die"]
            }
        )

        error = self.find_event(
            self.read_events(opponent),
            "game_error"
        )

        self.assertIsNotNone(error)

        self.assertEqual(
            server.rooms[room_id]["game"]["turn"],
            game["turn"]
        )

    def test_invalid_move_is_rejected(self):
        white, black, room_id = self.start_game()

        current, opponent = self.get_current_player(
            white,
            black,
            room_id
        )

        current.emit(
            "move_checker",
            {
                "from": 0,
                "die": 9
            }
        )

        error = self.find_event(
            self.read_events(current),
            "game_error"
        )

        self.assertIsNotNone(error)

    def test_cannot_finish_turn_while_legal_moves_remain(self):
        white, black, room_id = self.start_game()

        current, opponent = self.get_current_player(
            white,
            black,
            room_id
        )

        old_turn = server.rooms[room_id]["game"]["turn"]

        current.emit("finish_turn")

        error = self.find_event(
            self.read_events(current),
            "game_error"
        )

        self.assertIsNotNone(error)

        self.assertEqual(
            server.rooms[room_id]["game"]["turn"],
            old_turn
        )

    def test_next_player_can_roll_after_turn_changes(self):
        white, black, room_id = self.start_game()

        current, opponent = self.get_current_player(
            white,
            black,
            room_id
        )

        old_turn = server.rooms[room_id]["game"]["turn"]

        # Имитируем ситуацию, когда у игрока не осталось
        # доступных ходов и он должен передать очередь.
        with patch.object(
            server.engine,
            "get_legal_turns",
            return_value=[]
        ):
            current.emit("finish_turn")

        self.read_events(current)
        self.read_events(opponent)

        game = server.rooms[room_id]["game"]

        self.assertNotEqual(game["turn"], old_turn)
        self.assertEqual(game["dice"], [])

        opponent.emit("roll_dice")

        current_state = self.find_event(
            self.read_events(current),
            "game_state"
        )

        opponent_state = self.find_event(
            self.read_events(opponent),
            "game_state"
        )

        self.assertIsNotNone(current_state)
        self.assertIsNotNone(opponent_state)

        self.assertTrue(
            server.rooms[room_id]["game"]["dice"]
        )

        self.assertEqual(
            current_state["game"]["dice"],
            opponent_state["game"]["dice"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
