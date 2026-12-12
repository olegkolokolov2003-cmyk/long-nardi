import unittest
from copy import deepcopy
from unittest.mock import patch

from game_engine import (
    WHITE,
    BLACK,
    CHECKERS_PER_PLAYER,
    POINTS_COUNT,
    HEADS,
    new_game,
    start_game,
    roll_die,
    roll_dice,
    opening_roll,
    get_opponent,
    get_destination,
    get_progress,
    is_in_home,
    all_in_home,
    get_head_limit,
    can_move,
    move_checker,
    can_bear_off,
    get_legal_moves,
    get_legal_turns,
    begin_turn,
    change_turn,
    would_lock_all_opponent_checkers,
)


def empty_playing_game():
    """Создаёт пустую доску с активным ходом белых."""
    game = new_game()

    for point in game["board"]:
        point[WHITE] = 0
        point[BLACK] = 0

    game["turn"] = WHITE
    game["dice"] = [1, 2]
    game["used_dice"] = []
    game["head_moves"] = 0
    game["status"] = "playing"

    return game


def opening_game(dice=(3, 3, 3, 3)):
    """Создаёт партию с известным первым игроком."""
    with patch(
        "game_engine.roll_die",
        side_effect=[5, 2, 1, 2]
    ):
        game, _ = start_game()

    game["dice"] = list(dice)
    return game


class TestInitialGame(unittest.TestCase):

    def test_initial_position(self):
        game = new_game()

        self.assertEqual(
            sum(point[WHITE] for point in game["board"]),
            15
        )
        self.assertEqual(
            sum(point[BLACK] for point in game["board"]),
            15
        )

    def test_checkers_start_on_heads(self):
        game = new_game()

        self.assertEqual(game["board"][23][WHITE], 15)
        self.assertEqual(game["board"][11][BLACK], 15)

    def test_all_other_points_are_empty(self):
        game = new_game()

        for index, point in enumerate(game["board"]):
            if index != 23:
                self.assertEqual(point[WHITE], 0)

            if index != 11:
                self.assertEqual(point[BLACK], 0)

    def test_initial_off_count_is_zero(self):
        game = new_game()

        self.assertEqual(game["off"][WHITE], 0)
        self.assertEqual(game["off"][BLACK], 0)

    def test_initial_status(self):
        game = new_game()

        self.assertEqual(game["status"], "opening")
        self.assertIsNone(game["turn"])
        self.assertIsNone(game["winner"])

    def test_initial_dice_are_empty(self):
        game = new_game()

        self.assertEqual(game["dice"], [])
        self.assertEqual(game["used_dice"], [])

    def test_initial_turn_numbers_are_zero(self):
        game = new_game()

        self.assertEqual(game["turn_number"][WHITE], 0)
        self.assertEqual(game["turn_number"][BLACK], 0)

    def test_initial_checker_balance(self):
        game = new_game()

        for player in (WHITE, BLACK):
            total = (
                sum(point[player] for point in game["board"])
                + game["off"][player]
            )

            self.assertEqual(total, CHECKERS_PER_PLAYER)

    def test_board_has_twenty_four_points(self):
        game = new_game()

        self.assertEqual(len(game["board"]), POINTS_COUNT)

    def test_each_point_has_both_players(self):
        game = new_game()

        for point in game["board"]:
            self.assertIn(WHITE, point)
            self.assertIn(BLACK, point)


class TestDice(unittest.TestCase):

    def test_roll_die_returns_value_from_one_to_six(self):
        for _ in range(100):
            self.assertIn(roll_die(), range(1, 7))

    def test_roll_dice_returns_two_or_four_values(self):
        for _ in range(100):
            dice = roll_dice()

            self.assertIn(len(dice), (2, 4))

            for value in dice:
                self.assertIn(value, range(1, 7))

    def test_double_has_four_dice(self):
        with patch(
            "game_engine.roll_die",
            side_effect=[4, 4]
        ):
            self.assertEqual(
                roll_dice(),
                [4, 4, 4, 4]
            )

    def test_different_dice_have_two_values(self):
        with patch(
            "game_engine.roll_die",
            side_effect=[2, 5]
        ):
            self.assertEqual(
                roll_dice(),
                [2, 5]
            )

    def test_opening_selects_white_when_white_rolls_higher(self):
        with patch(
            "game_engine.roll_die",
            side_effect=[5, 2]
        ):
            result = opening_roll()

        self.assertEqual(result["white"], 5)
        self.assertEqual(result["black"], 2)
        self.assertEqual(result["first_player"], WHITE)
        self.assertEqual(result["dice"], [5, 2])

    def test_opening_selects_black_when_black_rolls_higher(self):
        with patch(
            "game_engine.roll_die",
            side_effect=[2, 6]
        ):
            result = opening_roll()

        self.assertEqual(result["first_player"], BLACK)

    def test_equal_opening_is_repeated(self):
        with patch(
            "game_engine.roll_die",
            side_effect=[3, 3, 6, 2]
        ):
            result = opening_roll()

        self.assertEqual(result["white"], 6)
        self.assertEqual(result["black"], 2)
        self.assertEqual(result["first_player"], WHITE)

    def test_start_game_rolls_fresh_dice_after_opening_roll(self):
        with patch(
            "game_engine.roll_die",
            side_effect=[5, 2, 6, 6]
        ):
            game, opening = start_game()

        self.assertEqual(game["status"], "playing")
        self.assertEqual(game["turn"], WHITE)
        self.assertEqual(opening["dice"], [5, 2])
        self.assertEqual(game["dice"], [6, 6, 6, 6])
        self.assertEqual(game["opening"], opening)


