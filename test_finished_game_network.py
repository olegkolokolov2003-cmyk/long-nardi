
import unittest
from copy import deepcopy
from unittest.mock import patch

import app as server


class TestFinishedGameNetwork(unittest.TestCase):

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
        for event in client.get_received():
            if event["name"] == event_name:
                return event["args"][0]

        return None

    def start_game(self):
        white = self.new_client()
        black = self.new_client()

        white.emit("create_game")

        created = self.find_event(white, "game_created")
        self.assertIsNotNone(created)

        room_id = created["room_id"]

        black.emit("join_game", {"room_id": room_id})

        self.find_event(white, "game_joined")
        self.find_event(black, "game_joined")

        return white, black, room_id

    def finish_game(self, room_id):
        game = server.rooms[room_id]["game"]

        game["status"] = "finished"
        game["winner"] = server.WHITE
        game["dice"] = []
        game["used_dice"] = []

        server.broadcast_state(room_id)

    def test_both_players_receive_finished_game(self):
        white, black, room_id = self.start_game()

        self.finish_game(room_id)

        for client in (white, black):
            state = self.find_event(client, "game_state")

            self.assertIsNotNone(state)
            self.assertEqual(state["game"]["status"], "finished")
            self.assertEqual(state["game"]["winner"], server.WHITE)
            self.assertEqual(state["game"]["legal_moves"], [])

    def test_finished_game_rejects_all_game_actions(self):
        white, black, room_id = self.start_game()

        self.finish_game(room_id)

        game_before = deepcopy(
            server.rooms[room_id]["game"]
        )

        for client in (white, black):
            for event_name, payload in (
                ("roll_dice", None),
                ("move_checker", {"from": 12, "die": 1}),
                ("finish_turn", None)
            ):
                with self.subTest(event=event_name):
                    client.emit(event_name, payload)

                    error = self.find_event(
                        client,
                        "game_error"
                    )

                    self.assertIsNotNone(
                        error,
                        f"{event_name} должен быть отклонён"
                    )

                    self.assertEqual(
                        server.rooms[room_id]["game"],
                        game_before
                    )

    def test_finished_game_does_not_change_after_broadcast(self):
        white, black, room_id = self.start_game()

        self.finish_game(room_id)

        game_before = deepcopy(
            server.rooms[room_id]["game"]
        )

        server.broadcast_state(room_id)

        self.assertEqual(
            server.rooms[room_id]["game"],
            game_before
        )

    def test_repeated_actions_cannot_change_finished_game(self):
        white, black, room_id = self.start_game()

        self.finish_game(room_id)

        game_before = deepcopy(
            server.rooms[room_id]["game"]
        )

        for client in (white, black):
            for _ in range(3):
                client.emit("roll_dice")
                client.emit(
                    "move_checker",
                    {"from": 12, "die": 1}
                )
                client.emit("finish_turn")

        self.assertEqual(
            server.rooms[room_id]["game"],
            game_before
        )

        self.assertEqual(
            server.rooms[room_id]["game"]["winner"],
            server.WHITE
        )
        self.assertEqual(
            server.rooms[room_id]["game"]["status"],
            "finished"
        )

    def test_disconnect_does_not_change_finished_result(self):
        white, black, room_id = self.start_game()

        self.finish_game(room_id)

        game_before = deepcopy(
            server.rooms[room_id]["game"]
        )

        white.disconnect()

        self.assertEqual(
            server.rooms[room_id]["game"],
            game_before
        )

        self.assertEqual(
            server.rooms[room_id]["game"]["status"],
            "finished"
        )

        self.assertEqual(
            server.rooms[room_id]["game"]["winner"],
            server.WHITE
        )

    def test_finished_game_result_remains_after_reconnect(self):
        white, black, room_id = self.start_game()

        white_token = server.rooms[room_id]["player_tokens"]["white"]

        self.finish_game(room_id)

        game_before = deepcopy(
            server.rooms[room_id]["game"]
        )

        white.disconnect()

        replacement = self.new_client()

        replacement.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": white_token
            }
        )

        result = self.find_event(replacement, "game_rejoined")

        self.assertIsNotNone(result)

        self.assertEqual(
            server.rooms[room_id]["game"],
            game_before
        )

        self.assertEqual(
            server.rooms[room_id]["game"]["status"],
            "finished"
        )

        self.assertEqual(
            server.rooms[room_id]["game"]["winner"],
            server.WHITE
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

