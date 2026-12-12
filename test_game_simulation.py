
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

            self.assertEqual(
                on_board + off_board,
                engine.CHECKERS_PER_PLAYER,
                f"Нарушен баланс шашек игрока {player}"
            )

    def assert_finished_game_integrity(self, game):
        self.assertEqual(game["status"], "finished")

        self.assertIn(
            game["winner"],
            engine.PLAYERS
        )

        self.assertEqual(
            game["off"][game["winner"]],
            engine.CHECKERS_PER_PLAYER
        )

        self.assertEqual(
            engine.get_legal_turns(
                game,
                game["winner"]
            ),
            []
        )

    def simulate_game(self, seed):
        rng = random.Random(seed)

        game, opening = engine.start_game()

        self.assert_board_integrity(game)

        self.assertEqual(game["status"], "playing")
        self.assertIn(opening["first_player"], engine.PLAYERS)

        for turn_number in range(25):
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
                f"в партии, ход {turn_number}"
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
                    self.assert_finished_game_integrity(game)
                    break

            if game["status"] == "playing":
                game = engine.change_turn(game)

            self.assert_board_integrity(game)

        if game["status"] == "finished":
            self.assert_finished_game_integrity(game)

        return game

    def simulate_complete_game(self, seed):
        rng = random.Random(seed)
        game, opening = engine.start_game()

        self.assert_board_integrity(game)
        self.assertIn(opening["first_player"], engine.PLAYERS)

        def progress_score(state, player):
            return (
                state["off"][player] * engine.POINTS_COUNT
                + sum(
                    point[player] * engine.get_progress(player, index + 1)
                    for index, point in enumerate(state["board"])
                )
            )

        for turn_number in range(500):
            if game["status"] == "finished":
                break

            player = game["turn"]
            self.assertIn(player, engine.PLAYERS)

            if not game["dice"]:
                game = engine.begin_turn(game, player)

            legal_turns = engine.get_legal_turns(game, player)
            self.assertTrue(
                legal_turns,
                f"Нет вариантов хода в полной партии, ход {turn_number}"
            )

            scored_turns = []
            best_score = None

            for sequence in legal_turns:
                candidate = game

                for move in sequence:
                    candidate = engine.move_checker(
                        candidate,
                        player,
                        move["from"],
                        move["die"]
                    )

                score = progress_score(candidate, player)

                if best_score is None or score > best_score:
                    best_score = score
                    scored_turns = [sequence]
                elif score == best_score:
                    scored_turns.append(sequence)

            sequence = rng.choice(scored_turns)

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

        self.assert_finished_game_integrity(game)
        return game

    def test_complete_random_games_reach_a_valid_winner(self):
        for seed in (101, 202, 303, 404, 505):
            with self.subTest(seed=seed):
                self.simulate_complete_game(seed)

    def test_two_and_six_can_move_the_same_checker_eight_points(self):
        for first_die, second_die in ((2, 6), (6, 2)):
            with self.subTest(first_die=first_die, second_die=second_die):
                game = engine.new_game()
                game["status"] = "playing"
                game["turn"] = engine.WHITE
                game["dice"] = [2, 6]

                first_destination = engine.get_destination(
                    engine.WHITE, engine.HEADS[engine.WHITE], first_die
                )
                second_destination = engine.get_destination(
                    engine.WHITE, first_destination, second_die
                )

                legal_turns = engine.get_legal_turns(game, engine.WHITE)
                expected = [
                    {"from": engine.HEADS[engine.WHITE], "die": first_die},
                    {"from": first_destination, "die": second_die},
                ]
                self.assertIn(expected, legal_turns)

                after_first = engine.move_checker(
                    game, engine.WHITE,
                    engine.HEADS[engine.WHITE], first_die
                )
                self.assertEqual(after_first["dice"], [second_die])
                self.assertEqual(after_first["used_dice"], [first_die])
                self.assertTrue(
                    engine.can_move(
                        after_first, engine.WHITE,
                        first_destination, second_die
                    )
                )

                after_second = engine.move_checker(
                    after_first, engine.WHITE,
                    first_destination, second_die
                )
                self.assertEqual(after_second["dice"], [])
                self.assertEqual(
                    after_second["used_dice"], [first_die, second_die]
                )
                self.assertEqual(
                    after_second["board"][second_destination - 1][engine.WHITE],
                    1
                )

    def test_random_games_preserve_checker_counts(self):
        for game_number in range(8):
            with self.subTest(game=game_number):
                game = self.simulate_game(game_number)

                self.assertIn(
                    game["status"],
                    ("playing", "finished")
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