class TestDestinationAndProgress(unittest.TestCase):

    def test_white_direction(self):
        self.assertEqual(
            get_destination(WHITE, 12, 1),
            11
        )

    def test_black_direction(self):
        self.assertEqual(
            get_destination(BLACK, 24, 1),
            23
        )

    def test_destination_wraps_from_first_point(self):
        self.assertEqual(
            get_destination(WHITE, 1, 1),
            24
        )

    def test_destination_wraps_with_six(self):
        self.assertEqual(
            get_destination(BLACK, 2, 6),
            20
        )

    def test_destination_rejects_unknown_player(self):
        with self.assertRaises(ValueError):
            get_destination("unknown", 12, 1)

    def test_destination_rejects_boolean_point(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, True, 1)

    def test_destination_rejects_string_point(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, "12", 1)

    def test_destination_rejects_zero_point(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, 0, 1)

    def test_destination_rejects_point_above_board(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, 25, 1)

    def test_destination_rejects_boolean_die(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, 12, True)

    def test_destination_rejects_string_die(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, 12, "3")

    def test_destination_rejects_zero_die(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, 12, 0)

    def test_destination_rejects_die_above_six(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, 12, 7)

    def test_white_progress_from_head_is_zero(self):
        self.assertEqual(
            get_progress(WHITE, HEADS[WHITE]),
            0
        )

    def test_black_progress_from_head_is_zero(self):
        self.assertEqual(
            get_progress(BLACK, HEADS[BLACK]),
            0
        )

    def test_white_home_boundary(self):
        self.assertTrue(is_in_home(WHITE, 6))
        self.assertFalse(is_in_home(WHITE, 7))

    def test_black_home_boundary(self):
        self.assertTrue(is_in_home(BLACK, 18))
        self.assertFalse(is_in_home(BLACK, 19))


