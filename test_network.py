
import unittest
from copy import deepcopy
from unittest.mock import patch

import app as server


class TestLongNardiNetwork(unittest.TestCase):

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

    def find_event(self, client, event_name):
        events = client.get_received()

        for event in events:
            if event["name"] == event_name:
                return event["args"][0]

        return None

    def test_create_game(self):
        client = self.new_client()

        client.emit("create_game")

        result = self.find_event(client, "game_created")

        self.assertIsNotNone(result)
        self.assertEqual(len(result["room_id"]), 8)
        self.assertEqual(result["player"], "white")
        self.assertTrue(result["player_token"])
        self.assertIn(result["room_id"], server.rooms)

    def test_second_player_can_join(self):
        first = self.new_client()
        second = self.new_client()

        first.emit("create_game")

        created = self.find_event(first, "game_created")
        room_id = created["room_id"]

        second.emit("join_game", {"room_id": room_id})

        joined = self.find_event(second, "game_joined")

        self.assertIsNotNone(joined)
        self.assertEqual(joined["player"], "black")

        first_joined = self.find_event(first, "game_joined")

        self.assertIsNotNone(first_joined)
        self.assertEqual(first_joined["player"], "white")

        self.assertEqual(
            server.rooms[room_id]["game"]["status"],
            "playing"
        )

    def test_invalid_room_code(self):
        client = self.new_client()

        client.emit("join_game", {"room_id": "INVALID"})

        error = self.find_event(client, "game_error")

        self.assertIsNotNone(error)

    def test_invalid_reconnect_token(self):
        first = self.new_client()
        second = self.new_client()

        first.emit("create_game")

        created = self.find_event(first, "game_created")
        room_id = created["room_id"]

        saved_room = deepcopy(server.rooms[room_id])
        saved_mapping = deepcopy(server.sid_to_room)

        second.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": "wrong-token"
            }
        )

        error = self.find_event(second, "game_error")

        self.assertIsNotNone(error)
        self.assertEqual(server.rooms[room_id], saved_room)
        self.assertEqual(server.sid_to_room, saved_mapping)

    def test_player_can_reconnect(self):
        first = self.new_client()

        first.emit("create_game")

        created = self.find_event(first, "game_created")

        room_id = created["room_id"]
        token = created["player_token"]

        first.disconnect()

        reconnect = self.new_client()

        reconnect.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": token
            }
        )

        result = self.find_event(reconnect, "game_rejoined")

        self.assertIsNotNone(result)
        self.assertEqual(result["room_id"], room_id)
        self.assertEqual(result["player"], "white")

        new_sid = server.rooms[room_id]["players"]["white"]

        self.assertIsNotNone(new_sid)
        self.assertEqual(
            server.sid_to_room.get(new_sid),
            room_id
        )

    def test_reconnect_preserves_game_state(self):
        first = self.new_client()
        second = self.new_client()

        first.emit("create_game")

        created = self.find_event(first, "game_created")
        room_id = created["room_id"]
        token = created["player_token"]

        second.emit("join_game", {"room_id": room_id})
        self.find_event(second, "game_joined")
        self.find_event(first, "game_joined")

        saved_game = deepcopy(server.rooms[room_id]["game"])

        first.disconnect()

        reconnect = self.new_client()

        reconnect.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": token
            }
        )

        result = self.find_event(reconnect, "game_rejoined")

        self.assertIsNotNone(result)
        self.assertEqual(
            server.rooms[room_id]["game"],
            saved_game
        )

    def test_two_players_complete_consecutive_turns_over_socket(self):
        white = self.new_client()
        black = self.new_client()

        white.emit("create_game")
        created = self.find_event(white, "game_created")
        self.assertIsNotNone(created)
        room_id = created["room_id"]

        black.emit("join_game", {"room_id": room_id})
        self.assertIsNotNone(self.find_event(black, "game_joined"))
        self.assertIsNotNone(self.find_event(white, "game_joined"))

        def drain_state_events():
            white_events = white.get_received()
            black_events = black.get_received()

            self.assertFalse(
                any(event["name"] == "game_error" for event in white_events)
            )
            self.assertFalse(
                any(event["name"] == "game_error" for event in black_events)
            )
            self.assertTrue(
                any(event["name"] == "game_state" for event in white_events)
            )
            self.assertTrue(
                any(event["name"] == "game_state" for event in black_events)
            )

        def complete_turn(player, client):
            while True:
                game = server.rooms[room_id]["game"]
                self.assertEqual(game["turn"], player)

                moves = server.get_allowed_first_moves(game, player)
                if not moves:
                    break

                move = moves[0]
                client.emit(
                    "move_checker",
                    {
                        "from": move["from"],
                        "die": move["die"]
                    }
                )

                drain_state_events()

            client.emit("finish_turn")
            drain_state_events()

        game = server.rooms[room_id]["game"]
        first_player = game["turn"]
        first_client = white if first_player == server.WHITE else black
        second_player = server.BLACK if first_player == server.WHITE else server.WHITE
        second_client = black if second_player == server.BLACK else white

        complete_turn(first_player, first_client)

        game = server.rooms[room_id]["game"]
        self.assertEqual(game["turn"], second_player)
        self.assertEqual(game["dice"], [])

        second_client.emit("roll_dice")
        drain_state_events()

        game = server.rooms[room_id]["game"]
        self.assertTrue(game["dice"])
        self.assertEqual(game["turn"], second_player)

        complete_turn(second_player, second_client)

        game = server.rooms[room_id]["game"]
        self.assertEqual(game["turn"], first_player)
        self.assertEqual(game["dice"], [])
        self.assertEqual(game["used_dice"], [])

        for player in server.engine.PLAYERS:
            on_board = sum(point[player] for point in game["board"])
            self.assertEqual(
                on_board + game["off"][player],
                server.engine.CHECKERS_PER_PLAYER
            )

    def test_player_cannot_join_same_connection_twice(self):
        client = self.new_client()

        client.emit("create_game")
        self.find_event(client, "game_created")

        client.emit("create_game")

        error = self.find_event(client, "game_error")

        self.assertIsNotNone(error)


if __name__ == "__main__":
    unittest.main(verbosity=2)
