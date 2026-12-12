
import random
import unittest

import game_engine as engine


class TestLongNardiSimulation(unittest.TestCase):

    def assert_board_integrity(self, game):
        self.assertEqual(
            len(game["board"]),
            engine.POINTS_COUNT
        )

        for index, point in enumerate(game["board"]):
            for player in engine.PLAYERS:
                count = point[player]

                self.assertIs(type(count), int)
                self.assertGreaterEqual(
                    count,
                    0,
                    f"Отрицательное количество шашек: "
                    f"точка {index + 1}, игрок {player}"
                )

        for player in engine.PLAYERS:
            on_board = sum(
                point[player]
                for point in game["board"]
            )

            off_board = game["off"][player]

            self.assertIs(type(off_board), int)
            self.assertGreaterEqual(off_board, 0)
            self.assertLessEqual(
                off_board,
                engine.CHECKERS_PER_PLAYER
            )

            total = on_board + off_board

            self.assertEqual(
                total,
                engine.CHECKERS_PER_PLAYER,
                f"Нарушен баланс шашек игрока {player}"
            )

    def test_random_games_preserve_checker_counts(self):
        for game_number in range(12):
            rng = random.Random(game_number)

            game, opening = engine.start_game()

            self.assert_board_integrity(game)

            for turn_number in range(40):
                if game["status"] != "playing":
                    break

                player = game["turn"]

                self.assertIn(player, engine.PLAYERS)

                if not game["dice"]:
                    game = engine.begin_turn(game, player)

                legal_turns = engine.get_legal_turns(
                    game,
                    player
                )

                self.assertTrue(
                    legal_turns,
                    f"Нет допустимых вариантов хода "
                    f"в партии {game_number}, "
                    f"ход {turn_number}"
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

            self.assertIn(
                game["status"],
                ("playing", "finished")
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
