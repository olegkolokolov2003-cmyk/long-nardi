
import unittest
from copy import deepcopy
from unittest.mock import patch, MagicMock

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

    def make_valid_room(self):
        return {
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

    def mock_loaded_rooms(self, rows):
        connection_context = MagicMock()
        connection = MagicMock()

        connection_context.__enter__.return_value = connection
        connection.execute.return_value.fetchall.return_value = rows

        return patch(
            "storage.get_connection",
            return_value=connection_context
        )

    def test_initial_board_has_exactly_fifteen_checkers(self):
        game = engine.new_game()

        for player in engine.PLAYERS:
            total = sum(
                point.get(player, 0)
                for point in game["board"]
            )

            self.assertEqual(
                total + game["off"][player],
                engine.CHECKERS_PER_PLAYER
            )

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

    def test_initial_checker_counts_are_valid(self):
        game = engine.new_game()

        for point in game["board"]:
            for player in engine.PLAYERS:
                self.assertIs(type(point[player]), int)
                self.assertGreaterEqual(point[player], 0)

        for player in engine.PLAYERS:
            self.assertGreaterEqual(game["off"][player], 0)
            self.assertLessEqual(
                game["off"][player],
                engine.CHECKERS_PER_PLAYER
            )

    def test_public_state_does_not_expose_player_tokens(self):
        room = self.make_valid_room()

        public_state = server.public_game_state(room["game"])

        self.assertNotIn("player_tokens", public_state)
        self.assertNotIn("white-token", str(public_state))
        self.assertNotIn("black-token", str(public_state))

    def test_public_state_is_independent_copy(self):
        game = engine.new_game()
        original_game = deepcopy(game)

        public_state = server.public_game_state(game)

        public_state["board"][0][engine.WHITE] = 999
        public_state["off"][engine.BLACK] = 999
        public_state["dice"].append(6)

        self.assertEqual(game, original_game)

    def test_corrupted_room_without_tokens_is_skipped(self):
        valid_room = self.make_valid_room()

        invalid_room = {
            "players": {
                "white": None,
                "black": None
            },
            "game": engine.new_game()
        }

        rows = [
            {
                "room_id": "VALID001",
                "room_data": deepcopy(valid_room)
            },
            {
                "room_id": "BROKEN01",
                "room_data": invalid_room
            }
        ]

        with self.mock_loaded_rooms(rows):
            rooms = storage.load_rooms()

        self.assertIn("VALID001", rooms)
        self.assertNotIn("BROKEN01", rooms)

    def test_room_with_invalid_game_is_skipped(self):
        valid_room = self.make_valid_room()

        invalid_room = self.make_valid_room()
        invalid_room["game"] = None

        rows = [
            {
                "room_id": "VALID001",
                "room_data": valid_room
            },
            {
                "room_id": "BROKEN01",
                "room_data": invalid_room
            }
        ]

        with self.mock_loaded_rooms(rows):
            rooms = storage.load_rooms()

        self.assertIn("VALID001", rooms)
        self.assertNotIn("BROKEN01", rooms)

    def test_invalid_json_room_is_skipped(self):
        valid_room = self.make_valid_room()

        rows = [
            {
                "room_id": "VALID001",
                "room_data": valid_room
            },
            {
                "room_id": "BROKEN01",
                "room_data": "{invalid json"
            }
        ]

        with self.mock_loaded_rooms(rows):
            rooms = storage.load_rooms()

        self.assertIn("VALID001", rooms)
        self.assertNotIn("BROKEN01", rooms)

    def test_loaded_room_does_not_restore_socket_ids(self):
        room = self.make_valid_room()

        room["players"] = {
            "white": "old-white-sid",
            "black": "old-black-sid"
        }

        rows = [
            {
                "room_id": "ROOM0001",
                "room_data": room
            }
        ]

        with self.mock_loaded_rooms(rows):
            rooms = storage.load_rooms()

        self.assertIsNone(rooms["ROOM0001"]["players"]["white"])
        self.assertIsNone(rooms["ROOM0001"]["players"]["black"])

    def test_saving_room_does_not_modify_original_data(self):
        self.save_patcher.stop()

        room = self.make_valid_room()

        room["players"] = {
            "white": "white-sid",
            "black": "black-sid"
        }

        original_room = deepcopy(room)

        connection_context = MagicMock()
        connection = MagicMock()

        connection_context.__enter__.return_value = connection

        with patch(
            "storage.get_connection",
            return_value=connection_context
        ) as mock_connection:
            storage.save_room("ROOM0001", room)

        self.assertEqual(room, original_room)
        mock_connection.assert_called_once()
        connection.execute.assert_called_once()

    def test_saved_room_does_not_contain_socket_ids(self):
        self.save_patcher.stop()

        room = self.make_valid_room()

        room["players"] = {
            "white": "white-sid",
            "black": "black-sid"
        }

        connection_context = MagicMock()
        connection = MagicMock()

        connection_context.__enter__.return_value = connection

        with patch(
            "storage.get_connection",
            return_value=connection_context
        ):
            storage.save_room("ROOM0001", room)

        saved_data = connection.execute.call_args.args[1][1]

        import json
        saved_room = json.loads(saved_data)

        self.assertIsNone(saved_room["players"]["white"])
        self.assertIsNone(saved_room["players"]["black"])

        self.assertEqual(
            saved_room["player_tokens"],
            room["player_tokens"]
        )

    def test_loaded_room_preserves_game_and_tokens(self):
        room = self.make_valid_room()
        original_game = deepcopy(room["game"])

        rows = [
            {
                "room_id": "ROOM0002",
                "room_data": deepcopy(room)
            }
        ]

        with self.mock_loaded_rooms(rows):
            loaded_rooms = storage.load_rooms()

        loaded_room = loaded_rooms["ROOM0002"]

        self.assertEqual(loaded_room["game"], original_game)
        self.assertEqual(
            loaded_room["player_tokens"],
            room["player_tokens"]
        )

    def test_one_corrupted_room_does_not_break_other_rooms(self):
        valid_room = self.make_valid_room()

        rows = [
            {
                "room_id": "BROKEN01",
                "room_data": None
            },
            {
                "room_id": "VALID001",
                "room_data": deepcopy(valid_room)
            },
            {
                "room_id": "BROKEN02",
                "room_data": "{not valid json"
            }
        ]

        with self.mock_loaded_rooms(rows):
            rooms = storage.load_rooms()

        self.assertEqual(list(rooms.keys()), ["VALID001"])

    def test_loaded_rooms_have_no_active_socket_mapping(self):
        room = self.make_valid_room()

        room["players"] = {
            "white": "old-white-sid",
            "black": "old-black-sid"
        }

        rows = [
            {
                "room_id": "ROOM0003",
                "room_data": room
            }
        ]

        with self.mock_loaded_rooms(rows):
            loaded_rooms = storage.load_rooms()

        self.assertEqual(
            loaded_rooms["ROOM0003"]["players"],
            {
                "white": None,
                "black": None
            }
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
