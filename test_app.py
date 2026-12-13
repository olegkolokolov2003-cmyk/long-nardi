
import os
import unittest
from copy import deepcopy
from unittest.mock import MagicMock, patch

os.environ.setdefault(
    "SECRET_KEY",
    "test-secret-key-for-long-nardi-123456789"
)

import storage

REAL_SAVE_ROOM = storage.save_room

with patch.object(storage, "initialize_database"), \
     patch.object(storage, "load_rooms", return_value={}):
    import app as game_app

import game_engine as engine


class TestLongNardiApp(unittest.TestCase):

    def setUp(self):
        self.rooms_backup = game_app.rooms.copy()
        self.sid_backup = game_app.sid_to_room.copy()

        game_app.rooms.clear()
        game_app.sid_to_room.clear()

        self.save_patch = patch.object(
            game_app.storage,
            "save_room",
            return_value=True
        )
        self.save_mock = self.save_patch.start()

        self.clients = []

    def tearDown(self):
        for client in self.clients:
            if client.is_connected():
                client.disconnect()

        game_app.rooms.clear()
        game_app.rooms.update(self.rooms_backup)

        game_app.sid_to_room.clear()
        game_app.sid_to_room.update(self.sid_backup)

        self.save_patch.stop()

    def make_client(self):
        client = game_app.socketio.test_client(
            game_app.app
        )
        self.clients.append(client)
        return client

    @staticmethod
    def find_event(client, event_name):
        events = client.get_received()

        for event in events:
            if event["name"] == event_name:
                return event["args"][0]

        return None

    @staticmethod
    def has_error(client):
        return any(
            event["name"] == "game_error"
            for event in client.get_received()
        )

    def create_two_players(self):
        white_client = self.make_client()
        black_client = self.make_client()

        white_client.emit("create_game")

        created = self.find_event(
            white_client,
            "game_created"
        )

        self.assertIsNotNone(created)

        room_id = created["room_id"]

        black_client.emit(
            "join_game",
            {"room_id": room_id}
        )

        joined = self.find_event(
            black_client,
            "game_joined"
        )

        self.assertIsNotNone(joined)

        self.find_event(
            white_client,
            "game_joined"
        )

        room = game_app.rooms[room_id]

        self.assertEqual(
            room["game"]["status"],
            "playing"
        )

        return (
            white_client,
            black_client,
            room_id,
            created
        )

    def client_for_player(
        self,
        player,
        white_client,
        black_client
    ):
        return (
            white_client
            if player == engine.WHITE
            else black_client
        )

    @staticmethod
    def make_simple_white_game():
        game = engine.new_game()

        game["status"] = "playing"
        game["turn"] = engine.WHITE
        game["dice"] = [1]
        game["used_dice"] = []
        game["head_moves"] = 0

        game["board"] = [
            {
                engine.WHITE: 0,
                engine.BLACK: 0
            }
            for _ in range(engine.POINTS_COUNT)
        ]

        game["board"][engine.HEADS[engine.WHITE] - 1][
            engine.WHITE
        ] = engine.CHECKERS_PER_PLAYER

        return game

    def test_turn_routes_include_same_checker_two_then_six_path(self):
        game = self.make_simple_white_game()
        game["board"] = [
            {engine.WHITE: 0, engine.BLACK: 0}
            for _ in range(engine.POINTS_COUNT)
        ]
        game["board"][11][engine.WHITE] = 1
        game["dice"] = [2, 6]

        routes = game_app.get_allowed_turn_routes(
            game,
            engine.WHITE
        )

        self.assertTrue(
            any(
                route["from"] == 12
                and route["to"] == 4
                and [move["die"] for move in route["moves"]] == [2, 6]
                and [move["to"] for move in route["moves"]] == [10, 4]
                for route in routes
            )
        )

    def test_turn_routes_do_not_skip_blocked_intermediate_point(self):
        game = self.make_simple_white_game()
        game["board"] = [
            {engine.WHITE: 0, engine.BLACK: 0}
            for _ in range(engine.POINTS_COUNT)
        ]
        game["board"][11][engine.WHITE] = 1
        game["board"][9][engine.BLACK] = 1
        game["dice"] = [2, 6]

        routes = game_app.get_allowed_turn_routes(
            game,
            engine.WHITE
        )

        self.assertFalse(
            any(
                route["from"] == 12
                and route["to"] == 4
                and [move["die"] for move in route["moves"]] == [2, 6]
                for route in routes
            )
        )

    def test_home_page(self):
        response = game_app.app.test_client().get("/")

        self.assertEqual(response.status_code, 200)

    def test_invalid_invite_page(self):
        response = game_app.app.test_client().get(
            "/invite/INVALID"
        )

        self.assertEqual(response.status_code, 404)

    def test_valid_invite_page(self):
        response = game_app.app.test_client().get(
            "/invite/ABCDEF12"
        )

        self.assertEqual(response.status_code, 200)

    def test_health_endpoint(self):
        with patch.object(
            game_app.storage,
            "check_database",
            return_value=True
        ):
            response = game_app.app.test_client().get(
                "/health"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json["status"],
            "ok"
        )
        self.assertEqual(
            response.json["build"],
            "20261214-material-finish-16"
        )

    def test_health_endpoint_database_failure(self):
        with patch.object(
            game_app.storage,
            "check_database",
            return_value=False
        ):
            response = game_app.app.test_client().get(
                "/health"
            )

        self.assertEqual(response.status_code, 503)

    def test_create_game(self):
        client = self.make_client()
        client.emit("create_game")

        result = self.find_event(
            client,
            "game_created"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["player"], engine.WHITE)
        self.assertEqual(len(result["room_id"]), 8)
        self.assertTrue(result["player_token"])

        room = game_app.rooms[result["room_id"]]

        self.assertEqual(
            room["game"]["status"],
            "waiting"
        )

        server_sid = room["players"][engine.WHITE]

        self.assertIsNotNone(server_sid)
        self.assertEqual(
            game_app.sid_to_room.get(server_sid),
            result["room_id"]
        )

    def test_create_bot_game_assigns_virtual_opponent(self):
        client = self.make_client()
        with patch.object(game_app, "schedule_bot_turn"):
            client.emit("create_bot_game")

        created = self.find_event(client, "game_created")
        self.assertIsNotNone(created)
        self.assertTrue(created["bot"])
        self.assertEqual(created["player"], engine.WHITE)

        room = game_app.rooms[created["room_id"]]
        self.assertTrue(room["bot"])
        self.assertEqual(room["players"][engine.BLACK], game_app.BOT_SID)
        self.assertIn(room["players"][engine.WHITE], game_app.sid_to_room)
        self.assertEqual(
            game_app.sid_to_room[room["players"][engine.WHITE]],
            created["room_id"]
        )
        self.assertEqual(room["game"]["status"], "playing")
        self.assertTrue(game_app.both_players_connected(room))

    def test_player_can_play_two_then_six_with_the_same_checker(self):
        client = self.make_client()
        with patch.object(game_app, "schedule_bot_turn"):
            client.emit("create_bot_game")

        created = self.find_event(client, "game_created")
        room = game_app.rooms[created["room_id"]]
        game = engine.new_game()
        game["status"] = "playing"
        game["turn"] = engine.WHITE
        game["dice"] = [2, 6]
        game["used_dice"] = []
        game["head_moves"] = 0
        room["game"] = game

        game_app.broadcast_state(created["room_id"])
        initial_state = self.find_event(client, "game_state")
        self.assertIn(
            {"from": 24, "die": 2, "to": 22, "bear_off": False},
            initial_state["game"]["legal_moves"]
        )

        client.emit("move_checker", {"from": 24, "die": 2})
        after_first = self.find_event(client, "game_state")
        self.assertEqual(after_first["game"]["dice"], [6])
        self.assertEqual(after_first["game"]["used_dice"], [2])
        self.assertIn(
            {"from": 22, "die": 6, "to": 16, "bear_off": False},
            after_first["game"]["legal_moves"]
        )

        client.emit("move_checker", {"from": 22, "die": 6})
        after_second = self.find_event(client, "game_state")
        self.assertEqual(after_second["game"]["dice"], [])
        self.assertEqual(after_second["game"]["used_dice"], [2, 6])
        self.assertEqual(
            after_second["game"]["board"][15][engine.WHITE],
            1
        )

    def test_route_prefers_two_then_six_when_both_orders_are_legal(self):
        game = engine.new_game()
        game["status"] = "playing"
        game["turn"] = engine.WHITE
        game["dice"] = [6, 2]
        game["used_dice"] = []
        game["head_moves"] = 0

        routes = game_app.get_allowed_turn_routes(game, engine.WHITE)
        matching = [
            route for route in routes
            if route["from"] == 24 and route["to"] == 16
        ]

        self.assertIn([2, 6], [route["dice"] for route in matching])
        self.assertIn([6, 2], [route["dice"] for route in matching])
        self.assertEqual(matching[0]["dice"], [2, 6])

    def test_player_can_move_two_dice_as_one_valid_checker_route(self):
        client = self.make_client()
        with patch.object(game_app, "schedule_bot_turn"):
            client.emit("create_bot_game")

        created = self.find_event(client, "game_created")
        room_id = created["room_id"]
        room = game_app.rooms[room_id]
        game = engine.new_game()
        game["status"] = "playing"
        game["turn"] = engine.WHITE
        game["dice"] = [2, 6]
        game["used_dice"] = []
        game["head_moves"] = 0
        room["game"] = game

        routes = game_app.get_allowed_turn_routes(game, engine.WHITE)
        route = next(
            route for route in routes
            if route["from"] == 24
            and route["to"] == 16
            and route["dice"] == [2, 6]
        )
        self.assertEqual(
            [(move["from"], move["die"], move["to"])
             for move in route["moves"]],
            [(24, 2, 22), (22, 6, 16)]
        )

        client.get_received()
        client.emit("move_sequence", {
            "moves": [
                {"from": 24, "die": 2},
                {"from": 22, "die": 6}
            ]
        })

        events = client.get_received()
        state_event = next(
            event for event in events if event["name"] == "game_state"
        )
        payload = state_event["args"][0]
        state = payload["game"]
        self.assertEqual(state["dice"], [])
        self.assertEqual(state["used_dice"], [2, 6])
        self.assertEqual(state["board"][15][engine.WHITE], 1)
        self.assertEqual(state["board"][23][engine.WHITE], 14)
        self.assertEqual(payload["legal_routes"], [])

    def test_player_cannot_submit_route_that_skips_an_intermediate_point(self):
        client = self.make_client()
        with patch.object(game_app, "schedule_bot_turn"):
            client.emit("create_bot_game")

        created = self.find_event(client, "game_created")
        room = game_app.rooms[created["room_id"]]
        game = engine.new_game()
        game["status"] = "playing"
        game["turn"] = engine.WHITE
        game["dice"] = [2, 6]
        game["used_dice"] = []
        game["head_moves"] = 0
        game["board"][engine.HEADS[engine.BLACK] - 1][engine.BLACK] -= 1
        game["board"][21][engine.BLACK] = 1
        room["game"] = game
        before = deepcopy(game)

        client.emit("move_sequence", {
            "moves": [
                {"from": 24, "die": 2},
                {"from": 22, "die": 6}
            ]
        })

        error = self.find_event(client, "game_error")
        self.assertIsNotNone(error)
        self.assertEqual(room["game"], before)

    def test_bot_evaluation_prefers_connected_made_points(self):
        made_points = engine.new_game()
        made_points["board"] = [
            {engine.WHITE: 0, engine.BLACK: 0}
            for _ in range(engine.POINTS_COUNT)
        ]
        made_points["off"] = {engine.WHITE: 0, engine.BLACK: 0}

        scattered = deepcopy(made_points)
        connected_counts = [2, 2, 2, 2, 2, 5]
        scattered_counts = [1, 1, 1, 1, 1, 10]

        for progress, (connected, loose) in enumerate(
            zip(connected_counts, scattered_counts)
        ):
            point_number = (
                (engine.HEADS[engine.BLACK] - 1 - progress)
                % engine.POINTS_COUNT
            ) + 1
            made_points["board"][point_number - 1][engine.BLACK] = connected
            scattered["board"][point_number - 1][engine.BLACK] = loose

        self.assertGreater(
            game_app.evaluate_bot_position(made_points),
            game_app.evaluate_bot_position(scattered)
        )

    def test_bot_values_control_of_multiple_points_in_long_nardi(self):
        spread = engine.new_game()
        spread["board"] = [
            {engine.WHITE: 0, engine.BLACK: 0}
            for _ in range(engine.POINTS_COUNT)
        ]
        spread["off"] = {engine.WHITE: 0, engine.BLACK: 0}

        piled = deepcopy(spread)
        for progress in range(6):
            point_number = (
                (engine.HEADS[engine.BLACK] - 1 - progress)
                % engine.POINTS_COUNT
            ) + 1
            spread["board"][point_number - 1][engine.BLACK] = 1

        piled["board"][engine.HEADS[engine.BLACK] - 1][engine.BLACK] = 6

        self.assertGreater(
            game_app.evaluate_bot_position(spread),
            game_app.evaluate_bot_position(piled)
        )

    def test_bot_evaluation_strongly_prefers_bearing_off(self):
        on_board = engine.new_game()
        on_board["board"] = [
            {engine.WHITE: 0, engine.BLACK: 0}
            for _ in range(engine.POINTS_COUNT)
        ]
        on_board["off"] = {engine.WHITE: 0, engine.BLACK: 0}
        on_board["board"][engine.HEADS[engine.BLACK] - 1][engine.BLACK] = 15

        borne_off = deepcopy(on_board)
        borne_off["board"][engine.HEADS[engine.BLACK] - 1][engine.BLACK] = 14
        borne_off["off"][engine.BLACK] = 1

        self.assertGreater(
            game_app.evaluate_bot_position(borne_off),
            game_app.evaluate_bot_position(on_board)
        )

    def test_bot_chooses_a_maximum_legal_turn_without_mutating_game(self):
        game = engine.new_game()
        game["status"] = "playing"
        game["turn"] = engine.BLACK
        game["dice"] = [1, 2]
        game["used_dice"] = []
        before = deepcopy(game)

        legal_turns = engine.get_legal_turns(game, engine.BLACK)
        chosen = game_app.choose_bot_turn(game)

        self.assertIn(chosen, legal_turns)
        self.assertEqual(len(chosen), max(map(len, legal_turns)))
        self.assertEqual(game, before)

    def test_bot_selects_a_highest_scoring_legal_turn(self):
        game = engine.new_game()
        game["status"] = "playing"
        game["turn"] = engine.BLACK
        game["dice"] = [2, 5]
        game["used_dice"] = []

        legal_turns = engine.get_legal_turns(game, engine.BLACK)
        self.assertTrue(legal_turns)

        best_score = max(
            game_app.evaluate_bot_position(
                self.apply_bot_sequence(game, sequence)
            )
            for sequence in legal_turns
        )
        chosen = game_app.choose_bot_turn(game)
        chosen_score = game_app.evaluate_bot_position(
            self.apply_bot_sequence(game, chosen)
        )

        self.assertEqual(chosen_score, best_score)

    @staticmethod
    def apply_bot_sequence(game, sequence):
        candidate = deepcopy(game)
        for move in sequence:
            candidate = engine.move_checker(
                candidate,
                engine.BLACK,
                move["from"],
                move["die"]
            )
        return candidate

    def test_bot_turns_preserve_checker_counts_over_many_positions(self):
        import random

        rng = random.Random(20261212)

        for game_number in range(4):
            game, _ = engine.start_game()

            for turn_index in range(120):
                if game["status"] == "finished":
                    break

                player = game["turn"]
                if not game["dice"] and not game["used_dice"]:
                    game = engine.begin_turn(game, player)

                legal_turns = engine.get_legal_turns(game, player)
                self.assertTrue(legal_turns)

                if player == engine.BLACK:
                    sequence = game_app.choose_bot_turn(game)
                    self.assertIn(sequence, legal_turns)
                else:
                    sequence = rng.choice(legal_turns)

                for move in sequence:
                    game = engine.move_checker(
                        game,
                        player,
                        move["from"],
                        move["die"]
                    )

                for color in engine.PLAYERS:
                    self.assertEqual(
                        sum(point[color] for point in game["board"])
                        + game["off"][color],
                        engine.CHECKERS_PER_PLAYER,
                        msg=f"game={game_number}, turn={turn_index}, player={color}"
                    )

                if game["status"] != "finished":
                    game = engine.change_turn(game)

            self.assertIn(game["status"], ("playing", "finished"))

    def test_bot_completes_legal_turn_and_returns_turn_to_human(self):
        client = self.make_client()
        with patch.object(game_app, "schedule_bot_turn"):
            client.emit("create_bot_game")

        created = self.find_event(client, "game_created")
        room_id = created["room_id"]
        room = game_app.rooms[room_id]
        room["game"]["turn"] = engine.BLACK
        room["game"]["dice"] = []
        room["game"]["used_dice"] = []
        room["game"]["head_moves"] = 0

        before = deepcopy(room["game"]["board"])
        client.get_received()
        with patch.object(game_app.socketio, "sleep"):
            game_app.run_bot_turn(room_id)

        bot_events = client.get_received()
        visible_states = [
            event for event in bot_events
            if event["name"] == "game_state"
        ]
        self.assertGreaterEqual(
            len(visible_states),
            3,
            "The bot roll, checker moves, and completed turn must be broadcast."
        )

        updated = room["game"]
        self.assertEqual(updated["status"], "playing")
        self.assertEqual(updated["turn"], engine.WHITE)
        self.assertEqual(updated["dice"], [])
        self.assertEqual(updated["used_dice"], [])
        self.assertNotEqual(updated["board"], before)

        for player in engine.PLAYERS:
            self.assertEqual(
                sum(point[player] for point in updated["board"])
                + updated["off"][player],
                engine.CHECKERS_PER_PLAYER
            )

    def test_human_turn_schedules_bot_response(self):
        client = self.make_client()
        with patch.object(game_app, "schedule_bot_turn"):
            client.emit("create_bot_game")
        created = self.find_event(client, "game_created")
        room = game_app.rooms[created["room_id"]]

        game = deepcopy(room["game"])
        game["turn"] = engine.WHITE
        game["dice"] = [1]
        game["used_dice"] = []
        room["game"] = game

        next_game = deepcopy(game)
        next_game["turn"] = engine.BLACK
        next_game["dice"] = []
        next_game["used_dice"] = []

        with patch.object(
            game_app.engine,
            "change_turn",
            return_value=next_game
        ), patch.object(
            game_app,
            "schedule_bot_turn"
        ) as schedule:
            client.emit("finish_turn")

        schedule.assert_called_once_with(created["room_id"])
        self.assertEqual(room["game"]["turn"], engine.BLACK)

    def test_bot_game_requires_human_connection_after_reconnect(self):
        client = self.make_client()
        with patch.object(game_app, "schedule_bot_turn"):
            client.emit("create_bot_game")

        created = self.find_event(client, "game_created")
        room = game_app.rooms[created["room_id"]]
        client.disconnect()
        self.assertFalse(game_app.both_players_connected(room))

        replacement = self.make_client()
        replacement.emit("reconnect_game", {
            "room_id": created["room_id"],
            "player_token": created["player_token"]
        })
        rejoined = self.find_event(replacement, "game_rejoined")
        self.assertIsNotNone(rejoined)
        self.assertEqual(room["players"][engine.BLACK], game_app.BOT_SID)
        self.assertTrue(game_app.both_players_connected(room))

    def test_create_room_passes_real_storage_validation(self):
        connection_context = MagicMock()
        connection = connection_context.__enter__.return_value

        with patch.object(
            game_app.storage,
            "get_connection",
            return_value=connection_context
        ), patch.object(
            game_app.storage,
            "save_room",
            wraps=REAL_SAVE_ROOM
        ) as real_save:
            room_id = game_app.create_room()

        self.assertIsNotNone(room_id)
        self.assertIn(room_id, game_app.rooms)
        self.assertEqual(
            game_app.rooms[room_id]["game"]["status"],
            "waiting"
        )
        real_save.assert_called_once()
        connection.execute.assert_called_once()

        saved_data = connection.execute.call_args[0][1][1]
        import json
        self.assertEqual(
            json.loads(saved_data)["game"]["status"],
            "waiting"
        )

    def test_create_game_database_failure(self):
        self.save_mock.side_effect = RuntimeError(
            "Database unavailable"
        )

        client = self.make_client()
        client.emit("create_game")

        self.assertTrue(self.has_error(client))
        self.assertEqual(game_app.rooms, {})

    def test_invalid_room_code(self):
        client = self.make_client()

        client.emit(
            "join_game",
            {"room_id": "INVALID"}
        )

        self.assertTrue(self.has_error(client))

    def test_join_missing_room(self):
        client = self.make_client()

        client.emit(
            "join_game",
            {"room_id": "ABCDEF12"}
        )

        self.assertTrue(self.has_error(client))

    def test_join_rolls_back_when_database_save_fails(self):
        creator = self.make_client()
        creator.emit("create_game")
        created = self.find_event(creator, "game_created")
        self.assertIsNotNone(created)

        room_id = created["room_id"]
        room_before = deepcopy(game_app.rooms[room_id])
        joiner = self.make_client()

        self.save_mock.side_effect = RuntimeError(
            "Database unavailable"
        )

        joiner.emit(
            "join_game",
            {"room_id": room_id}
        )

        self.assertTrue(self.has_error(joiner))
        self.assertEqual(
            game_app.rooms[room_id],
            room_before
        )
        self.assertEqual(
            len(game_app.sid_to_room),
            1
        )
        self.assertEqual(
            game_app.sid_to_room.get(
                room_before["players"][engine.WHITE]
            ),
            room_id
        )
        self.assertEqual(
            game_app.rooms[room_id]["game"]["status"],
            "waiting"
        )

    def test_second_player_joins_and_starts_game(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        room = game_app.rooms[room_id]

        self.assertIsNotNone(
            room["players"][engine.WHITE]
        )
        self.assertIsNotNone(
            room["players"][engine.BLACK]
        )

        self.assertEqual(
            room["game"]["status"],
            "playing"
        )

        self.assertIn(
            room["game"]["turn"],
            engine.PLAYERS
        )

    def test_joining_started_game_is_rejected(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        third_client = self.make_client()

        third_client.emit(
            "join_game",
            {"room_id": room_id}
        )

        self.assertTrue(self.has_error(third_client))

    def test_player_cannot_create_two_rooms(self):
        client = self.make_client()

        client.emit("create_game")
        self.find_event(client, "game_created")

        client.emit("create_game")

        self.assertTrue(self.has_error(client))
        self.assertEqual(len(game_app.rooms), 1)

    def test_wrong_player_cannot_roll_dice(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        game = game_app.rooms[room_id]["game"]
        wrong_player = (
            engine.BLACK
            if game["turn"] == engine.WHITE
            else engine.WHITE
        )

        client = self.client_for_player(
            wrong_player,
            white,
            black
        )

        client.emit("roll_dice")

        self.assertTrue(self.has_error(client))
        self.assertEqual(
            game_app.rooms[room_id]["game"]["dice"],
            game["dice"]
        )

    def test_current_player_can_roll_dice(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        game = game_app.rooms[room_id]["game"]

        client = self.client_for_player(
            game["turn"],
            white,
            black
        )

        client.emit("roll_dice")

        updated_game = game_app.rooms[room_id]["game"]

        self.assertTrue(updated_game["dice"])
        self.assertTrue(
            all(1 <= die <= 6 for die in updated_game["dice"])
        )

    def test_player_cannot_roll_twice_in_one_turn(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        game = game_app.rooms[room_id]["game"]

        client = self.client_for_player(
            game["turn"],
            white,
            black
        )

        client.emit("roll_dice")

        self.find_event(white, "game_state")
        self.find_event(black, "game_state")

        previous_dice = (
            game_app.rooms[room_id]["game"]["dice"].copy()
        )

        client.emit("roll_dice")

        self.assertTrue(self.has_error(client))
        self.assertEqual(
            game_app.rooms[room_id]["game"]["dice"],
            previous_dice
        )

    def test_illegal_move_is_rejected(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        game = game_app.rooms[room_id]["game"]

        client = self.client_for_player(
            game["turn"],
            white,
            black
        )

        client.emit("roll_dice")

        self.find_event(white, "game_state")
        self.find_event(black, "game_state")

        game = game_app.rooms[room_id]["game"]
        previous_board = [
            point.copy()
            for point in game["board"]
        ]

        client.emit(
            "move_checker",
            {"from": 1, "die": game["dice"][0]}
        )

        self.assertTrue(self.has_error(client))
        self.assertEqual(
            game_app.rooms[room_id]["game"]["board"],
            previous_board
        )

    def test_legal_move_is_accepted(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        game = game_app.rooms[room_id]["game"]
        player = game["turn"]

        client = self.client_for_player(
            player,
            white,
            black
        )

        client.emit("roll_dice")

        self.find_event(white, "game_state")
        self.find_event(black, "game_state")

        game = game_app.rooms[room_id]["game"]

        moves = game_app.get_allowed_first_moves(
            game,
            player
        )

        self.assertTrue(moves)

        move = moves[0]

        self.assertIn("from", move)
        self.assertIn("die", move)
        self.assertIn("to", move)
        self.assertIn("bear_off", move)

        previous_board = [
            point.copy()
            for point in game["board"]
        ]

        client.emit(
            "move_checker",
            move
        )

        updated_game = game_app.rooms[room_id]["game"]

        self.assertNotEqual(
            updated_game["board"],
            previous_board
        )

        self.assertIn(
            move["die"],
            updated_game["used_dice"]
        )

    def test_broadcast_sends_player_specific_legal_moves(self):
        white, black, room_id, created = self.create_two_players()

        game = game_app.rooms[room_id]["game"]
        current_player = game["turn"]

        # The opening roll-off chooses the starter; start_game() then rolls the first turn.
        expected_moves = game_app.get_allowed_first_moves(
            game,
            current_player
        )
        self.assertTrue(expected_moves)

        white.get_received()
        black.get_received()

        game_app.broadcast_state(room_id)

        white_state = self.find_event(white, "game_state")
        black_state = self.find_event(black, "game_state")

        self.assertIsNotNone(white_state)
        self.assertIsNotNone(black_state)

        states = {
            white_state["player"]: white_state,
            black_state["player"]: black_state
        }

        self.assertEqual(
            states[current_player]["game"]["legal_moves"],
            expected_moves
        )
        self.assertEqual(
            states[engine.get_opponent(current_player)]["game"]["legal_moves"],
            []
        )

        for state in (white_state, black_state):
            self.assertEqual(state["room_id"], room_id)
            self.assertEqual(state["game"]["status"], "playing")

        for move in expected_moves:
            self.assertEqual(
                set(move),
                {"from", "die", "to", "bear_off"}
            )

    def test_server_move_metadata_contains_correct_destination(self):
        game = self.make_simple_white_game()

        moves = game_app.get_allowed_first_moves(
            game,
            engine.WHITE
        )

        self.assertTrue(moves)

        for move in moves:
            self.assertEqual(
                move["to"],
                engine.get_destination(
                    engine.WHITE,
                    move["from"],
                    move["die"]
                )
            )
            self.assertFalse(move["bear_off"])

    def test_server_move_metadata_marks_bearing_off(self):
        game = engine.new_game()

        game["status"] = "playing"
        game["turn"] = engine.WHITE
        game["dice"] = [6]
        game["used_dice"] = []
        game["head_moves"] = 0

        game["board"] = [
            {
                engine.WHITE: 0,
                engine.BLACK: 0
            }
            for _ in range(engine.POINTS_COUNT)
        ]

        game["board"][6 - 1][engine.WHITE] = 1

        moves = game_app.get_allowed_first_moves(
            game,
            engine.WHITE
        )

        self.assertEqual(len(moves), 1)

        self.assertEqual(moves[0]["from"], 6)
        self.assertEqual(moves[0]["die"], 6)
        self.assertIsNone(moves[0]["to"])
        self.assertTrue(moves[0]["bear_off"])

    def test_server_does_not_mark_normal_move_as_bearing_off(self):
        game = self.make_simple_white_game()

        moves = game_app.get_allowed_first_moves(
            game,
            engine.WHITE
        )

        self.assertTrue(moves)

        for move in moves:
            self.assertIs(move["bear_off"], False)
            self.assertIsNotNone(move["to"])

    def test_opponent_does_not_receive_current_player_legal_moves(self):
        game = self.make_simple_white_game()

        game["dice"] = [1, 2]

        current_player_moves = (
            game_app.get_allowed_first_moves(
                game,
                engine.WHITE
            )
        )

        opponent_moves = (
            game_app.get_allowed_first_moves(
                game,
                engine.BLACK
            )
        )

        self.assertTrue(current_player_moves)
        self.assertEqual(opponent_moves, [])

    def test_cannot_finish_turn_before_using_available_moves(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        game = game_app.rooms[room_id]["game"]
        player = game["turn"]

        client = self.client_for_player(
            player,
            white,
            black
        )

        client.emit("roll_dice")

        self.find_event(white, "game_state")
        self.find_event(black, "game_state")

        client.emit("finish_turn")

        self.assertTrue(self.has_error(client))
        self.assertEqual(
            game_app.rooms[room_id]["game"]["turn"],
            player
        )

    def test_player_can_finish_turn_when_all_moves_are_blocked(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        game = game_app.rooms[room_id]["game"]
        player = game["turn"]
        opponent = engine.get_opponent(player)

        game["board"] = [
            {
                engine.WHITE: 0,
                engine.BLACK: 0
            }
            for _ in range(engine.POINTS_COUNT)
        ]

        start_point = 11 if player == engine.WHITE else 7
        game["board"][start_point - 1][player] = 1

        for die in (1, 2):
            destination = engine.get_destination(
                player,
                start_point,
                die
            )
            game["board"][destination - 1][opponent] = 1

        game["dice"] = [1, 2]
        game["used_dice"] = []
        game["head_moves"] = 0

        self.assertFalse(
            any(
                engine.get_legal_turns(game, player)
            )
        )

        white.get_received()
        black.get_received()

        client = self.client_for_player(
            player,
            white,
            black
        )
        client.emit("finish_turn")

        updated = game_app.rooms[room_id]["game"]
        self.assertEqual(
            updated["turn"],
            opponent
        )
        self.assertEqual(updated["dice"], [])
        self.assertEqual(updated["used_dice"], [])

        white_state = self.find_event(white, "game_state")
        black_state = self.find_event(black, "game_state")

        self.assertIsNotNone(white_state)
        self.assertIsNotNone(black_state)
        self.assertEqual(white_state["game"]["turn"], opponent)
        self.assertEqual(black_state["game"]["turn"], opponent)

    def test_valid_player_can_reconnect(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        new_client = self.make_client()

        new_client.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": created["player_token"]
            }
        )

        result = self.find_event(
            new_client,
            "game_rejoined"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["player"], engine.WHITE)

        server_sid = game_app.rooms[room_id]["players"][engine.WHITE]

        self.assertIsNotNone(server_sid)
        self.assertEqual(
            game_app.sid_to_room.get(server_sid),
            room_id
        )

    def test_reconnect_restores_exact_mid_turn_state_and_legal_moves(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        room = game_app.rooms[room_id]
        game = room["game"]
        player = game["turn"]
        player_client = self.client_for_player(
            player,
            white,
            black
        )

        legal_turns = engine.get_legal_turns(game, player)
        self.assertTrue(legal_turns)
        self.assertTrue(legal_turns[0])

        first_move = legal_turns[0][0]
        player_client.emit(
            "move_checker",
            {
                "from": first_move["from"],
                "die": first_move["die"]
            }
        )

        updated_game = room["game"]
        expected_state = game_app.public_game_state(updated_game)
        expected_legal_moves = game_app.get_allowed_first_moves(
            updated_game,
            player
        )
        player_token = room["player_tokens"][player]

        new_client = self.make_client()
        new_client.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": player_token
            }
        )

        events = new_client.get_received()
        rejoined = next(
            (
                event["args"][0]
                for event in events
                if event["name"] == "game_rejoined"
            ),
            None
        )
        state_event = next(
            (
                event["args"][0]
                for event in events
                if event["name"] == "game_state"
            ),
            None
        )

        self.assertIsNotNone(rejoined)
        self.assertIsNotNone(state_event)
        self.assertEqual(state_event["player"], player)
        self.assertEqual(state_event["game"], {
            **expected_state,
            "legal_moves": expected_legal_moves
        })

    def test_failed_reconnect_keeps_previous_connection(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        room = game_app.rooms[room_id]
        old_sid = room["players"][engine.WHITE]
        other_sid = room["players"][engine.BLACK]
        self.assertIsNotNone(old_sid)
        self.assertIsNotNone(other_sid)

        new_client = self.make_client()
        self.save_mock.side_effect = RuntimeError(
            "Database unavailable"
        )

        new_client.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": created["player_token"]
            }
        )

        self.assertTrue(self.has_error(new_client))
        self.assertIsNone(
            self.find_event(new_client, "game_rejoined")
        )
        self.assertEqual(
            game_app.rooms[room_id]["players"][engine.WHITE],
            old_sid
        )
        self.assertEqual(
            game_app.sid_to_room.get(old_sid),
            room_id
        )
        self.assertEqual(
            set(game_app.sid_to_room),
            {old_sid, other_sid}
        )

    def test_invalid_reconnect_token_is_rejected(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        new_client = self.make_client()

        new_client.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": "wrong-token"
            }
        )

        self.assertTrue(self.has_error(new_client))
        self.assertIsNone(
            self.find_event(new_client, "game_rejoined")
        )

    def test_reconnect_replaces_old_connection(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        old_server_sid = (
            game_app.rooms[room_id]["players"][engine.WHITE]
        )

        self.assertIsNotNone(old_server_sid)

        new_client = self.make_client()

        new_client.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": created["player_token"]
            }
        )

        self.assertIsNotNone(
            self.find_event(new_client, "game_rejoined")
        )

        self.assertIsNotNone(
            self.find_event(white, "session_replaced")
        )

        self.assertNotIn(
            old_server_sid,
            game_app.sid_to_room
        )

        new_server_sid = (
            game_app.rooms[room_id]["players"][engine.WHITE]
        )

        self.assertIsNotNone(new_server_sid)
        self.assertNotEqual(
            old_server_sid,
            new_server_sid
        )

        self.assertEqual(
            game_app.sid_to_room.get(new_server_sid),
            room_id
        )

    def test_disconnected_opponent_cannot_play_until_reconnected(self):
        white, black, room_id, created = self.create_two_players()
        room = game_app.rooms[room_id]
        current_player = room["game"]["turn"]

        if current_player == engine.WHITE:
            active_client = white
            disconnected_client = black
            reconnect_token = room["player_tokens"][engine.BLACK]
            reconnect_player = engine.BLACK
        else:
            active_client = black
            disconnected_client = white
            reconnect_token = created["player_token"]
            reconnect_player = engine.WHITE

        disconnected_client.disconnect()

        before = deepcopy(room["game"])
        active_client.emit("roll_dice")
        self.assertTrue(self.has_error(active_client))
        self.assertEqual(room["game"], before)

        active_client.emit(
            "move_checker",
            {"from": 1, "die": 1}
        )
        self.assertTrue(self.has_error(active_client))
        self.assertEqual(room["game"], before)

        active_client.emit("finish_turn")
        self.assertTrue(self.has_error(active_client))
        self.assertEqual(room["game"], before)

        replacement = self.make_client()
        replacement.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": reconnect_token
            }
        )

        rejoined = self.find_event(replacement, "game_rejoined")
        self.assertIsNotNone(rejoined)
        self.assertEqual(rejoined["player"], reconnect_player)

        active_client.emit("roll_dice")

        self.assertTrue(room["game"]["dice"])
        self.assertEqual(room["game"]["turn"], current_player)

    def test_disconnect_notifies_opponent(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        white.disconnect()

        notification = self.find_event(
            black,
            "opponent_disconnected"
        )

        self.assertIsNotNone(notification)

        self.assertIsNone(
            game_app.rooms[room_id]["players"][engine.WHITE]
        )

    def test_roll_is_rolled_back_when_database_fails(self):
        white, black, room_id, created = (
            self.create_two_players()
        )

        game = game_app.rooms[room_id]["game"]
        player = game["turn"]

        client = self.client_for_player(
            player,
            white,
            black
        )

        previous_game = deepcopy(game)

        self.save_mock.side_effect = RuntimeError(
            "Database unavailable"
        )

        client.emit("roll_dice")

        self.assertTrue(self.has_error(client))

        self.assertEqual(
            game_app.rooms[room_id]["game"],
            previous_game
        )


    def test_board_photo_is_served_same_origin_and_cached(self):
        original_cache = game_app._board_image_bytes
        game_app._board_image_bytes = None

        response = MagicMock()
        response.__enter__.return_value = response
        response.headers.get_content_type.return_value = "image/jpeg"
        response.read.return_value = b"\\xff\\xd8fake-jpeg\\xff\\xd9"

        client = game_app.app.test_client()
        try:
            with patch.object(game_app, "urlopen", return_value=response) as fetch:
                first = client.get("/board-art.jpg")
                second = client.get("/board-art.jpg")

            self.assertEqual(first.status_code, 200)
            self.assertEqual(first.mimetype, "image/jpeg")
            self.assertEqual(first.data, b"\\xff\\xd8fake-jpeg\\xff\\xd9")
            self.assertEqual(second.data, first.data)
            fetch.assert_called_once()
        finally:
            game_app._board_image_bytes = original_cache

if __name__ == "__main__":
    unittest.main()
