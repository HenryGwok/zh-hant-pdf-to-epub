"""Synthetic regressions for the formerly untested clipped-edge ink failure."""
import unittest
from PIL import Image
from validate_qa import ink_residual_count


class InkTests(unittest.TestCase):
    def test_short_edge_mark_cannot_disappear(self):
        image = Image.new('L', (10, 10), 255)
        image.putpixel((9, 8), 0)
        self.assertEqual(ink_residual_count(image, [{'bbox': [0, 0, 9, 10]}]), 1)
        self.assertEqual(ink_residual_count(image, [{'bbox': [0, 0, 9, 10]}, {'bbox': [9, 8, 10, 9]}]), 0)

    def test_region_bounds_are_not_silently_clipped(self):
        image = Image.new('L', (10, 10), 255)
        for box in ([-1, 0, 10, 10], [0, 0, 11, 10], [0, 0, 0, 10]):
            with self.assertRaises(ValueError):
                ink_residual_count(image, [{'bbox': box}])


if __name__ == '__main__':
    unittest.main(verbosity=2)
