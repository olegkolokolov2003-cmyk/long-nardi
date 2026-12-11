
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

            saved_room = {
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
                    "board": [],
                    "off": {
                        "white": 0,
                        "black": 0
                    }
                }
            }

            with patch.object(
                storage,
                "initialize_database"
            ), patch.object(
                storage,
                "load_rooms",
                return_value={"RESTORE01": saved_room}
            ):
                import app

            assert "RESTORE01" in app.rooms

            room = app.rooms["RESTORE01"]

            assert room["game"]["status"] == "playing"
            assert room["game"]["dice"] == [3, 5]
            assert room["player_tokens"]["white"] == (
                "saved-white-token"
            )
            assert room["player_tokens"]["black"] == (
                "saved-black-token"
            )

            print("Saved game restored successfully.")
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
            "Saved game restored successfully.",
            result.stdout
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
