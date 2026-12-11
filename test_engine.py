import unittest

from game_engine import (
    new_game,
    WHITE,
    BLACK,
    get_opponent,
    roll_dice,
)


class TestLongNardi(unittest.TestCase):

    def test_initial_position(self):
        game = new_game()

        self.assertEqual(game["board"][11][WHITE], 15)
        self.assertEqual(game["board"][23][BLACK], 15)

        white_total = sum(p[WHITE] for p in game["board"])
        black_total = sum(p[BLACK] for p in game["board"])

        self.assertEqual(white_total, 15)
        self.assertEqual(black_total, 15)

    def test_opponent(self):
        self.assertEqual(get_opponent(WHITE), BLACK)
        self.assertEqual(get_opponent(BLACK), WHITE)

    def test_dice(self):
        for _ in range(100):
            dice = roll_dice()

            self.assertIn(len(dice), [2, 4])

            for value in dice:
                self.assertIn(value, range(1, 7))


if __name__ == "__main__":
    unittest.main()
