import json
import os
import unittest

from tools.fetch_assets import pick_acg, pick_files

with open(os.path.join(os.path.dirname(__file__), "fixtures", "asset_api.json"), encoding="utf-8") as f:
    API = json.load(f)


class PickFilesTest(unittest.TestCase):
    def test_texture_maps_2k_jpg(self):
        files = pick_files(API["texture"], "texture", "2k")
        self.assertEqual(len(files), 5)
        for url, rel in files:
            self.assertIn("/2k/", url)
            self.assertTrue(url.endswith(".jpg"))
            self.assertEqual(rel, url.rsplit("/", 1)[1])
        self.assertFalse(any("nor_dx" in url for url, _ in files))

    def test_texture_4k(self):
        self.assertTrue(all("/4k/" in url for url, _ in pick_files(API["texture"], "texture", "4k")))

    def test_model_includes(self):
        rels = [rel for _, rel in pick_files(API["model"], "model", "2k")]
        self.assertTrue(any(rel.endswith(".gltf") for rel in rels))
        self.assertTrue(any(rel.endswith(".bin") for rel in rels))
        self.assertTrue(any(rel.startswith("textures/") for rel in rels))

    def test_hdri(self):
        files = pick_files(API["hdri"], "hdri", "2k")
        self.assertEqual(len(files), 1)
        self.assertTrue(files[0][0].endswith(".hdr"))

    def test_missing_res_raises(self):
        with self.assertRaisesRegex(KeyError, "16k"):
            pick_files(API["texture"], "texture", "16k")

    def test_ambientcg_zip(self):
        self.assertTrue(pick_acg(API["acg"], "2K").endswith("Tiles078_2K-JPG.zip"))
        with self.assertRaisesRegex(KeyError, "16K"):
            pick_acg(API["acg"], "16K")


if __name__ == "__main__":
    unittest.main()
