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

    def test_client_uses_the_same_24_point_coordinate_map(self):
        source = (Path(__file__).parent / "static" / "game.js").read_text()
        expected = (
            'return { x: 1020 - (point - 1) * 70, y: 612, side: "bottom" };',
            'return { x: 530 - (point - 7) * 70, y: 612, side: "bottom" };',
            'return { x: 180 + (point - 13) * 70, y: 38, side: "top" };',
            'return { x: 670 + (point - 19) * 70, y: 38, side: "top" };',
        )
        for mapping in expected:
            self.assertIn(mapping, source)


if __name__ == "__main__":
    unittest.main()