class TestHeadRule(unittest.TestCase):

    def test_first_player_can_move_two_checkers_from_head_on_opening_double(self):
        game = opening_game()
        game["turn"] = WHITE

        self.assertEqual(
            get_head_limit(game, WHITE),
            2
        )

    def test_first_player_can_move_second_checker_from_head_on_opening_double(self):
        game = opening_game()
        game["turn"] = WHITE
        game["head_moves"] = 1
        game["board"][23][WHITE] = 14
        game["board"][20][WHITE] = 1

        self.assertTrue(
            can_move(game, WHITE, 24, 3)
        )

    def test_second_player_has_head_exception_on_first_turn_double_three(self):
        game = opening_game((3, 3, 3, 3))
        game["turn"] = BLACK

        self.assertEqual(
            get_head_limit(game, BLACK),
            2
        )

    def test_second_player_has_head_exception_on_first_turn_double_four(self):
        game = opening_game((4, 4, 4, 4))
        game["turn"] = BLACK

        self.assertEqual(
            get_head_limit(game, BLACK),
            2
        )

    def test_second_player_has_head_exception_on_first_turn_double_six(self):
        game = opening_game((6, 6, 6, 6))
        game["turn"] = BLACK

        self.assertEqual(
            get_head_limit(game, BLACK),
            2
        )

    def test_opening_double_head_exception_survives_first_actual_move(self):
        game = opening_game((3, 3, 3, 3))
        game["turn"] = BLACK
        game["board"][11][BLACK] = 14
        game["board"][8][BLACK] = 1

        after_first = move_checker(game, BLACK, 12, 3)

        self.assertEqual(after_first["dice"], [3, 3, 3])
        self.assertEqual(after_first["used_dice"], [3])
        self.assertEqual(get_head_limit(after_first, BLACK), 2)
        self.assertTrue(can_move(after_first, BLACK, 12, 3))

    def test_opening_double_head_exception_stops_after_two_head_moves(self):
        game = opening_game((4, 4, 4, 4))
        game["turn"] = BLACK
        game["board"][11][BLACK] = 13
        game["board"][7][BLACK] = 1
        game["board"][3][BLACK] = 1

        after_first = move_checker(game, BLACK, 12, 4)
        after_second = move_checker(after_first, BLACK, 12, 4)

        self.assertEqual(after_second["head_moves"], 2)
        self.assertFalse(can_move(after_second, BLACK, 12, 4))

    def test_second_player_can_move_second_checker_from_head_on_first_turn_double(self):
        game = opening_game((3, 3, 3, 3))
        game["turn"] = BLACK
        game["head_moves"] = 1
        game["board"][11][BLACK] = 14
        game["board"][8][BLACK] = 1

        self.assertTrue(can_move(game, BLACK, 12, 3))

    def test_exception_does_not_apply_to_double_one(self):
        game = opening_game((1, 1, 1, 1))
        game["turn"] = BLACK

        self.assertEqual(
            get_head_limit(game, BLACK),
            1
        )

    def test_exception_does_not_apply_to_double_two(self):
        game = opening_game((2, 2, 2, 2))
        game["turn"] = BLACK

        self.assertEqual(
            get_head_limit(game, BLACK),
            1
        )

    def test_exception_does_not_apply_to_double_five(self):
        game = opening_game((5, 5, 5, 5))
        game["turn"] = BLACK

        self.assertEqual(
            get_head_limit(game, BLACK),
            1
        )

    def test_opening_double_exception_applies_to_first_player(self):
        game = opening_game((3, 3, 3, 3))
        game["turn"] = WHITE

        self.assertEqual(
            get_head_limit(game, WHITE),
            2
        )

    def test_exception_does_not_apply_after_first_turn(self):
        game = opening_game((3, 3, 3, 3))
        game["turn"] = BLACK
        game["turn_number"][BLACK] = 1

        self.assertEqual(
            get_head_limit(game, BLACK),
            1
        )

    def test_player_cannot_move_second_checker_from_head_after_first_turn(self):
        game = opening_game()
        game["turn"] = BLACK
        game["turn_number"][BLACK] = 1
        game["head_moves"] = 1

        self.assertFalse(
            can_move(game, BLACK, 12, 3)
        )

    def test_second_player_cannot_move_third_from_head(self):
        game = opening_game()
        game["turn"] = BLACK
        game["head_moves"] = 2

        self.assertFalse(
            can_move(game, BLACK, 12, 3)
        )

    def test_moving_from_head_increments_head_moves(self):
        game = opening_game((1, 2))
        game["turn"] = WHITE
        game["head_moves"] = 0

        updated = move_checker(game, WHITE, 24, 1)

        self.assertEqual(updated["head_moves"], 1)

    def test_moving_from_another_point_does_not_increment_head_moves(self):
        game = empty_playing_game()
        game["board"][9][WHITE] = 1

        updated = move_checker(game, WHITE, 10, 1)

        self.assertEqual(updated["head_moves"], 0)


