
import unittest
from copy import deepcopy
from unittest.mock import patch

import app as server
import game_engine as engine
import storage


class TestLongNardiDataIntegrity(unittest.TestCase):

    def setUp(self):
        server.rooms.clear()
        server.sid_to_room.clear()

        self.save_patcher = patch(
            "app.storage.save_room",
            return_value=None
        )
        self.save_patcher.start()
        self.addCleanup(self.save_patcher.stop)

    def test_initial_board_has_exactly_fifteen_checkers(self):
        game = engine.new_game()

        white_total = sum(
            point.get(engine.WHITE, 0)
            for point in game["board"]
        )

        black_total = sum(
            point.get(engine.BLACK, 0)
            for point in game["board"]
        )

        self.assertEqual(white_total, 15)
        self.assertEqual(black_total, 15)

    def test_board_always_has_twenty_four_points(self):
        game = engine.new_game()

        self.assertEqual(
            len(game["board"]),
            engine.POINTS_COUNT
        )

    def test_initial_off_counts_are_zero(self):
        game = engine.new_game()

        self.assertEqual(game["off"][engine.WHITE], 0)
        self.assertEqual(game["off"][engine.BLACK], 0)

    def test_public_state_does_not_expose_player_tokens(self):
        room = {
            "players": {
                "white": "white-sid",
                "black": "black-sid"
            },
            "player_tokens": {
                "white": "secret-white",
                "black": "secret-black"
            },
            "game": engine.new_game()
        }

        public_state = server.public_game_state(room["game"])

        self.assertNotIn("player_tokens", public_state)
        self.assertNotIn("secret-white", str(public_state))
        self.assertNotIn("secret-black", str(public_state))

    def test_public_state_is_independent_copy(self):
        game = engine.new_game()

        public_state = server.public_game_state(game)

        public_state["board"][0][engine.WHITE] = 999

        self.assertNotEqual(
            game["board"][0][engine.WHITE],
            999
        )

    def test_corrupted_room_is_skipped_during_loading(self):
        valid_room = {
            "players": {
                "white": None,
                "black": None
            },
            "player_tokens": {
                "white": "white-token",
                "black": "black-token"
            },
            "game": engine.new_game()
        }

        invalid_room = {
            "players": {
                "white": None,
                "black": None
            },
            "game": engine.new_game()
        }

        with patch("storage.get_connection") as mock_connection:
            connection = mock_connection.return_value.__enter__.return_value

            connection.execute.return_value.fetchall.return_value = [
                {
                    "room_id": "VALID001",
                    "room_data": deepcopy(valid_room)
                },
                {
                    "room_id": "BROKEN01",
                    "room_data": invalid_room
                }
            ]

            rooms = storage.load_rooms()

        self.assertIn("VALID001", rooms)
        self.assertNotIn("BROKEN01", rooms)

    def test_loaded_room_does_not_restore_socket_ids(self):
        room = {
            "players": {
                "white": "old-white-sid",
                "black": "old-black-sid"
            },
            "player_tokens": {
                "white": "white-token",
                "black": "black-token"
            },
            "game": engine.new_game()
        }

        with patch("storage.get_connection") as mock_connection:
            connection = mock_connection.return_value.__enter__.return_value

            connection.execute.return_value.fetchall.return_value = [
                {
                    "room_id": "ROOM0001",
                    "room_data": room
                }
            ]

            rooms = storage.load_rooms()

        self.assertIsNone(rooms["ROOM0001"]["players"]["white"])
        self.assertIsNone(rooms["ROOM0001"]["players"]["black"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
