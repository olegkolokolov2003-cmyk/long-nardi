
import os
import subprocess
import sys
import unittest
import textwrap


class TestLongNardiPersistence(unittest.TestCase):

    def test_server_restores_saved_rooms_on_startup(self):
        script = textwrap.dedent("""
            import os

            os.environ.setdefault(
                "SECRET_KEY",
                "test-secret-key-for-long-nardi-123456789"
            )

            from unittest.mock import patch
            import storage

            saved_rooms = {
                "RESTORE01": {
                    "players": {
                        "white": None,
                        "black": None
                    },
                    "player_tokens": {
                        "white": "saved-white-token",
                        "black": "saved-black-token"
                    },
                    "game": {
                        "status": "playing",
                        "turn": "white",
                        "dice": [3, 5],
                        "used_dice": [],
                        "board": [],
                        "off": {
                            "white": 0,
                            "black": 0
                        }
                    }
                },
                "RESTORE02": {
                    "players": {
                        "white": None,
                        "black": None
                    },
                    "player_tokens": {
                        "white": "another-white-token",
                        "black": "another-black-token"
                    },
                    "game": {
                        "status": "waiting",
                        "turn": None,
                        "dice": [],
                        "used_dice": [],
                        "board": [],
                        "off": {
                            "white": 0,
                            "black": 0
                        }
                    }
                }
            }

            with patch.object(
                storage,
                "initialize_database"
            ), patch.object(
                storage,
                "load_rooms",
                return_value=saved_rooms
            ):
                import app

            assert set(app.rooms.keys()) == {
                "RESTORE01",
                "RESTORE02"
            }

            playing_room = app.rooms["RESTORE01"]

            assert playing_room["game"]["status"] == "playing"
            assert playing_room["game"]["turn"] == "white"
            assert playing_room["game"]["dice"] == [3, 5]
            assert playing_room["game"]["used_dice"] == []

            assert playing_room["player_tokens"]["white"] == (
                "saved-white-token"
            )
            assert playing_room["player_tokens"]["black"] == (
                "saved-black-token"
            )

            waiting_room = app.rooms["RESTORE02"]

            assert waiting_room["game"]["status"] == "waiting"
            assert waiting_room["player_tokens"]["white"] == (
                "another-white-token"
            )

            for room in app.rooms.values():
                assert room["players"]["white"] is None
                assert room["players"]["black"] is None

            assert app.sid_to_room == {}

            print("Saved games restored successfully.")
        """)

        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            env=os.environ.copy()
        )

        self.assertEqual(
            result.returncode,
            0,
            msg=result.stdout + result.stderr
        )

        self.assertIn(
            "Saved games restored successfully.",
            result.stdout
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
