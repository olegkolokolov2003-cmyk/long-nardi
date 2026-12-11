
import unittest
from unittest.mock import patch

import game_engine as engine


class TestNewGame(unittest.TestCase):

    def test_initial_position_has_15_checkers(self):
        game = engine.new_game()

        self.assertEqual(
            game["board"][engine.HEADS[engine.WHITE] - 1][engine.WHITE],
            15
        )
        self.assertEqual(
            game["board"][engine.HEADS[engine.BLACK] - 1][engine.BLACK],
            15
        )

    def test_initial_state(self):
        game = engine.new_game()

        self.assertEqual(game["status"], "opening")
        self.assertIsNone(game["turn"])
        self.assertEqual(game["dice"], [])
        self.assertEqual(game["off"][engine.WHITE], 0)
        self.assertEqual(game["off"][engine.BLACK], 0)


class TestDice(unittest.TestCase):

    def test_normal_dice(self):
        with patch.object(engine, "roll_die", side_effect=[2, 5]):
            self.assertEqual(engine.roll_dice(), [2, 5])

    def test_double_dice(self):
        with patch.object(engine, "roll_die", side_effect=[4, 4]):
            self.assertEqual(engine.roll_dice(), [4, 4, 4, 4])

    def test_opening_roll_selects_higher_die(self):
        with patch.object(engine, "roll_die", side_effect=[6, 2]):
            result = engine.opening_roll()

        self.assertEqual(result["first_player"], engine.WHITE)
        self.assertEqual(result["dice"], [6, 2])

    def test_equal_opening_roll_is_repeated(self):
        with patch.object(
            engine,
            "roll_die",
            side_effect=[3, 3, 5, 2]
        ):
            result = engine.opening_roll()

        self.assertEqual(result["first_player"], engine.WHITE)
        self.assertEqual(result["dice"], [5, 2])


class TestMovement(unittest.TestCase):

    def setUp(self):
        self.game = engine.new_game()
        self.game["status"] = "playing"
        self.game["turn"] = engine.WHITE
        self.game["dice"] = [1, 2]

    def test_white_destination(self):
        self.assertEqual(
            engine.get_destination(engine.WHITE, 12, 1),
            11
        )

    def test_black_destination(self):
        self.assertEqual(
            engine.get_destination(engine.BLACK, 24, 1),
            23
        )

    def test_checker_can_move(self):
        self.assertTrue(
            engine.can_move(self.game, engine.WHITE, 12, 1)
        )

    def test_move_changes_position(self):
        result = engine.move_checker(
            self.game,
            engine.WHITE,
            12,
            1
        )

        self.assertEqual(result["board"][11][engine.WHITE], 14)
        self.assertEqual(result["board"][10][engine.WHITE], 1)

    def test_move_consumes_die(self):
        result = engine.move_checker(
            self.game,
            engine.WHITE,
            12,
            1
        )

        self.assertEqual(result["dice"], [2])
        self.assertEqual(result["used_dice"], [1])

    def test_cannot_land_on_opponent(self):
        self.game["board"][10][engine.BLACK] = 1

        self.assertFalse(
            engine.can_move(self.game, engine.WHITE, 12, 1)
        )

    def test_cannot_move_opponents_checker(self):
        self.assertFalse(
            engine.can_move(self.game, engine.WHITE, 24, 1)
        )

    def test_cannot_use_missing_die(self):
        self.assertFalse(
            engine.can_move(self.game, engine.WHITE, 12, 6)
        )

    def test_wrong_player_cannot_move(self):
        self.assertFalse(
            engine.can_move(self.game, engine.BLACK, 24, 1)
        )

    def test_head_can_only_be_used_once(self):
        first = engine.move_checker(
            self.game,
            engine.WHITE,
            12,
            1
        )

        self.assertFalse(
            engine.can_move(first, engine.WHITE, 12, 2)
        )


class TestHomeAndBearingOff(unittest.TestCase):

    def setUp(self):
        self.game = engine.new_game()
        self.game["status"] = "playing"
        self.game["turn"] = engine.WHITE
        self.game["dice"] = [1]

        # Все белые шашки находятся в домашней зоне.
        self.game["board"] = [
            {engine.WHITE: 0, engine.BLACK: 0}
            for _ in range(24)
        ]
        self.game["board"][12][engine.WHITE] = 15

    def test_all_checkers_in_home(self):
        self.assertTrue(
            engine.all_in_home(self.game, engine.WHITE)
        )

    def test_checker_can_be_borne_off(self):
        self.assertTrue(
            engine.can_bear_off(
                self.game,
                engine.WHITE,
                13,
                1
            )
        )

    def test_bearing_off_increases_off_count(self):
        result = engine.move_checker(
            self.game,
            engine.WHITE,
            13,
            1
        )

        self.assertEqual(result["off"][engine.WHITE], 1)
        self.assertEqual(result["board"][12][engine.WHITE], 14)

    def test_cannot_bear_off_before_all_checkers_reach_home(self):
        self.game["board"][0][engine.WHITE] = 1
        self.game["board"][12][engine.WHITE] = 14

        self.assertFalse(
            engine.can_bear_off(
                self.game,
                engine.WHITE,
                13,
                1
            )
        )


class TestGameFlow(unittest.TestCase):

    def test_opponent(self):
        self.assertEqual(
            engine.get_opponent(engine.WHITE),
            engine.BLACK
        )
        self.assertEqual(
            engine.get_opponent(engine.BLACK),
            engine.WHITE
        )

    def test_invalid_player(self):
        with self.assertRaises(ValueError):
            engine.get_opponent("unknown")

    def test_invalid_move_raises_error(self):
        game = engine.new_game()

        with self.assertRaises(ValueError):
            engine.move_checker(
                game,
                engine.WHITE,
                12,
                1
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)

