
import unittest
from copy import deepcopy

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

        home_point = 1 if player == engine.WHITE else 13

        game["board"][engine.HEADS[opponent] - 1][opponent] = 15
        game["board"][home_point - 1][player] = 1
        game["off"][player] = 14

        return game, home_point

    def test_bearing_off_last_checker_finishes_game(self):
        for player in engine.PLAYERS:
            with self.subTest(player=player):
                game, point = self.make_bearing_off_game(player)

                result = engine.move_checker(
                    game, player, point, 1
                )

                self.assertEqual(result["status"], "finished")
                self.assertEqual(result["winner"], player)
                self.assertEqual(result["off"][player], 15)

    def test_winning_move_clears_unused_dice(self):
        for player in engine.PLAYERS:
            with self.subTest(player=player):
                game, point = self.make_bearing_off_game(player)
                game["dice"] = [1, 4]

                result = engine.move_checker(
                    game, player, point, 1
                )

                self.assertEqual(result["status"], "finished")
                self.assertEqual(result["winner"], player)
                self.assertEqual(result["dice"], [])
                self.assertEqual(result["used_dice"], [1])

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
            game, engine.WHITE, point, 1
        )

        with self.assertRaises(ValueError):
            engine.move_checker(
                result, engine.WHITE, point, 1
            )

    def test_winner_is_not_changed_after_game_finishes(self):
        game, point = self.make_bearing_off_game(engine.WHITE)

        result = engine.move_checker(
            game, engine.WHITE, point, 1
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
        self.assertIn(len(game["dice"]), (2, 4))
        if len(game["dice"]) == 4:
            self.assertEqual(len(set(game["dice"])), 1)
        self.assertNotEqual(opening["white"], opening["black"])

    def test_bearing_off_preserves_total_checkers(self):
        for player in engine.PLAYERS:
            with self.subTest(player=player):
                game, point = self.make_bearing_off_game(player)

                result = engine.move_checker(
                    game, player, point, 1
                )

                self.assertEqual(
                    result["off"][player],
                    engine.CHECKERS_PER_PLAYER
                )

                self.assertEqual(
                    sum(p[player] for p in result["board"])
                    + result["off"][player],
                    engine.CHECKERS_PER_PLAYER
                )

    def test_bearing_off_does_not_change_original_game(self):
        game, point = self.make_bearing_off_game(engine.WHITE)
        original = deepcopy(game)

        engine.move_checker(game, engine.WHITE, point, 1)

        self.assertEqual(game, original)

    def test_game_is_finished_only_after_all_checkers_are_off(self):
        game = engine.new_game()
        game["status"] = "playing"
        game["turn"] = engine.WHITE
        game["dice"] = [1]
        game["used_dice"] = []

        game["board"] = [
            {engine.WHITE: 0, engine.BLACK: 0}
            for _ in range(engine.POINTS_COUNT)
        ]

        game["off"] = {
            engine.WHITE: 14,
            engine.BLACK: 0
        }

        game["board"][0][engine.WHITE] = 1
        game["board"][11][engine.BLACK] = 15

        result = engine.move_checker(
            game, engine.WHITE, 1, 1
        )

        self.assertEqual(result["status"], "finished")
        self.assertEqual(result["off"][engine.WHITE], 15)

    def test_finished_game_rejects_turn_start(self):
        game = engine.new_game()
        game["status"] = "finished"
        game["winner"] = engine.WHITE
        game["turn"] = engine.WHITE

        with self.assertRaises(ValueError):
            engine.begin_turn(game, engine.WHITE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
