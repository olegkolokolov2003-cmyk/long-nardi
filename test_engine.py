import unittest

from game_engine import (
    new_game,
    WHITE,
    BLACK,
    get_destination,
    get_opponent,
    roll_dice,
)


class TestLongNardi(unittest.TestCase):

    def test_initial_position(self):
        game = new_game()

        self.assertEqual(game["board"][0][WHITE], 15)
        self.assertEqual(game["board"][12][BLACK], 15)

        white_total = sum(
            point[WHITE] for point in game["board"]
        )
        black_total = sum(
            point[BLACK] for point in game["board"]
        )

        self.assertEqual(white_total, 15)
        self.assertEqual(black_total, 15)

    def test_opponent(self):
        self.assertEqual(get_opponent(WHITE), BLACK)
        self.assertEqual(get_opponent(BLACK), WHITE)

    def test_white_direction(self):
        self.assertEqual(get_destination(WHITE, 1, 1), 24)

    def test_black_direction(self):
        self.assertEqual(get_destination(BLACK, 13, 1), 14)

    def test_dice(self):
        for _ in range(100):
            dice = roll_dice()

            self.assertIn(len(dice), [2, 4])

            for value in dice:
                self.assertGreaterEqual(value, 1)
                self.assertLessEqual(value, 6)


if __name__ == "__main__":
    unittest.main()
