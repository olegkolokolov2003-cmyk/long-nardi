
import random
import unittest

import game_engine as engine


class TestLongNardiSimulation(unittest.TestCase):

    def assert_board_integrity(self, game):
        self.assertEqual(
            len(game["board"]),
            engine.POINTS_COUNT
        )

        for player in engine.PLAYERS:
            on_board = sum(
                point[player]
                for point in game["board"]
            )

            total = on_board + game["off"][player]

            self.assertEqual(
                total,
                engine.CHECKERS_PER_PLAYER,
                f"Нарушен баланс шашек игрока {player}"
            )

            self.assertGreaterEqual(game["off"][player], 0)
            self.assertLessEqual(
                game["off"][player],
                engine.CHECKERS_PER_PLAYER
            )

    def test_random_games_preserve_checker_counts(self):
        for game_number in range(8):
            rng = random.Random(game_number)

            game, opening = engine.start_game()

            self.assert_board_integrity(game)

            for turn_number in range(25):
                if game["status"] != "playing":
                    break

                player = game["turn"]

                if not game["dice"]:
                    game = engine.begin_turn(game, player)

                legal_turns = engine.get_legal_turns(
                    game,
                    player
                )

                self.assertTrue(
                    legal_turns,
                    f"Нет допустимых ходов в партии {game_number}"
                )

                sequence = rng.choice(legal_turns)

                if not sequence:
                    game = engine.change_turn(game)
                    self.assert_board_integrity(game)
                    continue

                for move in sequence:
                    game = engine.move_checker(
                        game,
                        player,
                        move["from"],
                        move["die"]
                    )

                    self.assert_board_integrity(game)

                    if game["status"] == "finished":
                        break

                if game["status"] == "playing":
                    game = engine.change_turn(game)

                self.assert_board_integrity(game)


if __name__ == "__main__":
    unittest.main(verbosity=2)
