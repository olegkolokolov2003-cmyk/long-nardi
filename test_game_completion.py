
import unittest
from unittest.mock import patch

import game_engine as engine


class TestLongNardiGameCompletion(unittest.TestCase):

    def make_bearing_off_game(self, player):
        game = engine.new_game()

        game["status"] = "playing"
        game["turn"] = player
        game["dice"] = [1]
        game["used_dice"] = []
        game["head_moves"] = 0

        opponent = engine.get_opponent(player)

        game["board"] = [
            {engine.WHITE: 0, engine.BLACK: 0}
            for _ in range(engine.POINTS_COUNT)
        ]

        game["off"] = {
            engine.WHITE: 0,
            engine.BLACK: 0
        }

        game["board"][engine.HEADS[player] - 1][player] = 15
        game["board"][engine.HEADS[opponent] - 1][opponent] = 15

        game["board"][engine.HEADS[player] - 1][player] = 0

        home_point = 1 if player == engine.WHITE else 13

        game["board"][home_point - 1][player] = 1
        game["off"][player] = 14

        return game, home_point

    def test_bearing_off_last_checker_finishes_game(self):
        for player in engine.PLAYERS:
            with self.subTest(player=player):
                game, point = self.make_bearing_off_game(player)

                result = engine.move_checker(
                    game,
                    player,
                    point,
                    1
                )

                self.assertEqual(result["status"], "finished")
                self.assertEqual(result["winner"], player)
                self.assertEqual(result["off"][player], 15)

    def test_finished_game_has_no_legal_moves(self):
        game = engine.new_game()

        game["status"] = "finished"
        game["winner"] = engine.WHITE
        game["turn"] = engine.WHITE
        game["dice"] = [1, 2]

        self.assertEqual(
            engine.get_legal_turns(game, engine.WHITE),
            []
        )

    def test_move_after_victory_is_rejected(self):
        game, point = self.make_bearing_off_game(engine.WHITE)

        result = engine.move_checker(
            game,
            engine.WHITE,
            point,
            1
        )

        with self.assertRaises(ValueError):
            engine.move_checker(
                result,
                engine.WHITE,
                point,
                1
            )

    def test_winner_is_not_changed_after_game_finishes(self):
        game, point = self.make_bearing_off_game(engine.WHITE)

        result = engine.move_checker(
            game,
            engine.WHITE,
            point,
            1
        )

        self.assertEqual(result["winner"], engine.WHITE)
        self.assertEqual(result["status"], "finished")

    def test_change_turn_is_rejected_after_game_finishes(self):
        game = engine.new_game()

        game["status"] = "finished"
        game["winner"] = engine.BLACK
        game["turn"] = engine.BLACK
        game["dice"] = [1]
        game["used_dice"] = []

        with self.assertRaises(ValueError):
            engine.change_turn(game)

    def test_start_game_creates_valid_opening(self):
        game, opening = engine.start_game()

        self.assertEqual(game["status"], "playing")
        self.assertIn(game["turn"], engine.PLAYERS)
        self.assertEqual(game["turn"], opening["first_player"])
        self.assertEqual(len(game["dice"]), 2)
        self.assertNotEqual(opening["white"], opening["black"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