class TestMovement(unittest.TestCase):

    def test_opponent_mapping(self):
        self.assertEqual(get_opponent(WHITE), BLACK)
        self.assertEqual(get_opponent(BLACK), WHITE)

    def test_opponent_mapping_rejects_unknown_player(self):
        with self.assertRaises(ValueError):
            get_opponent("unknown")

    def test_move_to_empty_point(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertTrue(
            can_move(game, WHITE, 11, 1)
        )

        updated = move_checker(game, WHITE, 11, 1)

        self.assertEqual(updated["board"][10][WHITE], 0)
        self.assertEqual(updated["board"][9][WHITE], 1)

    def test_move_wraps_around_board(self):
        game = empty_playing_game()
        game["board"][12][WHITE] = 1
        game["dice"] = [1]

        updated = move_checker(game, WHITE, 13, 1)

        self.assertEqual(updated["board"][12][WHITE], 0)
        self.assertEqual(updated["board"][11][WHITE], 1)

    def test_cannot_enter_opponent_point(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["board"][9][BLACK] = 1

        self.assertFalse(
            can_move(game, WHITE, 11, 1)
        )

    def test_opponent_is_not_captured(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["board"][9][BLACK] = 1

        with self.assertRaises(ValueError):
            move_checker(game, WHITE, 11, 1)

        self.assertEqual(game["board"][9][BLACK], 1)

    def test_cannot_move_opponents_checker(self):
        game = empty_playing_game()
        game["board"][10][BLACK] = 1

        self.assertFalse(
            can_move(game, WHITE, 11, 1)
        )

    def test_cannot_move_out_of_turn(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["board"][10][WHITE] = 1

        self.assertFalse(
            can_move(game, WHITE, 11, 1)
        )

    def test_cannot_move_before_game_starts(self):
        game = empty_playing_game()
        game["status"] = "opening"
        game["board"][10][WHITE] = 1

        self.assertFalse(
            can_move(game, WHITE, 11, 1)
        )

    def test_cannot_move_after_game_finishes(self):
        game = empty_playing_game()
        game["status"] = "finished"
        game["board"][10][WHITE] = 1

        self.assertFalse(
            can_move(game, WHITE, 11, 1)
        )

    def test_cannot_move_with_unknown_player(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertFalse(
            can_move(game, "unknown", 11, 1)
        )

    def test_boolean_point_is_rejected(self):
        game = empty_playing_game()
        game["board"][0][WHITE] = 1

        self.assertFalse(
            can_move(game, WHITE, True, 1)
        )

    def test_boolean_die_is_rejected(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertFalse(
            can_move(game, WHITE, 11, True)
        )

    def test_string_die_is_rejected(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertFalse(
            can_move(game, WHITE, 11, "1")
        )

    def test_zero_point_is_rejected(self):
        game = empty_playing_game()

        self.assertFalse(
            can_move(game, WHITE, 0, 1)
        )

    def test_point_above_board_is_rejected(self):
        game = empty_playing_game()

        self.assertFalse(
            can_move(game, WHITE, 25, 1)
        )

    def test_zero_die_is_rejected(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertFalse(
            can_move(game, WHITE, 11, 0)
        )

    def test_die_above_six_is_rejected(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertFalse(
            can_move(game, WHITE, 11, 7)
        )

    def test_cannot_use_die_not_in_roll(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["dice"] = [2, 3]

        self.assertFalse(
            can_move(game, WHITE, 11, 1)
        )

    def test_cannot_move_from_empty_point(self):
        game = empty_playing_game()

        self.assertFalse(
            can_move(game, WHITE, 11, 1)
        )

    def test_die_is_removed_after_move(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        updated = move_checker(game, WHITE, 11, 1)

        self.assertEqual(updated["dice"], [2])
        self.assertEqual(updated["used_dice"], [1])

    def test_duplicate_die_is_removed_only_once(self):
        game = empty_playing_game()
        game["dice"] = [3, 3, 3, 3]
        game["board"][10][WHITE] = 1

        updated = move_checker(game, WHITE, 11, 3)

        self.assertEqual(updated["dice"], [3, 3, 3])
        self.assertEqual(updated["used_dice"], [3])

    def test_original_game_is_not_changed_after_move(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        original = deepcopy(game)

        move_checker(game, WHITE, 11, 1)

        self.assertEqual(game, original)

    def test_invalid_move_does_not_change_game(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        original = deepcopy(game)

        with self.assertRaises(ValueError):
            move_checker(game, WHITE, 11, 6)

        self.assertEqual(game, original)

    def test_move_checker_rejects_invalid_move(self):
        game = empty_playing_game()

        with self.assertRaises(ValueError):
            move_checker(game, WHITE, 11, 1)

    def test_move_preserves_total_checker_count(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 3

        updated = move_checker(game, WHITE, 11, 1)

        self.assertEqual(
            sum(point[WHITE] for point in updated["board"])
            + updated["off"][WHITE],
            3
        )


class TestBlocking(unittest.TestCase):

    def test_cannot_lock_all_fifteen_opponent_checkers(self):
        game = empty_playing_game()
        game["board"][11][BLACK] = 15

        for point in (6, 5, 4, 3, 2):
            game["board"][point - 1][WHITE] = 1

        game["board"][6][WHITE] = 1
        game["dice"] = [6]

        self.assertFalse(
            can_move(game, WHITE, 7, 6)
        )

    def test_six_point_block_is_allowed_if_opponent_has_passed(self):
        game = empty_playing_game()
        game["board"][11][BLACK] = 1
        game["board"][22][BLACK] = 14

        for point in (6, 5, 4, 3, 2):
            game["board"][point - 1][WHITE] = 1

        game["board"][6][WHITE] = 1
        game["dice"] = [6]

        self.assertTrue(
            can_move(game, WHITE, 7, 6)
        )

    def test_cannot_lock_all_checkers_with_block_crossing_boundary(self):
        game = empty_playing_game()
        game["board"][6][BLACK] = 15

        for point in (14, 13, 12, 11, 10):
            game["board"][point - 1][WHITE] = 1

        game["board"][15][WHITE] = 1
        game["dice"] = [1]

        self.assertFalse(
            can_move(game, WHITE, 16, 1)
        )

    def test_wrapped_block_is_not_allowed_if_opponent_is_before_it(self):
        game = empty_playing_game()

        for point in (15, 14, 13, 12, 11):
            game["board"][point - 1][WHITE] = 1

        game["board"][16][WHITE] = 1
        game["board"][21][BLACK] = 15
        game["dice"] = [1]

        self.assertFalse(
            can_move(game, WHITE, 17, 1)
        )

    def test_block_is_allowed_if_opponent_has_checker_off(self):
        game = empty_playing_game()
        game["board"][11][BLACK] = 14
        game["off"][BLACK] = 1

        for point in (6, 5, 4, 3, 2):
            game["board"][point - 1][WHITE] = 1

        game["board"][6][WHITE] = 1
        game["dice"] = [6]

        self.assertTrue(
            can_move(game, WHITE, 7, 6)
        )

    def test_direct_detection_of_six_point_block(self):
        game = empty_playing_game()

        for point in (6, 5, 4, 3, 2, 1):
            game["board"][point - 1][WHITE] = 1

        game["board"][11][BLACK] = 15

        self.assertTrue(
            would_lock_all_opponent_checkers(
                game["board"],
                WHITE,
                game["off"]
            )
        )

    def test_block_does_not_lock_opponent_ahead_of_it(self):
        game = empty_playing_game()

        for point in (6, 5, 4, 3, 2, 1):
            game["board"][point - 1][WHITE] = 1

        game["board"][21][BLACK] = 15

        self.assertFalse(
            would_lock_all_opponent_checkers(
                game["board"],
                WHITE,
                game["off"]
            )
        )

    def test_block_does_not_lock_if_opponent_has_checker_off(self):
        game = empty_playing_game()

        for point in (6, 5, 4, 3, 2, 1):
            game["board"][point - 1][WHITE] = 1

        game["board"][11][BLACK] = 14
        game["off"][BLACK] = 1

        self.assertFalse(
            would_lock_all_opponent_checkers(
                game["board"],
                WHITE,
                game["off"]
            )
        )

    def test_direct_detection_of_block_crossing_boundary(self):
        game = empty_playing_game()

        for point in (15, 14, 13, 12, 11, 10):
            game["board"][point - 1][WHITE] = 1

        game["board"][21][BLACK] = 15

        self.assertTrue(
            would_lock_all_opponent_checkers(
                game["board"],
                WHITE,
                game["off"]
            )
        )

    def test_black_six_point_block_locks_all_white_checkers(self):
        game = empty_playing_game()

        for point in (18, 17, 16, 15, 14, 13):
            game["board"][point - 1][BLACK] = 1

        game["board"][23][WHITE] = 15

        self.assertTrue(
            would_lock_all_opponent_checkers(
                game["board"],
                BLACK,
                game["off"]
            )
        )

    def test_black_block_does_not_lock_white_checkers_after_it(self):
        game = empty_playing_game()

        for point in (18, 17, 16, 15, 14, 13):
            game["board"][point - 1][BLACK] = 1

        game["board"][5][WHITE] = 15

        self.assertFalse(
            would_lock_all_opponent_checkers(
                game["board"],
                BLACK,
                game["off"]
            )
        )

    def test_block_detection_does_not_change_board(self):
        game = empty_playing_game()

        for point in (6, 5, 4, 3, 2, 1):
            game["board"][point - 1][WHITE] = 1

        game["board"][11][BLACK] = 15
        original = deepcopy(game["board"])

        would_lock_all_opponent_checkers(
            game["board"],
            WHITE,
            game["off"]
        )

        self.assertEqual(game["board"], original)


class TestHomeAndBearingOff(unittest.TestCase):

    def test_checker_outside_home(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1
        game["board"][10][WHITE] = 1

        self.assertFalse(
            all_in_home(game, WHITE)
        )

    def test_all_white_checkers_in_home(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 5
        game["board"][4][WHITE] = 10

        self.assertTrue(
            all_in_home(game, WHITE)
        )

    def test_all_black_checkers_in_home(self):
        game = empty_playing_game()
        game["board"][17][BLACK] = 10
        game["board"][16][BLACK] = 5

        self.assertTrue(
            all_in_home(game, BLACK)
        )

    def test_empty_board_counts_as_all_in_home(self):
        game = empty_playing_game()

        self.assertTrue(all_in_home(game, WHITE))
        self.assertTrue(all_in_home(game, BLACK))

    def test_white_checker_cannot_leave_home_while_other_checkers_are_outside(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1
        game["board"][10][WHITE] = 14
        game["dice"] = [6]

        self.assertTrue(is_in_home(WHITE, 6))
        self.assertFalse(all_in_home(game, WHITE))
        self.assertFalse(can_move(game, WHITE, 6, 6))

    def test_black_checker_cannot_leave_home_while_other_checkers_are_outside(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["board"][17][BLACK] = 1
        game["board"][10][BLACK] = 14
        game["dice"] = [6]

        self.assertTrue(is_in_home(BLACK, 18))
        self.assertFalse(all_in_home(game, BLACK))
        self.assertFalse(can_move(game, BLACK, 18, 6))

    def test_white_home_checker_cannot_overshoot_exit_while_others_are_outside(self):
        game = empty_playing_game()
        game["board"][4][WHITE] = 1
        game["board"][10][WHITE] = 14
        game["dice"] = [6]

        self.assertTrue(is_in_home(WHITE, 5))
        self.assertFalse(all_in_home(game, WHITE))
        self.assertFalse(can_move(game, WHITE, 5, 6))

    def test_black_home_checker_cannot_overshoot_exit_while_others_are_outside(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["board"][16][BLACK] = 1
        game["board"][22][BLACK] = 14
        game["dice"] = [6]

        self.assertTrue(is_in_home(BLACK, 17))
        self.assertFalse(all_in_home(game, BLACK))
        self.assertFalse(can_move(game, BLACK, 17, 6))

    def test_checker_already_home_can_move_inside_home_before_all_arrive(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1
        game["board"][10][WHITE] = 14
        game["dice"] = [2]

        self.assertTrue(can_move(game, WHITE, 6, 2))
        updated = move_checker(game, WHITE, 6, 2)
        self.assertEqual(updated["board"][3][WHITE], 1)
        self.assertEqual(updated["board"][5][WHITE], 0)
        self.assertEqual(updated["off"][WHITE], 0)

    def test_exact_bearing_off(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1
        game["off"][WHITE] = 14
        game["dice"] = [6]

        self.assertTrue(
            can_bear_off(game, WHITE, 6, 6)
        )

        updated = move_checker(game, WHITE, 6, 6)

        self.assertEqual(updated["off"][WHITE], 15)
        self.assertEqual(updated["status"], "finished")
        self.assertEqual(updated["winner"], WHITE)

    def test_cannot_bear_off_from_empty_point(self):
        game = empty_playing_game()
        game["board"][4][WHITE] = 1
        game["dice"] = [6]

        self.assertFalse(
            can_bear_off(game, WHITE, 6, 6)
        )

    def test_cannot_bear_off_before_all_checkers_reach_home(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1
        game["board"][10][WHITE] = 1
        game["dice"] = [6]

        self.assertFalse(
            can_bear_off(game, WHITE, 6, 6)
        )

    def test_cannot_overshoot_if_farther_checker_exists(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1
        game["board"][4][WHITE] = 1
        game["dice"] = [6]

        self.assertFalse(
            can_bear_off(game, WHITE, 5, 6)
        )
        self.assertFalse(
            can_move(game, WHITE, 5, 6)
        )

    def test_overshoot_allowed_from_farthest_checker(self):
        game = empty_playing_game()
        game["board"][4][WHITE] = 1
        game["dice"] = [6]

        self.assertTrue(
            can_bear_off(game, WHITE, 5, 6)
        )

    def test_exact_bearing_off_from_last_home_point(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1
        game["dice"] = [6]

        self.assertTrue(
            can_bear_off(game, WHITE, 6, 6)
        )

    def test_black_can_bear_off_last_checker(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["board"][12][BLACK] = 1
        game["off"][BLACK] = 14
        game["dice"] = [1]

        updated = move_checker(game, BLACK, 13, 1)

        self.assertEqual(updated["off"][BLACK], 15)
        self.assertEqual(updated["status"], "finished")
        self.assertEqual(updated["winner"], BLACK)

    def test_black_cannot_bear_off_before_all_checkers_reach_home(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["board"][12][BLACK] = 1
        game["board"][10][BLACK] = 1
        game["dice"] = [1]

        self.assertFalse(
            can_bear_off(game, BLACK, 13, 1)
        )

    def test_bearing_off_increments_off_count_once(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 2
        game["off"][WHITE] = 13
        game["dice"] = [6]

        updated = move_checker(game, WHITE, 6, 6)

        self.assertEqual(updated["off"][WHITE], 14)
        self.assertEqual(updated["board"][5][WHITE], 1)

    def test_invalid_player_cannot_bear_off(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1

        self.assertFalse(
            can_bear_off(game, "unknown", 18, 6)
        )

    def test_boolean_point_cannot_bear_off(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1

        self.assertFalse(
            can_bear_off(game, WHITE, True, 6)
        )

    def test_boolean_die_cannot_bear_off(self):
        game = empty_playing_game()
        game["board"][5][WHITE] = 1

        self.assertFalse(
            can_bear_off(game, WHITE, 18, True)
        )


class TestLegalMoves(unittest.TestCase):

    def test_get_legal_moves_returns_available_move(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["dice"] = [1]

        moves = get_legal_moves(game, WHITE)

        self.assertIn(
            {"from": 11, "die": 1},
            moves
        )

    def test_get_legal_moves_returns_no_moves_for_wrong_player(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertEqual(
            get_legal_moves(game, BLACK),
            []
        )

    def test_get_legal_moves_returns_no_moves_for_empty_board(self):
        game = empty_playing_game()

        self.assertEqual(
            get_legal_moves(game, WHITE),
            []
        )

    def test_get_legal_moves_does_not_duplicate_equal_dice(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["dice"] = [1, 1, 1, 1]

        moves = get_legal_moves(game, WHITE)

        self.assertEqual(
            moves.count({"from": 11, "die": 1}),
            1
        )


class TestLegalTurns(unittest.TestCase):

    def test_legal_turns_use_maximum_number_of_dice(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["dice"] = [1, 2]

        turns = get_legal_turns(game, WHITE)

        self.assertTrue(turns)
        self.assertTrue(
            all(len(turn) == 2 for turn in turns)
        )

    def test_returns_no_usable_moves_when_all_destinations_blocked(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["board"][9][BLACK] = 1
        game["board"][8][BLACK] = 1
        game["dice"] = [1, 2]

        turns = get_legal_turns(game, WHITE)

        self.assertFalse(
            any(turn for turn in turns)
        )

    def test_finished_game_has_no_legal_turns(self):
        game = empty_playing_game()
        game["status"] = "finished"

        self.assertEqual(
            get_legal_turns(game, WHITE),
            []
        )

    def test_wrong_player_has_no_legal_turns(self):
        game = empty_playing_game()
        game["turn"] = BLACK

        self.assertEqual(
            get_legal_turns(game, WHITE),
            []
        )

    def test_unknown_player_has_no_legal_turns(self):
        game = empty_playing_game()

        self.assertEqual(
            get_legal_turns(game, "unknown"),
            []
        )

    def test_uses_both_different_dice_when_possible(self):
        game = empty_playing_game()
        game["board"][9][WHITE] = 1
        game["dice"] = [1, 2]

        turns = get_legal_turns(game, WHITE)

        self.assertTrue(turns)
        self.assertTrue(
            all(len(turn) == 2 for turn in turns)
        )
        self.assertTrue(
            all(
                sorted(move["die"] for move in turn) == [1, 2]
                for turn in turns
            )
        )

    def test_only_higher_die_is_used_when_lower_die_is_blocked(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        game["board"][9][BLACK] = 1
        game["board"][3][BLACK] = 1
        game["dice"] = [1, 6]

        turns = get_legal_turns(game, WHITE)

        self.assertTrue(turns)
        self.assertTrue(
            all(len(turn) == 1 for turn in turns)
        )
        self.assertTrue(
            all(turn[0]["die"] == 6 for turn in turns)
        )

    def test_lower_die_is_used_if_higher_die_is_blocked(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        game["board"][4][BLACK] = 1
        game["board"][3][BLACK] = 1
        game["dice"] = [1, 6]

        turns = get_legal_turns(game, WHITE)

        self.assertTrue(turns)
        self.assertTrue(
            all(len(turn) == 1 for turn in turns)
        )
        self.assertTrue(
            all(turn[0]["die"] == 1 for turn in turns)
        )

    def test_double_uses_all_four_dice_when_possible(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["dice"] = [1, 1, 1, 1]

        turns = get_legal_turns(game, WHITE)

        self.assertTrue(turns)
        self.assertTrue(
            all(len(turn) == 4 for turn in turns)
        )
        self.assertTrue(
            all(
                all(move["die"] == 1 for move in turn)
                for turn in turns
            )
        )

    def test_legal_turns_do_not_change_original_game(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        original = deepcopy(game)

        get_legal_turns(game, WHITE)

        self.assertEqual(game, original)

    def test_every_generated_move_is_legal(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 2
        game["board"][7][WHITE] = 1

        turns = get_legal_turns(game, WHITE)

        for turn in turns:
            state = deepcopy(game)

            for move in turn:
                self.assertTrue(
                    can_move(
                        state,
                        WHITE,
                        move["from"],
                        move["die"]
                    )
                )

                state = move_checker(
                    state,
                    WHITE,
                    move["from"],
                    move["die"]
                )


class TestTurnManagement(unittest.TestCase):

    def test_begin_turn_rolls_dice_for_current_player(self):
        game = empty_playing_game()
        game["dice"] = []
        game["used_dice"] = []

        with patch(
            "game_engine.roll_dice",
            return_value=[2, 5]
        ):
            updated = begin_turn(game, WHITE)

        self.assertEqual(updated["turn"], WHITE)
        self.assertEqual(updated["dice"], [2, 5])
        self.assertEqual(updated["used_dice"], [])
        self.assertEqual(updated["head_moves"], 0)

    def test_begin_turn_can_use_implicit_current_player(self):
        game = empty_playing_game()
        game["dice"] = []
        game["used_dice"] = []

        with patch(
            "game_engine.roll_dice",
            return_value=[4, 4, 4, 4]
        ):
            updated = begin_turn(game)

        self.assertEqual(
            updated["dice"],
            [4, 4, 4, 4]
        )

    def test_begin_turn_rejects_opponent(self):
        game = empty_playing_game()
        game["dice"] = []
        game["used_dice"] = []

        original = deepcopy(game)

        with self.assertRaises(ValueError):
            begin_turn(game, BLACK)

        self.assertEqual(game, original)

    def test_begin_turn_rejects_repeat_roll(self):
        game = empty_playing_game()
        original = deepcopy(game)

        with patch("game_engine.roll_dice") as mocked_roll:
            with self.assertRaises(ValueError):
                begin_turn(game, WHITE)

        mocked_roll.assert_not_called()
        self.assertEqual(game, original)

    def test_begin_turn_rejects_when_previous_dice_were_used(self):
        game = empty_playing_game()
        game["dice"] = []
        game["used_dice"] = [3]

        original = deepcopy(game)

        with self.assertRaises(ValueError):
            begin_turn(game, WHITE)

        self.assertEqual(game, original)

    def test_begin_turn_rejects_finished_game(self):
        game = empty_playing_game()
        game["status"] = "finished"
        game["dice"] = []
        game["used_dice"] = []

        with self.assertRaises(ValueError):
            begin_turn(game, WHITE)

    def test_begin_turn_does_not_change_original_game(self):
        game = empty_playing_game()
        game["dice"] = []
        game["used_dice"] = []
        original = deepcopy(game)

        with patch(
            "game_engine.roll_dice",
            return_value=[2, 5]
        ):
            begin_turn(game, WHITE)

        self.assertEqual(game, original)

    def test_change_turn_rejects_before_roll(self):
        game = empty_playing_game()
        game["dice"] = []
        game["used_dice"] = []

        original = deepcopy(game)

        with self.assertRaises(ValueError):
            change_turn(game)

        self.assertEqual(game, original)

    def test_change_turn_rejects_when_moves_remain(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        original = deepcopy(game)

        with self.assertRaises(ValueError):
            change_turn(game)

        self.assertEqual(game, original)

    def test_change_turn_switches_player_after_completed_turn(self):
        game = empty_playing_game()
        game["dice"] = [1]
        game["used_dice"] = [2]

        updated = change_turn(game)

        self.assertEqual(updated["turn"], BLACK)
        self.assertEqual(updated["dice"], [])
        self.assertEqual(updated["used_dice"], [])
        self.assertEqual(updated["turn_number"][WHITE], 1)
        self.assertEqual(updated["head_moves"], 0)

    def test_change_turn_switches_from_black_to_white(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["dice"] = []
        game["used_dice"] = [1]

        updated = change_turn(game)

        self.assertEqual(updated["turn"], WHITE)
        self.assertEqual(updated["turn_number"][BLACK], 1)

    def test_change_turn_allows_turn_when_no_move_is_possible(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["board"][9][BLACK] = 1
        game["board"][8][BLACK] = 1
        game["dice"] = [1, 2]

        updated = change_turn(game)

        self.assertEqual(updated["turn"], BLACK)
        self.assertEqual(updated["dice"], [])

    def test_change_turn_rejects_finished_game(self):
        game = empty_playing_game()
        game["status"] = "finished"
        game["dice"] = []
        game["used_dice"] = [1]

        with self.assertRaises(ValueError):
            change_turn(game)

    def test_change_turn_does_not_change_original_game(self):
        game = empty_playing_game()
        game["dice"] = [1]
        game["used_dice"] = [2]
        original = deepcopy(game)

        change_turn(game)

        self.assertEqual(game, original)



class TestRandomizedGameIntegrity(unittest.TestCase):

    def test_seeded_full_game_simulations_preserve_all_checkers(self):
        import random

        rng = random.Random(20261212)

        for game_number in range(20):
            game, _ = start_game()

            for turn_index in range(250):
                if game["status"] == "finished":
                    break

                player = game["turn"]
                if not game["dice"] and not game["used_dice"]:
                    game = begin_turn(game, player)

                sequences = get_legal_turns(game, player)
                self.assertTrue(sequences)

                sequence = rng.choice(sequences)
                for move in sequence:
                    game = move_checker(
                        game,
                        player,
                        move["from"],
                        move["die"]
                    )
                    self.assertEqual(
                        sum(point[player] for point in game["board"])
                        + game["off"][player],
                        CHECKERS_PER_PLAYER,
                        msg=f"game={game_number}, turn={turn_index}, player={player}"
                    )
                    self.assertGreaterEqual(game["off"][player], 0)
                    self.assertTrue(
                        all(
                            point[WHITE] >= 0 and point[BLACK] >= 0
                            for point in game["board"]
                        )
                    )

                    if game["status"] == "finished":
                        break

                if game["status"] != "finished":
                    game = change_turn(game)

            self.assertIn(game["status"], ("playing", "finished"))
            for player in (WHITE, BLACK):
                self.assertEqual(
                    sum(point[player] for point in game["board"])
                    + game["off"][player],
                    CHECKERS_PER_PLAYER
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
