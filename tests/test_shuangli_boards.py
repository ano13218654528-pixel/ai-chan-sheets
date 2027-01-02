"""只用不同颜色的小测试图，不需要私人样本。"""
from pathlib import Path
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch

from scripts import shuangli_scene as scene
from scripts import shuangli_boards as boards


@unittest.skipUnless(shutil.which("magick") or shutil.which("convert"), "需要 ImageMagick")
class BoardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        base = self.root / scene.BASE
        shutil.copytree(scene.ROOT / scene.BASE / "提示词", base / "提示词")
        shutil.copy(scene.ROOT / scene.BASE / "龙翼透视参考索引.json", base)
        self.args = ["--outfit", "睡衣", "--keep-pin", "--upper-only", "--frame", "半身",
                     "--output-dir", str(self.root / "runs")]
        draft = scene.build(scene.parse(["--debug-plan", *self.args[:-2]]), root=self.root)
        self.assertNotIn("input_slots", draft)
        self.assertIn("禁止用于出图", draft["status"])
        self.paths = []
        for n, item in enumerate(draft["references"], 1):
            p = self.root / item["path"]
            p.parent.mkdir(parents=True, exist_ok=True)
            boards.convert("-size", "64x64", f"xc:rgb({n*12},60,80)", "PNG:" + str(p))
            self.paths.append(p)

    def run_plan(self, *extra):
        return scene.build(scene.parse(self.args + list(extra)), root=self.root)

    def test_missing_corrupt_duplicate(self):
        a, b = self.paths[:2]
        a.unlink()
        with self.assertRaisesRegex(ValueError, "缺图"):
            self.run_plan()
        a.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "格式异常"):
            self.run_plan()
        shutil.copy(b, a)
        with self.assertRaisesRegex(ValueError, "重复图片"):
            self.run_plan()
        self.assertFalse((self.root / "runs").exists())

    def test_pose_failure_no_package(self):
        with patch.object(scene, "write_reference", side_effect=ValueError("结构渲染未完成")):
            with self.assertRaisesRegex(ValueError, "结构渲染"):
                self.run_plan()
        self.assertFalse(list((self.root / "runs").iterdir()))

    def test_damaged_or_stale_board(self):
        p = self.paths[0]
        refs = [dict(role="尖耳", path=str(p), sha256=boards.digest(p))]
        with patch.object(boards, "make_board", return_value=[]):
            with self.assertRaisesRegex(ValueError, "缺少素材"):
                boards.package(self.root, refs, [], self.root, None)
        with patch.object(boards, "convert", return_value="bad"):
            with self.assertRaisesRegex(ValueError, "格式异常"):
                boards.inspect_image(p)

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js")
    def test_default_generation(self):
        result = self.run_plan()
        self.assertEqual(len(result["input_slots"]), 5)
        self.assertEqual(result["input_slots"][:3], [str(self.root / p) for p in scene.STYLE_SAMPLES])
        cells = [cell for board in result["boards"].values() for cell in board["cells"]]
        self.assertEqual(sum(bool(c["crop"]) for c in cells), 2)
        self.assertCountEqual([c["source"] for c in cells if not c["crop"]],
                              [r["path"] for r in result["references"] if "画风" not in r["role"]])
        self.assertIn("左手无名指", Path(result["review_file"]).read_text(encoding="utf-8"))
        data = json.loads((Path(result["output_dir"]) / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(data["input_slots"], result["input_slots"])
        self.assertIn("未验收", result["status"])

        self.assertEqual(sum("龙角近景" in c["role"] for c in cells),1)
        self.assertTrue((Path(result["output_dir"]) / "horns.png").is_file())

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js")
    def test_portrait_has_horns_but_no_body_or_ring_by_default(self):
        self.args.remove("--upper-only")
        result = self.run_plan("--frame", "头像")
        self.assertEqual(list(result["boards"]), ["identity","structure"])
        self.assertEqual(len(result["input_slots"]), 5)
        self.assertNotIn("婚戒", result["prompt"])
        self.assertTrue(result["rig"]["close"])
        cells = result["boards"]["structure"]["cells"]
        self.assertEqual(len(cells), 1)
        self.assertIn("龙角近景", cells[0]["role"])

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js")
    def test_full_pose_has_limb_details_in_same_five_slots(self):
        self.args.remove("--upper-only")
        i = self.args.index("--frame")
        self.args[i+1] = "全身"
        extras = ["--arm-pose", "伸懒腰", "--leg-right", "55", "12", "40", "8", "-12"]
        draft = scene.build(scene.parse(["--debug-plan", *self.args[:-2], *extras]), root=self.root)
        for n, ref in enumerate(draft["references"], 1):
            p = self.root / ref["path"]
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                boards.convert("-size", "64x64", f"xc:rgb(35,{(n*13)%255},180)", "PNG:" + str(p))
        result = self.run_plan(*extras)
        self.assertEqual(len(result["input_slots"]), 5)
        cells = result["boards"]["structure"]["cells"]
        for name in ("pose.png", "arms.png", "legs.png", "horns.png"):
            self.assertEqual(sum(Path(c["source"]).name == name for c in cells), 1)
            self.assertTrue((Path(result["output_dir"]) / name).is_file())
        self.assertIn("踝屈伸独立于膝", result["prompt"])

    def test_debug_and_preflight_are_exclusive(self):
        with self.assertRaisesRegex(ValueError, "调试模式"):
            self.run_plan("--debug-plan")

    def test_style_slot_missing(self):
        (self.root / scene.STYLE_SAMPLES[-1]).unlink()
        with self.assertRaisesRegex(ValueError, "1000013701"):
            self.run_plan()
