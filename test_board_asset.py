import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


class TestBoardAsset(unittest.TestCase):

    def test_both_checker_textures_are_valid_svg_assets(self):
        for filename in ("checker-white.svg", "checker-black.svg"):
            with self.subTest(filename=filename):
                path = Path(__file__).parent / "static" / filename
                root = ET.parse(path).getroot()
                self.assertTrue(root.tag.endswith("svg"))
                self.assertEqual(root.attrib.get("viewBox"), "0 0 128 128")
                self.assertTrue(any(
                    element.tag.endswith("radialGradient")
                    for element in root.iter()
                ))

    def test_player_turn_message_matches_the_actual_dice_state(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn('showMessage("Твой ход — брось кости.")', source)
        self.assertIn('Нет доступных ходов — автоматически передаём ход.', source)
        self.assertIn('socket.emit("finish_turn")', source)
        self.assertIn('Обе кости можно пройти одной шашкой.', source)

    def test_uploaded_photographic_board_and_six_slots_per_quadrant(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text(
            encoding="utf-8"
        )
        asset = Path(__file__).parent / "static" / "34cf91da-bb09-4854-a247-439d5e1f26d3.png"
        data = asset.read_bytes()
        self.assertTrue(data.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10])))
        self.assertIn(
            'this.load.image("board-art", "/static/34cf91da-bb09-4854-a247-439d5e1f26d3.png?v=20261214-new-board-01")',
            source
        )
        self.assertIn('this.add.image(WIDTH / 2, HEIGHT / 2, "board-art")', source)
        self.assertIn("board.setDisplaySize(WIDTH, HEIGHT)", source)
        self.assertIn("topBaseY: 34", source)
        self.assertIn("bottomBaseY: 641", source)
        self.assertIn(
            "pointCenters: [98, 138, 178, 219, 259, 299, 377, 418, 457, 498, 538, 579]",
            source
        )
        self.assertNotIn("board-photo.webp", source)
        self.assertNotIn("drawPoint(graphics, point)", source)

    def test_client_uses_combined_routes_and_renders_dice_on_the_board(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn("currentState?.legal_routes", source)
        self.assertIn('socket.emit("move_sequence"', source)
        self.assertNotIn("БРОСОК КОСТЕЙ", source)
        self.assertNotIn("БРОСЬТЕ", source)
        self.assertIn("const centerX = 337.5;", source)
        self.assertIn("ease: \"Bounce.easeOut\"", source)
        self.assertIn("die.x = targetX + direction * 178;", source)
        self.assertIn("die.y = targetY - 132 - index * 12;", source)
        self.assertIn("const size = isDoubleRoll ? 27 : 34;", source)
        self.assertIn("const shadow = this.add.ellipse(", source)
        self.assertIn("this.addDynamic(shadow);", source)
        self.assertIn("alpha: 0.34,", source)
        self.assertIn("angle: 0,", source)
        self.assertNotIn("const size = isDoubleRoll ? 30 : 42;", source)
        self.assertIn('this.load.image("board-art", "/static/34cf91da-bb09-4854-a247-439d5e1f26d3.png?v=20261214-new-board-01")', source)
        self.assertIn('this.load.svg(`die-${value}`', source)
        self.assertIn('setDisplaySize(size, size)', source)

    def test_mobile_board_keeps_its_native_aspect_ratio(self):
        source = (Path(__file__).parent / "static" / "style.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("aspect-ratio: 1 / 1;", source)
        self.assertIn("#board-container {\n        min-height: 0;", source)
        self.assertNotIn("min-height: 220px", source)

    def test_legacy_dom_dice_are_removed_and_phaser_owns_the_dice(self):
        html = (Path(__file__).parent / "templates" / "index.html").read_text(
            encoding="utf-8"
        )
        client = (Path(__file__).parent / "static" / "game.js").read_text(
            encoding="utf-8"
        )
        styles = (Path(__file__).parent / "static" / "style.css").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("dice-display", html)
        self.assertNotIn("dice-display", client)
        self.assertNotIn(".dice-display", styles)
        self.assertIn("drawBoardDice(game)", client)
        self.assertIn('this.load.svg(`die-${value}`', client)

    def test_board_taps_ignore_the_non_playable_center_gap(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("x > BOARD_GEOMETRY.centerGapLeft && x < BOARD_GEOMETRY.centerGapRight", source)

    def test_bear_off_hit_zones_do_not_overlap_outer_playable_points(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("this.add.zone(651, 535, 34, 190)", source)
        self.assertIn("this.add.zone(24, 140, 34, 190)", source)
        self.assertIn('this.add.text(639, 535, "БЕЛЫЕ\\n"', source)
        self.assertIn('this.add.text(36, 140, "ЧЁРНЫЕ\\n"', source)
        self.assertNotIn("this.add.zone(630, 515, 70, 120)", source)
        self.assertNotIn("this.add.zone(45, 160, 70, 120)", source)

    def test_legal_move_hints_render_above_checker_images(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn("setDepth(20)", source)
        self.assertIn("setDepth(21)", source)
        self.assertIn('this.input.on("pointerdown"', source)
        self.assertIn("pointer.isDown", source)
        self.assertIn("pointer.worldX", source)
        self.assertIn("pointer.worldY", source)
        self.assertIn("this.handlePointClick(point)", source)
        self.assertIn("zone.setVisible(false)", source)
        self.assertNotIn("checker.setInteractive(", source)
        self.assertIn("checker.setDisplaySize(33, 33)", source)
        self.assertNotIn("String(count)", source)
        self.assertIn("halo.strokeCircle(0, 0, 12)", source)
        self.assertIn("duration: 820", source)
        self.assertIn("function getCheckerSpacing(count, side)", source)
        self.assertIn("BOARD_GEOMETRY.stackTravel[side] / 14", source)
        self.assertNotIn("BOARD_GEOMETRY.stackTravel / (visible - 1)", source)
        self.assertIn("getCheckerStackY(pos.side, visible)", source)
        self.assertIn("const squash = 1 + Math.sin(Math.PI * t) * 0.035;", source)
        self.assertNotIn("13.5", source)

    def test_single_die_step_keeps_checker_selected_for_legal_continuation(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn("preferredNextPoint =", source)
        self.assertIn("route.moves.length === 1", source)
        self.assertIn("Number.isInteger(route.moves[0].to)", source)
        self.assertIn("nextMoves.some(move => move.from === continuationPoint)", source)

    def test_checker_continuation_reads_top_level_server_legal_moves(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn(
            "data.game?.legal_moves ?? data.legal_moves ?? []",
            source
        )

    def test_checker_continuation_is_selected_before_single_board_render(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        start = source.index("const continuationPoint = preferredNextPoint;")
        end = source.index('if (data.game?.status === "finished")', start)
        continuation = source[start:end]
        self.assertIn("selectedPoint = continuationPoint;", continuation)
        self.assertIn("updateBoard(data);", continuation)
        self.assertNotIn("boardScene.renderState(data)", continuation)

    def test_selected_checker_survives_using_one_die_from_same_roll(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        start = source.index("const previousDice = [...(previousGame?.dice || [])];")
        end = source.index("lastTurnKey = newTurnKey;", start)
        selection_logic = source[start:end]
        self.assertIn("remainingDiceBelongToRoll", selection_logic)
        self.assertIn("previousGame.turn !== game.turn", selection_logic)
        self.assertIn("previousDice.splice(index, 1)", selection_logic)
        self.assertNotIn("previousTurnKey !== newTurnKey", selection_logic)

    def test_client_loads_hires_checker_and_six_dice_assets(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn('this.load.svg("checker-white", "/static/checker-white.svg?v=20261214-walnut-01"', source)
        self.assertIn('this.load.svg("checker-black", "/static/checker-black.svg?v=20261214-walnut-01"', source)
        self.assertIn('this.load.svg(`die-${value}`', source)
        self.assertIn('resolution: 3.2', source)
        self.assertIn('this.add.image(position.x, y, texture)', source)
        for value in range(1, 7):
            path = Path(__file__).parent / "static" / f"die-{value}.svg"
            root = ET.parse(path).getroot()
            self.assertEqual(root.attrib.get("viewBox"), "0 0 128 128")
            self.assertEqual(root.attrib.get("width"), "256")
            self.assertEqual(root.attrib.get("height"), "256")

    def test_each_die_face_has_correctly_arranged_pips(self):
        expected_centers = {
            1: {(64, 64)},
            2: {(38, 38), (90, 90)},
            3: {(38, 38), (64, 64), (90, 90)},
            4: {(38, 38), (90, 38), (38, 90), (90, 90)},
            5: {(38, 38), (90, 38), (64, 64), (38, 90), (90, 90)},
            6: {
                (38, 34), (90, 34),
                (38, 64), (90, 64),
                (38, 94), (90, 94)
            }
        }
        for value in range(1, 7):
            with self.subTest(die=value):
                path = Path(__file__).parent / "static" / f"die-{value}.svg"
                root = ET.parse(path).getroot()
                pips = [
                    element for element in root.iter()
                    if element.tag.endswith("circle")
                    and element.attrib.get("r") == "8.5"
                ]
                centers = {
                    (float(pip.attrib["cx"]), float(pip.attrib["cy"]))
                    for pip in pips
                }
                self.assertEqual(centers, expected_centers[value])

    def test_dice_roll_preserves_their_rendered_size(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("const baseScaleX = die.scaleX;", source)
        self.assertIn("const baseScaleY = die.scaleY;", source)
        self.assertIn("die.setScale(baseScaleX * 0.58, baseScaleY * 0.58);", source)
        self.assertIn("scaleX: baseScaleX,", source)
        self.assertIn("scaleY: baseScaleY,", source)

    def test_checker_moves_use_smooth_arcing_hops(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("animateCheckerHop(checker, targetX, targetY", source)
        self.assertIn("Math.sin(Math.PI * t) * 0.035", source)
        self.assertIn("const baseScaleX = checker.scaleX;", source)
        self.assertIn("checker.setScale(baseScaleX, baseScaleY);", source)
        self.assertIn("() => fly(index + 1)", source)
        self.assertNotIn("duration: 850,\n                        ease: \"Cubic.easeInOut\"", source)


    def test_turn_pass_is_automatic_and_manual_button_is_removed(self):
        html = (Path(__file__).parent / "templates" / "index.html").read_text()
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertNotIn('id="finish-turn"', html)
        self.assertIn('socket.emit("finish_turn")', source)
        self.assertIn("data.players?.white", source)
        self.assertIn("data.players?.black", source)

    def test_checker_stack_render_and_move_animation_share_new_board_geometry(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn("BOARD_GEOMETRY.topBaseY + i * spacing", source)
        self.assertIn("BOARD_GEOMETRY.bottomBaseY - i * spacing", source)
        self.assertIn("getNextCheckerY(position.side, count)", source)
        self.assertIn('this.add.image(WIDTH / 2, HEIGHT / 2, "board-art")', source)
        self.assertNotIn("105 +", source)
        self.assertNotIn("570 -", source)

    def test_legal_move_hints_use_the_same_stack_anchor(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn("getNextCheckerY(pos.side, visible)", source)
        self.assertIn("getCheckerStackY(pos.side, visible)", source)

    def test_client_uses_the_same_24_point_coordinate_map(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        expected = (
            "1: 579, 2: 538, 3: 498, 4: 457, 5: 418, 6: 377",
            "7: 299, 8: 259, 9: 219, 10: 178, 11: 138, 12: 98",
            "13: 98, 14: 138, 15: 178, 16: 219, 17: 259, 18: 299",
            "19: 377, 20: 418, 21: 457, 22: 498, 23: 538, 24: 579",
        )
        for mapping in expected:
            self.assertIn(mapping, source)
        self.assertNotIn("board-photo.webp", source)
        self.assertNotIn("105", source)
        self.assertNotIn("577", source)



    def test_fullscreen_control_and_mobile_desktop_layout_exist(self):
        html = (Path(__file__).parent / "templates" / "index.html").read_text(
            encoding="utf-8"
        )
        styles = (Path(__file__).parent / "static" / "style.css").read_text(
            encoding="utf-8"
        )
        source = (Path(__file__).parent / "static" / "game.js").read_text(
            encoding="utf-8"
        )
        self.assertIn('id="toggle-fullscreen"', html)
        self.assertIn('requestFullscreen()', source)
        self.assertIn('document.exitFullscreen()', source)
        self.assertIn("#game-screen.is-fullscreen", styles)
        self.assertIn("100dvh", styles)
        self.assertIn("orientation: landscape", styles)

    def test_checker_positions_are_centered_on_updated_board_points(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn(
            "pointCenters: [98, 138, 178, 219, 259, 299, 377, 418, 457, 498, 538, 579]",
            source
        )
        self.assertIn("checker.setDisplaySize(33, 33)", source)
        self.assertIn("width: 512", source)
        self.assertIn("579, 538, 498, 457, 418, 377", source)
        self.assertIn("299, 259, 219, 178, 138, 98", source)

if __name__ == "__main__":
    unittest.main()

    def test_board_expands_on_desktop_without_overflowing_mobile(self):
        styles = (Path(__file__).parent / "static" / "style.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("width: min(840px, calc(100% - 24px));", styles)
        self.assertIn("width: min(840px, calc(100% - 24px));", styles)
        self.assertIn("aspect-ratio: 1 / 1;", styles)

    def test_checker_stacks_use_constant_pitch_for_every_stack_size(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn("return BOARD_GEOMETRY.stackTravel[side] / 14;", source)
        self.assertIn("visible * getCheckerSpacing(visible + 1)", source)
        self.assertNotIn("BOARD_GEOMETRY.stackTravel / (visible - 1)", source)

