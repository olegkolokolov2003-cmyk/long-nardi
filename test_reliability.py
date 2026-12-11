
    def test_new_connection_replaces_old_connection(self):
        white, black, room_id, white_token, black_token = (
            self.create_two_players()
        )

        old_sid = server.rooms[room_id]["players"]["white"]

        reconnect = self.new_client()

        reconnect.emit(
            "reconnect_game",
            {
                "room_id": room_id,
                "player_token": white_token
            }
        )

        result = self.get_event(reconnect, "game_rejoined")
        self.assertIsNotNone(result)

        replaced = self.get_event(white, "session_replaced")
        self.assertIsNotNone(replaced)

        new_sid = server.rooms[room_id]["players"]["white"]

        self.assertIsNotNone(new_sid)
        self.assertNotEqual(old_sid, new_sid)

        self.assertNotIn(old_sid, server.sid_to_room)
        self.assertEqual(
            server.sid_to_room.get(new_sid),
            room_id
        )
