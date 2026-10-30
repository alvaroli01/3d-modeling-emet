import unittest

from tools.fetch_blenderkit import pick_bk_file


def asset(*types):
    return {"files": [{"fileType": t, "downloadUrl": f"https://x/{t}"} for t in types]}


class PickBkFileTest(unittest.TestCase):
    def test_prefers_2k_textures(self):
        self.assertEqual(pick_bk_file(asset("blend", "resolution_1K", "resolution_2K")), "https://x/resolution_2K")

    def test_falls_back_to_full_blend(self):
        self.assertEqual(pick_bk_file(asset("thumbnail", "blend")), "https://x/blend")

    def test_no_blend_raises(self):
        with self.assertRaisesRegex(KeyError, "blend"):
            pick_bk_file(asset("thumbnail", "gltf"))


if __name__ == "__main__":
    unittest.main()
