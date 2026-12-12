
import unittest
from copy import deepcopy
from unittest.mock import patch

from game_engine import (
    WHITE,
    BLACK,
    CHECKERS_PER_PLAYER,
    new_game,
    start_game,
    roll_dice,
    get_opponent,
    get_destination,
    get_head_limit,
    can_move,
    move_checker,
    all_in_home,
    can_bear_off,
    get_legal_turns,
    begin_turn,
    change_turn,
    would_lock_all_opponent_checkers,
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

    def test_initial_position(self):
        game = new_game()

        self.assertEqual(
            sum(p[WHITE] for p in game["board"]),
            15
        )
        self.assertEqual(
            sum(p[BLACK] for p in game["board"]),
            15
        )

    def test_checkers_start_on_heads(self):
        game = new_game()

        self.assertEqual(game["board"][11][WHITE], 15)
        self.assertEqual(game["board"][23][BLACK], 15)

    def test_initial_status(self):
        game = new_game()

        self.assertEqual(game["status"], "opening")
        self.assertIsNone(game["winner"])

    def test_initial_checker_balance(self):
        game = new_game()

        for player in (WHITE, BLACK):
            total = (
                sum(point[player] for point in game["board"])
                + game["off"][player]
            )

            self.assertEqual(total, CHECKERS_PER_PLAYER)


class TestDice(unittest.TestCase):

    def test_dice_values(self):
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
            self.assertEqual(roll_dice(), [4, 4, 4, 4])

    def test_opening_selects_higher_number(self):
        with patch(
            "game_engine.roll_die",
            side_effect=[5, 2]
        ):
            game, opening = start_game()

        self.assertEqual(opening["first_player"], WHITE)
        self.assertEqual(game["turn"], WHITE)

    def test_equal_opening_is_repeated(self):
        with patch(
            "game_engine.roll_die",
            side_effect=[3, 3, 6, 2]
        ):
            game, opening = start_game()

        self.assertEqual(opening["white"], 6)
        self.assertEqual(opening["black"], 2)
        self.assertEqual(opening["first_player"], WHITE)

    def test_get_destination_rejects_boolean(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, True, 1)

    def test_get_destination_rejects_string(self):
        with self.assertRaises(ValueError):
            get_destination(WHITE, 12, "3")


class TestHeadRule(unittest.TestCase):

    def make_opening_game(self, dice=(3, 3, 3, 3)):
        with patch(
            "game_engine.roll_die",
            side_effect=[5, 2]
        ):
            game, _ = start_game()

        game["dice"] = list(dice)
        return game

    def test_first_player_can_move_only_one_from_head(self):
        game = self.make_opening_game()
        game["turn"] = WHITE

        self.assertEqual(get_head_limit(game, WHITE), 1)

    def test_first_player_cannot_move_second_checker_from_head(self):
        game = self.make_opening_game()
        game["turn"] = WHITE
        game["head_moves"] = 1

        self.assertFalse(
            can_move(game, WHITE, 12, 3)
        )

    def test_second_player_has_special_double_exception(self):
        for value in (3, 4, 6):
            with self.subTest(dice=value):
                game = self.make_opening_game(
                    (value, value, value, value)
                )
                game["turn"] = BLACK

                self.assertEqual(
                    get_head_limit(game, BLACK),
                    2
                )

    def test_second_player_exception_only_for_3_4_6(self):
        for value in (1, 2, 5):
            with self.subTest(dice=value):
                game = self.make_opening_game(
                    (value, value, value, value)
                )
                game["turn"] = BLACK

                self.assertEqual(
                    get_head_limit(game, BLACK),
                    1
                )

    def test_second_player_can_move_two_from_head(self):
        game = self.make_opening_game()
        game["turn"] = BLACK
        game["head_moves"] = 1

        self.assertTrue(
            can_move(game, BLACK, 24, 3)
        )
        
    def test_second_player_exception_works_after_opening_turn(self):
        with patch(
            "game_engine.roll_die",
            side_effect=[5, 2]
        ):
            game, _ = start_game()

        # Первый игрок использует обе кости.
        game = move_checker(game, WHITE, 12, 5)
        game = move_checker(game, WHITE, 7, 2)

        game = change_turn(game)

        # Второй игрок получает дубль 3-3.
        with patch(
            "game_engine.roll_dice",
            return_value=[3, 3, 3, 3]
        ):
            game = begin_turn(game, BLACK)

        self.assertEqual(
            get_head_limit(game, BLACK),
            2
        )

        self.assertTrue(
            can_move(game, BLACK, 24, 3)
        )


    def test_second_player_cannot_move_third_from_head(self):
        game = self.make_opening_game()
        game["turn"] = BLACK
        game["head_moves"] = 2

        self.assertFalse(
            can_move(game, BLACK, 24, 3)
        )

    def test_exception_does_not_apply_on_later_turns(self):
        game = self.make_opening_game()
        game["turn"] = BLACK
        game["turn_number"][BLACK] = 1

        self.assertEqual(
            get_head_limit(game, BLACK),
            1
        )


class TestMovement(unittest.TestCase):

    def test_opponent_mapping(self):
        self.assertEqual(get_opponent(WHITE), BLACK)
        self.assertEqual(get_opponent(BLACK), WHITE)

    def test_white_direction(self):
        self.assertEqual(get_destination(WHITE, 12, 1), 11)

    def test_black_direction(self):
        self.assertEqual(get_destination(BLACK, 24, 1), 23)

    def test_move_to_empty_point(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertTrue(can_move(game, WHITE, 11, 1))

        updated = move_checker(game, WHITE, 11, 1)

        self.assertEqual(updated["board"][10][WHITE], 0)
        self.assertEqual(updated["board"][9][WHITE], 1)

    def test_cannot_enter_opponent_point(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1
        game["board"][9][BLACK] = 1

        self.assertFalse(can_move(game, WHITE, 11, 1))
    
    def test_white_moves_in_correct_direction(self):
        self.assertEqual(
            get_destination(WHITE, 10, 1),
            9
        )

        self.assertEqual(
            get_destination(WHITE, 1, 1),
            24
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

        self.assertFalse(can_move(game, WHITE, 11, 1))

    def test_cannot_move_out_of_turn(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["board"][10][WHITE] = 1

        self.assertFalse(can_move(game, WHITE, 11, 1))

    def test_boolean_point_is_rejected(self):
        game = empty_playing_game()
        game["board"][0][WHITE] = 1

        self.assertFalse(can_move(game, WHITE, True, 1))

    def test_boolean_die_is_rejected(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertFalse(can_move(game, WHITE, 11, True))

    def test_string_die_is_rejected(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        self.assertFalse(can_move(game, WHITE, 11, "1"))

    def test_die_is_removed_after_move(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        updated = move_checker(game, WHITE, 11, 1)

        self.assertEqual(updated["dice"], [2])
        self.assertEqual(updated["used_dice"], [1])

    def test_original_game_is_not_changed_after_move(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        original_board = [
            point.copy() for point in game["board"]
        ]
        original_dice = game["dice"].copy()

        move_checker(game, WHITE, 11, 1)

        self.assertEqual(game["board"], original_board)
        self.assertEqual(game["dice"], original_dice)

    def test_invalid_move_does_not_change_game(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        original_board = [
            point.copy() for point in game["board"]
        ]
        original_dice = game["dice"].copy()

        with self.assertRaises(ValueError):
            move_checker(game, WHITE, 11, 6)

        self.assertEqual(game["board"], original_board)
        self.assertEqual(game["dice"], original_dice)

    def test_duplicate_die_is_removed_only_once(self):
        game = empty_playing_game()
        game["dice"] = [3, 3, 3, 3]
        game["board"][10][WHITE] = 1

        updated = move_checker(game, WHITE, 11, 3)

        self.assertEqual(updated["dice"], [3, 3, 3])
        self.assertEqual(updated["used_dice"], [3])



class TestBlocking(unittest.TestCase):

    def test_cannot_lock_all_fifteen_opponent_checkers(self):
        game = empty_playing_game()
        game["board"][23][BLACK] = 15

        for point in (18, 17, 16, 15, 14):
            game["board"][point - 1][WHITE] = 1

        game["board"][18][WHITE] = 1
        game["dice"] = [6]

        self.assertFalse(can_move(game, WHITE, 19, 6))

    def test_six_point_block_is_allowed_if_opponent_has_passed(self):
        game = empty_playing_game()
        game["board"][23][BLACK] = 1
        game["board"][10][BLACK] = 14

        for point in (18, 17, 16, 15, 14):
            game["board"][point - 1][WHITE] = 1

        game["board"][18][WHITE] = 1
        game["dice"] = [6]

        self.assertTrue(can_move(game, WHITE, 19, 6))

    def test_cannot_lock_all_checkers_with_block_crossing_board_boundary(self):
        game = empty_playing_game()
        game["board"][18][BLACK] = 15

        for point in (2, 1, 24, 23, 22):
            game["board"][point - 1][WHITE] = 1

        game["board"][3][WHITE] = 1
        game["dice"] = [1]

        self.assertFalse(can_move(game, WHITE, 4, 1))

    def test_wrapped_block_is_not_allowed_if_opponent_is_before_it(self):
        game = empty_playing_game()

        for point in (3, 2, 1, 24, 23):
            game["board"][point - 1][WHITE] = 1

        game["board"][4][WHITE] = 1
        game["board"][9][BLACK] = 15
        game["dice"] = [1]

        self.assertFalse(can_move(game, WHITE, 5, 1))

    def test_block_is_allowed_if_opponent_has_checker_off(self):
        game = empty_playing_game()
        game["board"][23][BLACK] = 14
        game["off"][BLACK] = 1

        for point in (18, 17, 16, 15, 14):
            game["board"][point - 1][WHITE] = 1

        game["board"][18][WHITE] = 1
        game["dice"] = [6]

        self.assertTrue(can_move(game, WHITE, 19, 6))

    
    def test_direct_detection_of_six_point_block(self):
        game = empty_playing_game()

        for point in (18, 17, 16, 15, 14, 13):
            game["board"][point - 1][WHITE] = 1

        game["board"][23][BLACK] = 15

        self.assertTrue(
            would_lock_all_opponent_checkers(
                game["board"],
                WHITE,
                game["off"]
            )
        )

    def test_block_does_not_lock_opponent_ahead_of_it(self):
        game = empty_playing_game()

        for point in (18, 17, 16, 15, 14, 13):
            game["board"][point - 1][WHITE] = 1

        game["board"][9][BLACK] = 15

        self.assertFalse(
            would_lock_all_opponent_checkers(
                game["board"],
                WHITE,
                game["off"]
            )
        )

    def test_block_does_not_lock_if_opponent_has_checker_off(self):
        game = empty_playing_game()

        for point in (18, 17, 16, 15, 14, 13):
            game["board"][point - 1][WHITE] = 1

        game["board"][23][BLACK] = 14
        game["off"][BLACK] = 1

        self.assertFalse(
            would_lock_all_opponent_checkers(
                game["board"],
                WHITE,
                game["off"]
            )
        )

    def test_direct_detection_of_block_crossing_board_boundary(self):
        game = empty_playing_game()

        for point in (3, 2, 1, 24, 23, 22):
            game["board"][point - 1][WHITE] = 1

        game["board"][9][BLACK] = 15

        self.assertTrue(
            would_lock_all_opponent_checkers(
                game["board"],
                WHITE,
                game["off"]
            )
        )

    def test_black_six_point_block_locks_all_white_checkers(self):
        game = empty_playing_game()

        for point in (6, 5, 4, 3, 2, 1):
            game["board"][point - 1][BLACK] = 1

        game["board"][11][WHITE] = 15

        self.assertTrue(
            would_lock_all_opponent_checkers(
                game["board"],
                BLACK,
                game["off"]
            )
        )

    def test_black_block_does_not_lock_white_checkers_after_it(self):
        game = empty_playing_game()

        for point in (6, 5, 4, 3, 2, 1):
            game["board"][point - 1][BLACK] = 1

        game["board"][17][WHITE] = 15

        self.assertFalse(
            would_lock_all_opponent_checkers(
                game["board"],
                BLACK,
                game["off"]
            )
        )


class TestHomeAndBearingOff(unittest.TestCase):

    def test_checker_outside_home(self):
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

        self.assertTrue(can_bear_off(game, WHITE, 18, 6))

        updated = move_checker(game, WHITE, 18, 6)

        self.assertEqual(updated["off"][WHITE], 15)
        self.assertEqual(updated["status"], "finished")
        self.assertEqual(updated["winner"], WHITE)

    def test_cannot_bear_off_from_empty_point(self):
        game = empty_playing_game()
        game["board"][16][WHITE] = 1
        game["dice"] = [6]

        self.assertFalse(
            can_bear_off(game, WHITE, 18, 6)
        )

    def test_cannot_bear_off_before_all_checkers_reach_home(self):
        game = empty_playing_game()
        game["board"][17][WHITE] = 1
        game["board"][10][WHITE] = 1
        game["dice"] = [6]

        self.assertFalse(can_bear_off(game, WHITE, 18, 6))

    def test_cannot_overshoot_if_farther_checker_exists(self):
        game = empty_playing_game()
        game["board"][17][WHITE] = 1
        game["board"][16][WHITE] = 1
        game["dice"] = [6]

        self.assertFalse(can_bear_off(game, WHITE, 17, 6))
        self.assertFalse(can_move(game, WHITE, 17, 6))

    def test_black_can_bear_off_last_checker(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["board"][0][BLACK] = 1
        game["off"][BLACK] = 14
        game["dice"] = [1]

        updated = move_checker(game, BLACK, 1, 1)

        self.assertEqual(updated["off"][BLACK], 15)
        self.assertEqual(updated["status"], "finished")
        self.assertEqual(updated["winner"], BLACK)

    def test_black_cannot_bear_off_before_all_checkers_reach_home(self):
        game = empty_playing_game()
        game["turn"] = BLACK
        game["board"][0][BLACK] = 1
        game["board"][10][BLACK] = 1
        game["dice"] = [1]

        self.assertFalse(can_bear_off(game, BLACK, 1, 1))

    def test_overshoot_allowed_from_farthest_checker(self):
        game = empty_playing_game()
        game["board"][16][WHITE] = 1
        game["dice"] = [6]

        self.assertTrue(can_bear_off(game, WHITE, 17, 6))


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
    def test_returns_no_turns_when_no_die_can_be_used(self):
        game = empty_playing_game()

        game["board"][9][BLACK] = 15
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

        # Пункт 10 блокирует ход на 1.
        # Пункт 4 блокирует второй ход на 1 после хода на 6.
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


    def test_lower_die_is_used_if_higher_die_is_blocked(self):
        game = empty_playing_game()
        game["board"][10][WHITE] = 1

        # Пункт 5 блокирует ход на 6.
        # Пункт 4 блокирует ход на 6 после хода на 1.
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

    def test_invalid_player_has_no_legal_turns(self):
        game = empty_playing_game()
        game["dice"] = [1, 2]

        self.assertEqual(
            get_legal_turns(game, "unknown"),
            []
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

    def test_begin_turn_rejects_finished_game(self):
        game = empty_playing_game()
        game["status"] = "finished"
        game["dice"] = []
        game["used_dice"] = []

        with self.assertRaises(ValueError):
            begin_turn(game, WHITE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
