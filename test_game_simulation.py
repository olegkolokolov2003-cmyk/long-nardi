
import unittest

import game_engine as engine


class TestLongNardiSimulation(unittest.TestCase):

    def assert_board_integrity(self, game):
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

        self.assertEqual(
            len(game["board"]),
            engine.POINTS_COUNT
        )

    def test_many_random_games_preserve_checker_counts(self):
        for game_number in range(100):
            game, opening = engine.start_game()

            self.assert_board_integrity(game)

            turns = 0

            while game["status"] == "playing" and turns < 1000:
                player = game["turn"]

                if not game["dice"]:
                    game = engine.begin_turn(game, player)

                legal_turns = engine.get_legal_turns(
                    game,
                    player
                )

                if not legal_turns:
                    self.fail(
                        f"Нет допустимых последовательностей ходов "
                        f"в партии {game_number}"
                    )

                sequence = legal_turns[0]

                if not sequence:
                    game = engine.change_turn(game)
                    turns += 1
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

                turns += 1
                self.assert_board_integrity(game)

            self.assertLess(
                turns,
                1000,
                f"Партия {game_number} не завершилась за 1000 ходов"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
