import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


class TestBoardAsset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / "static" / "board.svg"
        cls.root = ET.parse(path).getroot()
        cls.points = {
            int(element.attrib["data-point"]): element
            for element in cls.root.iter()
            if element.tag.endswith("polygon")
            and "data-point" in element.attrib
        }

    def test_board_has_exactly_24_unique_playable_points(self):
        self.assertEqual(set(self.points), set(range(1, 25)))
        self.assertEqual(len(self.points), 24)

    def test_each_quadrant_has_six_points(self):
        quadrants = {"top_left": 0, "top_right": 0,
                     "bottom_left": 0, "bottom_right": 0}
        for point, element in self.points.items():
            coords = [float(value) for value in
                      element.attrib["points"].replace(",", " ").split()]
            xs = coords[0::2]
            ys = coords[1::2]
            center_x = (min(xs) + max(xs)) / 2
            center_y = sum(ys) / 3

            if point in range(13, 19):
                quadrant = "top_left"
                expected_x = 180 + (point - 13) * 70
            elif point in range(19, 25):
                quadrant = "top_right"
                expected_x = 670 + (point - 19) * 70
            elif point in range(7, 13):
                quadrant = "bottom_left"
                expected_x = 530 - (point - 7) * 70
            else:
                quadrant = "bottom_right"
                expected_x = 1020 - (point - 1) * 70

            quadrants[quadrant] += 1
            self.assertAlmostEqual(center_x, expected_x)
            self.assertTrue(40 <= center_y <= 635)

        self.assertEqual(set(quadrants.values()), {6})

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

    def test_client_uses_combined_routes_and_renders_dice_on_the_board(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn("currentState?.legal_routes", source)
        self.assertIn('socket.emit("move_sequence"', source)
        self.assertIn('this.add.text(centerX, 289, "БРОСОК КОСТЕЙ"', source)
        self.assertIn("const centerX = 337.5;", source)
        self.assertIn("ease: \"Bounce.easeOut\"", source)
        self.assertIn("die.x = targetX + direction * 178;", source)
        self.assertIn("die.y = targetY - 132 - index * 12;", source)
        self.assertIn("const shadow = this.add.ellipse(", source)
        self.assertIn("this.addDynamic(shadow);", source)
        self.assertIn("alpha: 0.34,", source)
        self.assertIn("angle: 0,", source)
        self.assertIn("const size = isDoubleRoll ? 30 : 42;", source)
        self.assertIn('this.load.image("board-art", "https://www.farrar-tanner.com/media/catalog/product/b/g/bgg1-inlaid-ebony-burl-backgammon-tournament8.jpg?height=700&image-type=image&store=default_us&width=700")', source)
        self.assertIn('this.load.svg(`die-${value}`', source)
        self.assertIn('setDisplaySize(size, size)', source)

    def test_mobile_board_keeps_its_native_aspect_ratio(self):
        source = (Path(__file__).parent / "static" / "style.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("aspect-ratio: 1 / 1;", source)
        self.assertIn("#board-container {\n        min-height: 0;", source)
        self.assertNotIn("min-height: 220px", source)

    def test_duplicate_dice_below_the_board_are_hidden(self):
        source = (Path(__file__).parent / "static" / "style.css").read_text()
        self.assertIn("#dice-display", source)
        self.assertIn("display: none !important;", source)

    def test_board_taps_ignore_the_non_playable_center_gap(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("if (x > 317.5 && x < 357.5) return;", source)

    def test_bear_off_hit_zones_do_not_overlap_outer_playable_points(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("this.add.zone(650, 515, 40, 120)", source)
        self.assertIn("this.add.zone(25, 160, 40, 120)", source)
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
        self.assertIn("checker.setDisplaySize(38, 38)", source)
        self.assertNotIn("String(count)", source)
        self.assertIn("halo.strokeCircle(0, 0, 12)", source)
        self.assertIn("duration: 820", source)
        self.assertIn("function getCheckerSpacing(count)", source)
        self.assertIn("Math.min(24, 210 / (visible - 1))", source)
        self.assertIn("getCheckerStackY(pos.side, visible)", source)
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
        self.assertIn('this.load.svg("checker-white", "/static/checker-white.svg?v=20261214-material-finish-12"', source)
        self.assertIn('this.load.svg("checker-black", "/static/checker-black.svg?v=20261214-material-finish-12"', source)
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
        self.assertIn("Math.sin(Math.PI * t) * 0.08", source)
        self.assertIn("const baseScaleX = checker.scaleX;", source)
        self.assertIn("checker.setScale(baseScaleX, baseScaleY);", source)
        self.assertIn("() => fly(index + 1)", source)
        self.assertNotIn("duration: 850,\n                        ease: \"Cubic.easeInOut\"", source)

    def test_board_is_a_4k_vector_asset(self):
        path = Path(__file__).parent / "static" / "board.svg"
        root = ET.parse(path).getroot()
        self.assertEqual(root.attrib.get("width"), "3840")
        self.assertEqual(root.attrib.get("height"), "2160")
        self.assertEqual(root.attrib.get("viewBox"), "0 0 1200 675")

    def test_turn_pass_is_automatic_and_manual_button_is_removed(self):
        html = (Path(__file__).parent / "templates" / "index.html").read_text()
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertNotIn('id="finish-turn"', html)
        self.assertIn('socket.emit("finish_turn")', source)
        self.assertIn("data.players?.white", source)
        self.assertIn("data.players?.black", source)

    def test_checker_stack_render_and_move_animation_share_exact_anchor(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn("? 105 + i * spacing", source)
        self.assertIn(": 570 - i * spacing", source)
        self.assertIn("? 105 + count * getCheckerSpacing(count + 1)", source)
        self.assertIn(": 570 - count * getCheckerSpacing(count + 1)", source)
        self.assertIn("checker.setDisplaySize(38, 38)", source)
        self.assertIn("board.setDisplaySize(675, 675)", source)

    def test_legal_move_hints_use_the_same_stack_anchor(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        self.assertIn("? 105 + visible * getCheckerSpacing(visible + 1)", source)
        self.assertIn(": 570 - visible * getCheckerSpacing(visible + 1)", source)
        self.assertIn("const size = isDoubleRoll ? 30 : 42;", source)

    def test_client_uses_the_same_24_point_coordinate_map(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        expected = (
            'return { x: 603.375 - (point - 1) * 43.875, y: 570, side: "bottom" };',
            'return { x: 291 - (point - 7) * 43.875, y: 570, side: "bottom" };',
            'return { x: 71.7 + (point - 13) * 43.875, y: 105, side: "top" };',
            'return { x: 384 + (point - 19) * 43.875, y: 105, side: "top" };',
        )
        for mapping in expected:
            self.assertIn(mapping, source)


if __name__ == "__main__":
    unittest.main()
