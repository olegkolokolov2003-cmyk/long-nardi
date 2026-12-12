
import json
import unittest
from copy import deepcopy
from unittest.mock import patch, MagicMock

import storage
import game_engine


class TestStorage(unittest.TestCase):

    def setUp(self):
        self.room = {
            "players": {"white": "socket-white", "black": "socket-black"},
            "player_tokens": {"white": "white-token", "black": "black-token"},
            "game": game_engine.new_game()
        }

    @patch("storage.get_connection")
    def test_save_room_clears_socket_connections(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        storage.save_room("ROOM1234", self.room)

        connection.execute.assert_called_once()

        args = connection.execute.call_args[0][1]
        saved_data = json.loads(args[1])

        self.assertIsNone(saved_data["players"]["white"])
        self.assertIsNone(saved_data["players"]["black"])
        self.assertEqual(
            saved_data["player_tokens"]["white"],
            "white-token"
        )
        self.assertEqual(
            saved_data["player_tokens"]["black"],
            "black-token"
        )

    @patch("storage.get_connection")
    def test_save_room_does_not_modify_original(self, mock_connection):
        from copy import deepcopy

        original = deepcopy(self.room)

        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        storage.save_room("ROOM1234", self.room)

        self.assertEqual(self.room, original)

    @patch("storage.get_connection")
    def test_load_rooms_skips_legacy_reversed_orientation(self, mock_connection):
        legacy_room = deepcopy(self.room)
        legacy_room["game"].pop("rules_version", None)

        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection
        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "OLDROOM1",
                "room_data": legacy_room
            }
        ]

        rooms = storage.load_rooms()

        self.assertNotIn("OLDROOM1", rooms)

    @patch("storage.get_connection")
    def test_load_rooms_restores_waiting_room(self, mock_connection):
        waiting_room = deepcopy(self.room)
        waiting_room["game"]["status"] = "waiting"

        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection
        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "ROOM1234",
                "room_data": waiting_room
            }
        ]

        rooms = storage.load_rooms()

        self.assertIn("ROOM1234", rooms)
        self.assertEqual(rooms["ROOM1234"]["game"]["status"], "waiting")
        self.assertIsNone(rooms["ROOM1234"]["players"]["white"])
        self.assertIsNone(rooms["ROOM1234"]["players"]["black"])

    @patch("storage.get_connection")
    def test_load_rooms_restores_room_data(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "ROOM1234",
                "room_data": self.room
            }
        ]

        rooms = storage.load_rooms()

        self.assertIn("ROOM1234", rooms)
        self.assertIsNone(rooms["ROOM1234"]["players"]["white"])
        self.assertIsNone(rooms["ROOM1234"]["players"]["black"])
        self.assertEqual(
            rooms["ROOM1234"]["game"]["dice"],
            self.room["game"]["dice"]
        )

    @patch("storage.get_connection")
    def test_save_and_load_preserves_mid_turn_state_after_restart(
        self,
        mock_connection
    ):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        game, _ = game_engine.start_game()
        player = game["turn"]
        legal_turns = game_engine.get_legal_turns(game, player)
        self.assertTrue(legal_turns)
        first_move = legal_turns[0][0]

        game = game_engine.move_checker(
            game,
            player,
            first_move["from"],
            first_move["die"]
        )

        room = {
            "players": {
                "white": "live-white-socket",
                "black": "live-black-socket"
            },
            "player_tokens": {
                "white": "white-reconnect-token",
                "black": "black-reconnect-token"
            },
            "game": game
        }

        self.assertTrue(storage.save_room("ROOM1234", room))

        saved_data = json.loads(
            connection.execute.call_args[0][1][1]
        )
        self.assertEqual(saved_data["game"], game)
        self.assertIsNone(saved_data["players"]["white"])
        self.assertIsNone(saved_data["players"]["black"])

        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "ROOM1234",
                "room_data": json.dumps(saved_data)
            }
        ]

        restored_rooms = storage.load_rooms()
        restored = restored_rooms["ROOM1234"]

        self.assertEqual(restored["game"], game)
        self.assertEqual(
            restored["player_tokens"],
            room["player_tokens"]
        )
        self.assertIsNone(restored["players"]["white"])
        self.assertIsNone(restored["players"]["black"])

    @patch("storage.get_connection")
    def test_load_rooms_accepts_json_string(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "ROOM1234",
                "room_data": json.dumps(self.room)
            }
        ]

        rooms = storage.load_rooms()

        self.assertIn("ROOM1234", rooms)
        self.assertEqual(
            rooms["ROOM1234"]["game"]["dice"],
            self.room["game"]["dice"]
        )

    @patch("storage.get_connection")
    def test_load_rooms_skips_room_without_tokens(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        invalid_room = {
            "players": {},
            "game": self.room["game"]
        }

        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "INVALID01",
                "room_data": invalid_room
            }
        ]

        rooms = storage.load_rooms()

        self.assertNotIn("INVALID01", rooms)

    @patch("storage.get_connection")
    def test_load_rooms_skips_room_without_game(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        invalid_room = {
            "players": {},
            "player_tokens": {
                "white": "white-token",
                "black": "black-token"
            }
        }

        connection.execute.return_value.fetchall.return_value = [
            {
                "room_id": "INVALID01",
                "room_data": invalid_room
            }
        ]

        rooms = storage.load_rooms()

        self.assertNotIn("INVALID01", rooms)

    @patch("storage.get_connection")
    def test_save_room_accepts_waiting_room(self, mock_connection):
        waiting_room = deepcopy(self.room)
        waiting_room["game"]["status"] = "waiting"

        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        self.assertTrue(
            storage.save_room("ROOM1234", waiting_room)
        )
        connection.execute.assert_called_once()

        saved_data = json.loads(
            connection.execute.call_args[0][1][1]
        )
        self.assertEqual(saved_data["game"]["status"], "waiting")
        self.assertIsNone(saved_data["players"]["white"])
        self.assertIsNone(saved_data["players"]["black"])

    @patch("storage.get_connection")
    def test_save_rejects_waiting_room_with_dice(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["game"]["status"] = "waiting"
        invalid["game"]["dice"] = [3, 5]

        with self.assertRaises(ValueError):
            storage.save_room("ROOM1234", invalid)

        mock_connection.assert_not_called()

    @patch("storage.get_connection")
    def test_save_rejects_incomplete_active_turn_dice(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["game"]["status"] = "playing"
        invalid["game"]["turn"] = game_engine.WHITE
        invalid["game"]["dice"] = [3]

        with self.assertRaises(ValueError):
            storage.save_room("ROOM1234", invalid)

        mock_connection.assert_not_called()

    @patch("storage.get_connection")
    def test_save_accepts_partially_used_double(self, mock_connection):
        valid = deepcopy(self.room)
        valid["game"]["status"] = "playing"
        valid["game"]["turn"] = game_engine.WHITE
        valid["game"]["dice"] = [4, 4, 4]
        valid["game"]["used_dice"] = [4]

        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        self.assertTrue(storage.save_room("ROOM1234", valid))
        connection.execute.assert_called_once()

    @patch("storage.get_connection")
    def test_save_rejects_three_total_active_dice(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["game"]["status"] = "playing"
        invalid["game"]["turn"] = game_engine.WHITE
        invalid["game"]["dice"] = [2, 5]
        invalid["game"]["used_dice"] = [3]

        with self.assertRaises(ValueError):
            storage.save_room("ROOM1234", invalid)

        mock_connection.assert_not_called()

    @patch("storage.get_connection")
    def test_save_rejects_malformed_double(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["game"]["status"] = "playing"
        invalid["game"]["turn"] = game_engine.WHITE
        invalid["game"]["dice"] = [4, 4, 4, 5]

        with self.assertRaises(ValueError):
            storage.save_room("ROOM1234", invalid)

        mock_connection.assert_not_called()

    @patch("storage.get_connection")
    def test_save_rejects_duplicate_non_double(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["game"]["status"] = "playing"
        invalid["game"]["turn"] = game_engine.WHITE
        invalid["game"]["dice"] = [3, 3]

        with self.assertRaises(ValueError):
            storage.save_room("ROOM1234", invalid)

        mock_connection.assert_not_called()

    @patch("storage.get_connection")
    def test_load_skips_incomplete_active_turn_dice(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["game"]["status"] = "playing"
        invalid["game"]["turn"] = game_engine.WHITE
        invalid["game"]["dice"] = [3]

        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection
        connection.execute.return_value.fetchall.return_value = [
            {"room_id": "INVALID01", "room_data": invalid}
        ]

        self.assertNotIn("INVALID01", storage.load_rooms())

    @patch("storage.get_connection")
    def test_delete_room(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        storage.delete_room("ROOM1234")

        connection.execute.assert_called_once_with(
            "DELETE FROM rooms WHERE room_id = %s",
            ("ROOM1234",)
        )

    @patch("storage.get_connection")
    def test_initialize_database_creates_rooms_table(self, mock_connection):
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection

        storage.initialize_database()

        connection.execute.assert_called_once()
        query = connection.execute.call_args[0][0]

        self.assertIn("CREATE TABLE IF NOT EXISTS rooms", query)

    @patch("storage.get_connection")
    def test_save_rejects_incomplete_board(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["game"]["board"].pop()
        with self.assertRaises(ValueError):
            storage.save_room("ROOM1234", invalid)
        mock_connection.assert_not_called()

    @patch("storage.get_connection")
    def test_save_rejects_oversized_player_token(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["player_tokens"]["white"] = "T" * 129

        with self.assertRaises(ValueError):
            storage.save_room("ROOM1234", invalid)

        mock_connection.assert_not_called()

    @patch("storage.get_connection")
    def test_load_skips_oversized_player_token(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["player_tokens"]["black"] = "T" * 129

        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection
        connection.execute.return_value.fetchall.return_value = [
            {"room_id": "ROOM1234", "room_data": invalid}
        ]

        self.assertNotIn("ROOM1234", storage.load_rooms())

    @patch("storage.get_connection")
    def test_save_rejects_wrong_checker_total(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["game"]["board"][11]["white"] -= 1
        with self.assertRaises(ValueError):
            storage.save_room("ROOM1234", invalid)
        mock_connection.assert_not_called()

    @patch("storage.get_connection")
    def test_load_skips_corrupted_checker_total(self, mock_connection):
        invalid = deepcopy(self.room)
        invalid["game"]["board"][11]["white"] -= 1
        connection = MagicMock()
        mock_connection.return_value.__enter__.return_value = connection
        connection.execute.return_value.fetchall.return_value = [
            {"room_id": "ROOM1234", "room_data": invalid}
        ]
        self.assertNotIn("ROOM1234", storage.load_rooms())

    @patch("storage.get_connection")
    def test_database_connection_error_is_propagated(self, mock_connection):
        mock_connection.side_effect = RuntimeError("Database unavailable")

        with self.assertRaises(RuntimeError):
            storage.load_rooms()


if __name__ == "__main__":
    unittest.main(verbosity=2)
