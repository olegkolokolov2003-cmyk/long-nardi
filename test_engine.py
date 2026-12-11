
import unittest

from game_engine import (
    WHITE,
    BLACK,
    CHECKERS_PER_PLAYER,
    new_game,
    start_game,
    roll_dice,
    get_opponent,
    get_destination,
    can_move,
    move_checker,
    all_in_home,
    can_bear_off,
)


def empty_playing_game():
    game = new_game()

    for point in game["board"]:
        point[WHITE] = 0
        point[BLACK] = 0

    game["turn"] = WHITE
    game["dice"] = [1, 2]
    game["used_dice"] = []
    game["head_moves"] = 1
    game["status"] = "playing"

    return game


class TestInitialGame(unittest.TestCase):

    def test_initial_position_has_15_checkers_each(self):
        game = new_game()

        white_total = sum(
            point[WHITE] for point in game["board"]
        )

        black_total = sum(
            point[BLACK] for point in game["board"]
        )

        self.assertEqual(white_total, 15)
        self.assertEqual(black_total, 15)

    def test_checkers_start_on_correct_heads(self):
        game = new_game()

        self.assertEqual(
            game["board"][11][WHITE],
            CHECKERS_PER_PLAYER,
        )

        self.assertEqual(
            game["board"][23][BLACK],
            CHECKERS_PER_PLAYER,
        )

    def test_new_game_has_opening_status(self):
        game = new_game()

        self.assertEqual(game["status"], "opening")
        self.assertIsNone(game["winner"])


class TestDice(unittest.TestCase):

    def test_dice_values_are_valid(self):
        for _ in range(100):
            dice = roll_dice()

            self.assertIn(len(dice), (2, 4))

            for value in dice:
                self.assertGreaterEqual(value, 1)
                self.assertLessEqual(value, 6)

    def test_double_produces_four_dice(self):
        from unittest.mock import patch

        with patch("game_engine.roll_die", side_effect=[4, 4]):
            dice = roll_dice()

        self.assertEqual(dice, [4, 4, 4, 4])

    def test_opening_roll_selects_higher_number(self):
        from unittest.mock import patch

        with patch("game_engine.roll_die", side_effect=[5, 2]):
            game, opening = start_game()

        self.assertEqual(opening["first_player"], WHITE)
        self.assertEqual(game["turn"], WHITE)

    def test_equal_opening_roll_is_repeated(self):
        from unittest.mock import patch

        with patch(
            "game_engine.roll_die",
            side_effect=[3, 3, 6, 2],
        ):
            opening = __import__(
                "game_engine"
            ).opening_roll()

        self.assertEqual(opening["first_player"], WHITE)
        self.assertEqual(opening["white"], 6)
        self.assertEqual(opening["black"], 2)


class TestMovement(unittest.TestCase):

    def test_opponent_mapping(self):
        self.assertEqual(get_opponent(WHITE), BLACK)
        self.assertEqual(get_opponent(BLACK), WHITE)

    def test_white_moves_towards_lower_numbers(self):
        self.assertEqual(
            get_destination(WHITE, 12, 1),
            11,
        )

    def test_black_moves_towards_lower_numbers(self):
        self.assertEqual(
            get_destination(BLACK, 24, 1),
            23,
        )

    def test_checker_moves_to_empty_point(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertTrue(can_move(game, WHITE, 11, 1))

        updated = move_checker(game, WHITE, 11, 1)

        self.assertEqual(updated["board"][10][WHITE], 0)
        self.assertEqual(updated["board"][9][WHITE], 1)

    def test_checker_cannot_enter_opponents_point(self):
        game = empty_playing_game()

        game["board"][10][WHITE] = 1
        game["board"][9][BLACK] = 1

        self.assertFalse(can_move(game, WHITE, 11, 1))

    def test_opponent_checker_is_not_captured(self):
        game = empty_playing_game()

        game["board"][10][WHITE] = 1
        game["board"][9][BLACK] = 1

        with self.assertRaises(ValueError):
            move_checker(game, WHITE, 11, 1)

        self.assertEqual(game["board"][9][BLACK], 1)

    def test_player_cannot_move_opponents_checker(self):
        game = empty_playing_game()

        game["board"][10][BLACK] = 1

        self.assertFalse(can_move(game, WHITE, 11, 1))

    def test_player_cannot_move_out_of_turn(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["board"][10][WHITE] = 1

        self.assertFalse(can_move(game, WHITE, 11, 1))

    def test_used_die_is_removed(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        updated = move_checker(game, WHITE, 11, 1)

        self.assertEqual(updated["dice"], [2])
        self.assertEqual(updated["used_dice"], [1])


class TestHomeAndBearingOff(unittest.TestCase):

    def test_checker_outside_home_prevents_bearing_off(self):
        game = empty_playing_game()

        game["board"][17][WHITE] = 1
        game["board"][10][WHITE] = 1

        self.assertFalse(all_in_home(game, WHITE))

    def test_all_checkers_in_home(self):
        game = empty_playing_game()

        game["board"][17][WHITE] = 5
        game["board"][16][WHITE] = 10

        self.assertTrue(all_in_home(game, WHITE))

    def test_exact_bearing_off(self):
        game = empty_playing_game()

        game["board"][17][WHITE] = 1
        game["off"][WHITE] = 14
        game["dice"] = [6]

        self.assertTrue(
            can_bear_off(game, WHITE, 18, 6)
        )

        updated = move_checker(game, WHITE, 18, 6)

        self.assertEqual(updated["off"][WHITE], 15)
        self.assertEqual(updated["status"], "finished")
        self.assertEqual(updated["winner"], WHITE)

    def test_cannot_bear_off_before_all_checkers_reach_home(self):
        game = empty_playing_game()

        game["board"][17][WHITE] = 1
        game["board"][10][WHITE] = 1
        game["dice"] = [6]

        self.assertFalse(
            can_bear_off(game, WHITE, 18, 6)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)


