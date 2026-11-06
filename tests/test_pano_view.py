import unittest

from PIL import Image

from tools.pano_view import view


class PanoViewTest(unittest.TestCase):
    def test_yaw_picks_the_matching_column(self):
        pano = Image.new("RGB", (400, 200), (0, 0, 255))
        pano.paste((255, 0, 0), (300 - 5, 0, 300 + 5, 200))  # 90 deg east of centre (x=200) is x=300
        im = view(pano, yaw=90, fov=30, size=(20, 10))
        self.assertEqual(im.getpixel((10, 5)), (255, 0, 0))
        self.assertEqual(view(pano, yaw=0, fov=30, size=(20, 10)).getpixel((10, 5)), (0, 0, 255))


if __name__ == "__main__":
    unittest.main()
