"""从仓库根目录执行 python3 -m unittest discover -s tests -p test_shuangli_scene.py"""
import itertools
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts import shuangli_scene as scene


def plan(*args, root=scene.ROOT):
    return scene.build(scene.parse(['--debug-plan', *args]), root=root)


class SceneTests(unittest.TestCase):
    def test_form_sheet_is_scoped_to_visible_body(self):
        sheet = "设定图/02_GPT娘_白龙娘/霜璃人设细节/霜璃_体形三视图_腰胯与腿部参考.png"
        for outfit, frame in itertools.product(("常服", "静谧态", "解放态", "冬装"), ("全身", "半身", "头像")):
            with self.subTest(outfit=outfit, frame=frame):
                result = plan("--frame", frame, "--outfit", outfit, "--technique", "自定")
                refs = [r for r in result["references"] if r["path"] == sheet]
                self.assertEqual(len(refs), int(frame != "头像"))
                self.assertEqual("体形三视图只取霜璃" in result["prompt"], frame != "头像")
                self.assertEqual("对照体形三视图" in "".join(result["review"]), frame != "头像")
                if frame == "半身":
                    self.assertIn("仅腰胯或屈腿入画时", refs[0]["role"])

    def test_pose_all_outfits_and_views(self):
        for outfit, view in itertools.product(("常服", "静谧态", "解放态", "女仆裙", "练功裤"), scene.VIEWS):
            with self.subTest(outfit=outfit, view=view):
                result = plan("--outfit", outfit, "--view", view)
                for phrase in ("腰腹连续衔接", "自然圆润的髋部", "向膝部渐收", "小腿匀称", "透视缩短", "随重力垂落"):
                    self.assertIn(phrase, result["prompt"])
                self.assertIn("同侧髋关节", "".join(result["review"]))
                self.assertNotIn("角色右髋高", result["prompt"])
                self.assertEqual("银链在衣装上的挂点" in result["prompt"], outfit == "常服")

    def test_pose_respects_crop(self):
        half = plan("--frame", "半身")
        self.assertIn("保持半身裁切", half["prompt"])
        self.assertNotIn("7.5 头身", half["prompt"])
        head = plan("--frame", "头像")
        self.assertNotIn("腰腹连续衔接", head["prompt"])
        self.assertNotIn("同侧髋关节", "".join(head["review"]))

    def test_pose_keeps_scene_specific_support(self):
        actions = ("左脚支撑，右膝迎向低机位", "右脚支撑，左膝迎向低机位",
                   "坐在窗台，骨盆由座面承托", "空中转身，双脚离地")
        for action in actions:
            with self.subTest(action=action):
                prompt = plan("--scene", action, "--outfit", "短外套配长裤")["prompt"]
                self.assertIn(action, prompt)
                self.assertNotRegex(prompt.replace(action, ""), "左脚支撑|右脚支撑|抬膝|座面|双脚离地|裙摆被")

    def test_released_frost_reference(self):
        sheet = "设定图/02_GPT娘_白龙娘/霜璃_群星礼装_Astra星穹加冕_解放态三视图_萃霜版.png"
        for frame in ("全身", "半身", "头像"):
            with self.subTest(frame=frame):
                result = plan("--frame", frame, "--outfit", "解放态")
                self.assertIn(sheet, [ref["path"] for ref in result["references"]])
                self.assertIn("成熟威严", result["prompt"])
                self.assertNotIn("星夜版", result["prompt"])

    def test_quiet_star_night_reference(self):
        sheet = "设定图/02_GPT娘_白龙娘/霜璃_群星礼装_Astra星穹加冕_静谧态三视图_星夜版.png"
        for frame in ("全身", "半身", "头像"):
            with self.subTest(frame=frame):
                quiet = plan("--frame", frame, "--outfit", "静谧态")
                self.assertIn(sheet, [ref["path"] for ref in quiet["references"]])
                for other in ("常服", "解放态"):
                    result = plan("--frame", frame, "--outfit", other)
                    self.assertNotIn(sheet, [ref["path"] for ref in result["references"]])

    def test_human_proportions_follow_framing(self):
        for outfit in ("常服", "静谧态", "解放态"):
            for frame in ("全身", "半身", "头像"):
                with self.subTest(outfit=outfit, frame=frame):
                    result = plan("--frame", frame, "--outfit", outfit)
                    for phrase in ("净身高 168 厘米", "7.5 头身", "不计龙角、呆毛、蓬松发量和鞋跟"):
                        self.assertEqual(phrase in result["prompt"], frame == "全身")
                    self.assertEqual("22.4 厘米" in "".join(result["review"]), frame == "全身")

    def test_proportions_are_independent_of_style(self):
        guide = "霜璃的小窝/霜璃_七点五头身无标注参考.png"
        for frame, outfit, style in itertools.product(
                ("全身", "半身", "头像"), ("常服", "静谧态", "解放态", "冬装"), ("自动", "统一", "自定")):
            with self.subTest(frame=frame, outfit=outfit, style=style):
                result = plan("--frame", frame, "--outfit", outfit, "--technique", style)
                private = [r["path"] for r in result["references"] if r["path"].startswith("霜璃的小窝/") or "画风" in r["role"]]
                expected = [guide] if frame == "全身" else []
                if style != "自定":
                    expected.extend(p.as_posix() for p in scene.STYLE_SAMPLES)
                    self.assertIn("全身试稿", "".join(result["review"]))
                self.assertEqual(private, expected)
                self.assertEqual("无标注比例图" in result["prompt"], frame == "全身")
                self.assertIn("未验收", result["status"])

    def test_unified_style_across_scenes_and_interactions(self):
        cases = [("--scene", value) for value in (
            "普通夜景", "早晨散步", "餐桌上的苹果派", "特殊互动", "提起静谧态", "打招呼",
            "投喂苹果派", "喂霜璃吃饼干", "早安", "互道晚安", "羞涩")]
        cases.extend([("--expression", "害羞"), ("--custom-expression", "羞怯地侧过脸")])
        for args in cases:
            with self.subTest(args=args):
                result = plan(*args, "--light", "烛光")
                self.assertEqual(result, plan(*args, "--light", "烛光", "--technique", "统一"))
                self.assertIn(scene.TECHNIQUES["统一"], result["prompt"])
                self.assertIn("场景光影：烛光", result["prompt"])

    def test_three_style_references_are_required_but_not_marked_sent(self):
        samples = ["1000013870.webp", "1000013869.webp", "1000013701.webp"]
        for outfit in ("常服", "静谧态", "解放态", "冬装", "晚礼服", "春装"):
            with self.subTest(outfit=outfit):
                result = plan("--outfit", outfit, "--scene", "早安")
                styles = [r["path"] for r in result["references"] if "画风" in r["role"]]
                self.assertEqual(styles, samples)
                self.assertIn("未传图", result["status"])
                self.assertIn("场景光影：清晨", result["prompt"])

    def test_one_local_sample_does_not_replace_the_three(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            shutil.copytree(scene.ROOT / scene.BASE / "提示词", root / scene.BASE / "提示词")
            first = root / scene.STYLE_SAMPLES[0]
            first.parent.mkdir(parents=True, exist_ok=True)
            first.touch()
            result = plan("--frame", "头像", "--light", "烛光", root=root)
            styles = [r for r in result["references"] if "画风" in r["role"]]
            self.assertEqual([r["local_file"] for r in styles], [True, False, False])
            self.assertIn("未传图", result["status"])
            self.assertIn("场景光影：烛光", result["prompt"])

    def test_legacy_style_is_explicit_and_separate(self):
        result = plan("--technique", "旧双图", "--light", "暖灯")
        self.assertEqual([r["path"] for r in result["references"] if "画风" in r["role"]],
                         ["霜璃的小窝/霜璃_画风01_海边轻嘘.webp", "霜璃的小窝/霜璃_画风02_窗边轻嘘.webp"])
        self.assertIn("场景光影：暖灯", result["prompt"])
        self.assertNotIn(scene.TECHNIQUES["统一"], result["prompt"])

    def test_upload_alias_is_used_once_and_library_name_wins(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            shutil.copytree(scene.ROOT / scene.BASE / "提示词", root / scene.BASE / "提示词")
            (root / "upload").mkdir()
            for sample in scene.STYLE_SAMPLES:
                (root / "upload" / sample.with_suffix(".jpg")).touch()
            (root / scene.STYLE_SAMPLES[0]).touch()
            result = plan("--frame", "头像", root=root)
            styles = [r for r in result["references"] if "画风" in r["role"]]
            self.assertEqual([r["path"] for r in styles],
                             ["1000013870.webp", "upload/1000013869.jpg", "upload/1000013701.jpg"])
            self.assertTrue(all(r["local_file"] for r in styles))
            self.assertIn("未传图", result["status"])

    def test_three_sample_style_follows_lighting(self):
        for lighting in ("室内暖灯", "阴天漫射光", "晴天海面反光"):
            result = plan("--light", lighting, "--story-time", "夜间")
            self.assertIn("场景光影：" + lighting, result["prompt"])
            self.assertIn("三图只取画风与光影", result["prompt"])
            self.assertNotIn("海边图和窗边图", result["prompt"])
            self.assertNotIn("场景光影：夜间", result["prompt"])
            self.assertEqual(len(scene.STYLE_ROLES), len(scene.STYLE_SAMPLES))

    def test_single_style_and_explicit_overrides(self):
        for outfit, frame in itertools.product(("常服", "静谧态", "解放态", "雨衣"), ("全身", "半身", "头像")):
            with self.subTest(outfit=outfit, frame=frame):
                args = ("--outfit", outfit, "--frame", frame, "--scene", "晚安")
                custom = plan(*args, "--technique", "自定")
                self.assertNotIn("绘画技法：", custom["prompt"])
                self.assertFalse(any("画风" in r["role"] for r in custom["references"]))
                for choice, method in (("自动", scene.TECHNIQUES["统一"]), *scene.TECHNIQUES.items()):
                    result = plan(*args, "--technique", choice)
                    lines = result["prompt"].splitlines()
                    self.assertEqual([s for s in lines if s.startswith("绘画技法：")], ["绘画技法：" + method])
                    self.assertEqual("场景光影：夜间" in result["prompt"], choice != "第一种")
                    self.assertIn("不继承设计图画风", result["prompt"])
                    if choice in ("自动", "统一", "旧双图"):
                        samples = scene.LEGACY_STYLE_SAMPLES if choice == "旧双图" else scene.STYLE_SAMPLES
                        for sample in reversed(samples):
                            self.assertEqual(result["references"].pop()["path"], sample.as_posix())
                        self.assertIn("光影符合现场", result["review"].pop())
                    result["prompt"] = "\n".join(s for s in lines if not s.startswith(("绘画技法：", "场景光影：", "默认三张画风原图独立传入")))
                    self.assertEqual(result, custom)

    def test_lighting_for_automatic_and_explicit_second_technique(self):
        def second(*args):
            return plan("--technique", "第二种", *args)

        for hour, period in zip((6, 9, 12, 15, 17, 18, 23), scene.LIGHTS):
            with self.subTest(period=period):
                opts = ("--story-time", f"{hour:02}:30")
                self.assertIn("场景光影：" + period, second("--scene", "投喂", *opts)["prompt"])
                self.assertIn("场景光影：" + period, plan("--scene", "画画", *opts)["prompt"])
        for text, period in (("早安", "清晨"), ("互道晚安", "夜间"), ("夕阳下投喂", "黄昏"),
                             ("下午 3:30 投喂", "午后"), ("上午害羞", "上午")):
            self.assertIn("场景光影：" + period, plan("--scene", text)["prompt"])
        self.assertIn("场景光影：午后", second("--scene", "晚安", "--story-time", "午后")["prompt"])
        self.assertIn("场景光影：烛光", second("--scene", "晚安", "--light", "烛光")["prompt"])
        self.assertNotIn("场景光影", plan("--technique", "第一种", "--scene", "投喂")["prompt"])
        self.assertIn("漫射光", second("--scene", "阴天黄昏投喂")["prompt"])
        self.assertIn("仅按场景", second("--scene", "黄昏只开台灯投喂")["prompt"])

    def test_window_sparrow_checks_both_directions(self):
        result = plan("--view", "左侧", "--expression", "鼓腮", "--frame", "全身",
                      "--scene", "雪天的窗边，霜璃微微俯身，鼓着脸颊看偷吃苹果派的圆滚滚小麻雀。")
        for phrase in ("只有两只龙翼", "每片翼膜", "只有一条龙尾", "不分叉", "唯一的尾尖"):
            self.assertEqual(result["prompt"].count(phrase), 1)
        review = "\n".join(result["review"])
        for phrase in ("龙翼数量", "龙翼连续性", "龙尾数量", "龙尾连续性",
                       "反查头后、肩旁", "逆向核对", "无法接续", "每手五指"):
            self.assertIn(phrase, review)
        self.assertIn("未验收", result["status"])

    def test_hair_and_wing_proportions(self):
        prompts = scene.ROOT / scene.BASE / "提示词"
        for path in prompts.glob("*.json"):
            if path.stem.split("_")[0] not in scene.PARTS:
                continue
            source = json.loads(path.read_text(encoding="utf-8"))["prompt"]
            with self.subTest(file=path.name):
                self.assertIn("骨盆附近", source)
                self.assertIn("80%", source)
                self.assertNotRegex(source, "长度到脚踝|垂到脚踝|垂到小腿|巨大的龙翼")
        for view in scene.VIEWS:
            prompt = plan("--view", view)["prompt"]
            self.assertIn("自然垂至骨盆附近", prompt)
            self.assertEqual(prompt.count("80%"), 1)
            self.assertIn("激动时比平时多展开", prompt)
        self.assertNotIn("骨盆附近", plan("--frame", "头像")["prompt"])

    def test_wing_pose_only_changes_opening(self):
        rest = plan("--wing-pose", "日常")
        excited = plan("--wing-pose", "激动")
        self.assertIn("轻收", rest["prompt"])
        self.assertIn("多展开一些", excited["prompt"])
        self.assertNotIn("轻收", excited["prompt"])
        self.assertEqual(rest["selected"], excited["selected"])
        for sample in (rest, excited):
            self.assertIn("80%", sample["prompt"])
            self.assertIn("翼骨长度不随情绪改变", sample["prompt"])
            self.assertIn("同侧肩胛", sample["prompt"])
        off = plan("--wings", "画外", "--wing-pose", "激动")["prompt"]
        self.assertNotIn("80%", off)
        self.assertNotIn("多展开一些", off)
        special = plan("--outfit", "解放态")["prompt"]
        self.assertIn("双翼高展", special)
        self.assertNotIn("放松轻收", special)

    def test_wing_motion_presets(self):
        for pose, level in (("收拢", 0), ("日常微收", 44), ("半展开", 70), ("完全展开", 100)):
            for view in scene.VIEWS:
                with self.subTest(pose=pose, view=view):
                    result = plan("--view", view, "--wing-pose", pose)
                    self.assertIn(f"{pose}（开合进度 {level}%）", result["prompt"])
                    self.assertIn("各骨段保持原长", result["prompt"])
                    self.assertIn("翼指间距与膜褶", "".join(result["review"]))
                    self.assertEqual(result["prompt"].count("80%"), 1)
        self.assertEqual(plan("--wing-pose", "日常"), plan("--wing-pose", "日常微收"))
        self.assertIn("开合进度 44%", plan()["prompt"])

    def test_wing_reference_is_additive(self):
        index = json.loads((scene.ROOT / scene.BASE / "龙翼透视参考索引.json").read_text(encoding="utf-8"))
        expected = (scene.DETAIL / "霜璃_龙翼开合对照.png").as_posix()
        self.assertEqual(index["wing_motion"]["path"], expected)
        for outfit, frame in itertools.product(("常服", "静谧态", "解放态", "冬装"), ("全身", "半身")):
            with self.subTest(outfit=outfit, frame=frame):
                result = plan("--outfit", outfit, "--frame", frame)
                paths = [r["path"] for r in result["references"]]
                self.assertEqual(paths.count(expected), 1)
                self.assertEqual(paths.count(index["reference_image"]["path"]), 1)
                self.assertIn("未传图", result["status"])

    def test_wing_motion_framing_and_costume(self):
        for pose in scene.WING_POSES:
            with self.subTest(pose=pose):
                for args in (("--wings", "画外"), ("--frame", "头像")):
                    result = plan(*args, "--wing-pose", pose)
                    self.assertNotIn("开合进度", result["prompt"])
                    self.assertFalse(any("开合对照" in r["role"] for r in result["references"]))
                special = plan("--outfit", "解放态", "--wing-pose", pose)["prompt"]
                self.assertIn("双翼高展", special)
                self.assertNotIn("开合进度 44%", special)

    def test_wing_sockets_follow_the_back(self):
        guide = "霜璃的小窝/霜璃_翼根位置修正参考.png"
        for view, outfit in itertools.product(scene.VIEWS, ("常服", "静谧态", "解放态")):
            with self.subTest(view=view, outfit=outfit):
                result = plan("--view", view, "--outfit", outfit)
                self.assertIn("同侧肩胛骨内侧略下方的独立翼带骨", result["prompt"])
                self.assertIn("背中线留空", result["prompt"])
                self.assertIn("单独转头或抬臂不带动翼根", result["prompt"])
                back = view in ("背面", "斜后", "回眸")
                self.assertEqual(back, "两个开口" in result["prompt"])
                self.assertEqual(back, guide in result["detail_options"].values())
                self.assertEqual(result["prompt"].count("80%"), 1)
        hidden = plan("--view", "回眸", "--wings", "画外")
        self.assertNotIn("翼带骨", hidden["prompt"])
        self.assertNotIn(guide, hidden["detail_options"].values())

    def test_counts_follow_framing(self):
        for wings, tail in itertools.product(("入画", "画外"), repeat=2):
            result = plan("--frame", "半身", "--wings", wings, "--tail", tail)
            for mode, code, rule, outside in (
                (wings, "D04", "每片翼膜", "双翼画外"),
                (tail, "D05", "唯一的尾尖", "龙尾画外"),
            ):
                self.assertEqual(code in result["selected"], mode == "入画")
                self.assertEqual(rule in result["prompt"], mode == "入画")
                self.assertEqual(outside in "".join(result["review"]), mode == "画外")

    def test_active_templates_agree_and_reach_scene(self):
        result = plan()
        prompts = scene.ROOT / scene.BASE / "提示词"
        for code in ("A01", "A02", "A03", "C01", "D04", "D05"):
            path = next(prompts.glob(code + "_*.json"))
            prompt = json.loads(path.read_text(encoding="utf-8"))["prompt"]
            self.assertNotIn("龙翼只画靠近", prompt)
            marker = "【数量与连续性】"
            self.assertEqual(prompt.count(marker), 1)
            if code in {"C01", "D04", "D05"}:
                self.assertIn(prompt.split(marker)[1].splitlines()[0], result["prompt"])

    def test_missing_or_duplicate_continuity_rule(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            prompts = root / scene.BASE / "提示词"
            shutil.copytree(scene.ROOT / scene.BASE / "提示词", prompts)
            for code in ("C01", "D04", "D05"):
                path = next(prompts.glob(code + "_*.json"))
                original = path.read_text(encoding="utf-8")
                data = json.loads(original)
                before, marker, body = data["prompt"].partition("【数量与连续性】")
                for rule in ("", marker, marker + body + "\n" + marker + body):
                    data["prompt"] = before + rule
                    path.write_text(json.dumps(data), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, code):
                        plan(root=root)
                path.write_text(original, encoding="utf-8")

    def test_tail_tip_has_one_smooth_point(self):
        for view in ("正面", "左侧", "背面", "斜前", "回眸"):
            with self.subTest(view=view):
                result = plan("--view", view, "--tail", "入画")
                self.assertIn("内缘平滑，只有一个尖端", result["prompt"])
                self.assertNotRegex(result["prompt"], "回刺|倒钩|月牙形长钩")

    def test_side_pout(self):
        result = plan("--view", "左侧", "--expression", "鼓腮")
        self.assertEqual(set(result["selected"]), {
            "A02", "B05", "C01", "C02", "C04", "D01", "D02", "D03",
            "D04", "D05", "D06", "D07",
        })
        for part in ("两颊鼓起", "肩胛", "连续翼骨", "细高跟鞋", "背棘在尾尖前收住", "淡紫尾尖自然上翘，内缘平滑"):
            self.assertIn(part, result["prompt"])
        self.assertIn("六视角透视基准", [x["role"] for x in result["references"]])
        self.assertIn("未生成", result["status"])

    def test_snow_over_shoulder(self):
        result = plan("--view", "回眸", "--custom-expression", "嘴角轻挑，略得意",
                      "--scene", "雪夜露台，向镜头伸手")
        self.assertEqual({x for x in result["selected"] if x[0] in "AB"}, {"A02", "A03"})
        for part in ("后侧四分之三", "远翼", "略得意", "雪夜露台"):
            self.assertIn(part, result["prompt"])
        self.assertIn("翼骨不接臂环", "".join(result["review"]))

    def test_all_view_expression_pairs(self):
        reached = set()
        for view, expression in itertools.product(scene.VIEWS, scene.FACES):
            if view == "背面":
                continue
            with self.subTest(view=view, expression=expression):
                result = plan("--view", view, "--expression", expression)
                reached.update(result["selected"])
                self.assertIn(expression, result["prompt"])
                self.assertEqual(sum(x.startswith("B") for x in result["selected"]), 1)
                for bad in ("本次只", "不画龙翼", "只画靠近", "向画面左方呈现",
                            "居中入画", "镜像对称", "白背景", "并排", "隐形衣架",
                            "必须还原", "不含人物", "不含脸部", "脱下摆放"):
                    self.assertNotIn(bad, result["prompt"])
        self.assertEqual(len(reached), 21)
        self.assertEqual(reached, set(scene.PARTS))
        self.assertNotIn("C03", reached)

    def test_back_and_portrait(self):
        self.assertFalse(any(x.startswith("B") for x in plan("--view", "背面")["selected"]))
        head = plan("--frame", "头像", "--expression", "闭眼轻笑")
        self.assertEqual(set(head["selected"]), {"A01", "B06", "C01", "D03", "D06", "D07"})
        refs = head["references"]
        self.assertEqual([Path(r["path"]).stem for r in refs[2:4]], ["1000013893", "1000013885"])
        self.assertEqual([ref["path"] for ref in refs[:2] + refs[4:]],
                         [p.as_posix() for p in (scene.BODY_SHEET, scene.DETAIL / "霜璃_尖耳三视角参考.png",
                                                scene.DAILY_SHEET, scene.DAILY_PIN, *scene.STYLE_SAMPLES)])
        self.assertNotIn("D04", head["detail_options"])
        self.assertIn("D05", plan("--frame", "半身", "--tail", "入画")["selected"])
        self.assertNotIn("D04", plan("--wings", "画外")["selected"])

    def test_default_dress_and_sleeves(self):
        for view, frame in itertools.product(scene.VIEWS, ("全身", "半身", "头像")):
            with self.subTest(view=view, frame=frame):
                result = plan("--view", view, "--frame", frame)
                prompt = result["prompt"]
                refs = [r["path"] for r in result["references"]]
                self.assertIn(scene.DAILY_SHEET.as_posix(), refs)
                self.assertIn(scene.DAILY_PIN.as_posix(), refs)
                self.assertNotIn("C03", result["selected"])
                self.assertNotRegex(prompt, "长罩衣|罩纱|长披|角色左腿侧高开衩")
                self.assertEqual("双层裙摆" in prompt, frame == "全身")
                self.assertEqual("角色右腿侧高开衩" in prompt, frame == "全身")
                self.assertEqual("裙身与袖口" in result["detail_options"], frame != "头像")
                for phrase in ("单层水袖", "一个连续斜裁袖口", "前臂从短侧伸出", "绣一枚白玫瑰花结"):
                    self.assertEqual(phrase in prompt, frame != "头像")
                if frame != "头像":
                    self.assertIn("一个连续袖口", "".join(result["review"]))
                    self.assertIn("六视角透视基准", {r["role"] for r in result["references"]})
        for outfit in ("静谧态", "解放态", "雨衣"):
            result = plan("--outfit", outfit)
            self.assertNotIn(scene.DAILY_SHEET.as_posix(), [r["path"] for r in result["references"]])
            self.assertNotIn("单层水袖", result["prompt"])

    def test_current_outfit_in_template_headers(self):
        for path in (scene.ROOT / scene.BASE / "提示词").glob("*.json"):
            if path.stem.split("_")[0] in scene.PARTS:
                with self.subTest(template=path.name):
                    prompt = json.loads(path.read_text(encoding="utf-8"))["prompt"]
                    for phrase in ("屿星璃结", "紫水晶", "浅金四芒星", "双层裙摆", "单层水袖"):
                        self.assertIn(phrase, prompt)
                    self.assertNotRegex(prompt, "长罩衣|角色左腿侧|白色玫瑰花结发饰")

    def test_daily_bodice_chains_follow_view_and_outfit(self):
        for frame, view in itertools.product(("头像", "半身", "全身"), scene.VIEWS):
            with self.subTest(frame=frame, view=view):
                result = plan("--frame", frame, "--view", view)
                front = view in ("正面", "斜前", "左侧", "右侧", "侧身")
                self.assertEqual(result["prompt"].count("斜向银链左右各一根，共两根"), int(front))
                self.assertEqual("前胸斜链左右各一根" in "".join(result["review"]), front)
                if front:
                    self.assertIn("保留中轴竖排菱晶", result["prompt"])
                    self.assertIn("不将远侧链补到近侧", result["prompt"])
        for outfit in ("静谧态", "解放态", "雨衣"):
            result = plan("--outfit", outfit)
            self.assertNotIn("斜向银链", result["prompt"])
            self.assertNotIn("前胸斜链", "".join(result["review"]))

    def test_current_references_in_scene_plans(self):
        for outfit in ("常服", "睡衣", "静谧态", "解放态"):
            for view in scene.VIEWS:
                data = plan("--outfit", outfit, "--view", view)
                refs = {r["role"]: r["path"] for r in data["references"]}
                self.assertEqual(refs["角色三视图"], scene.BODY_SHEET.as_posix())
                self.assertEqual(refs["翼根与翼膜"], data["detail_options"]["D04"])
                self.assertTrue(refs["翼根与翼膜"].endswith("/D04_龙翼.webp"))
                self.assertNotIn("精灵长尖耳", data["prompt"])
                self.assertNotIn("玫瑰花形发饰", data["prompt"])
                if outfit != "常服":
                    self.assertNotIn("D01", data["selected"])

    def test_reject_incomplete_wing_index(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            shutil.copytree(scene.ROOT / scene.BASE / "提示词", root / scene.BASE / "提示词")
            (root / scene.BASE / "龙翼透视参考索引.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "同一提交"):
                plan(root=root)

    def test_daily_hairpin_and_separate_earrings(self):
        for frame in ("头像", "半身", "全身"):
            with self.subTest(frame=frame):
                result = plan("--frame", frame)
                for phrase in ("屿星璃结", "竖嵌菱形紫水晶", "晶内一颗浅金四芒星", "无缎带、无垂链"):
                    self.assertIn(phrase, result["prompt"])
                self.assertIn("耳坠独立挂在耳垂", "".join(result["review"]))
                self.assertEqual(result["detail_options"]["屿星璃结"],
                                 (scene.DETAIL / "霜璃_屿星璃结_竖晶藏星版.png").as_posix())
                self.assertIn("D06", result["selected"])
                self.assertEqual("D01" in result["selected"], frame != "头像")
        for outfit in ("静谧态", "解放态", "雨衣"):
            result = plan("--outfit", outfit)
            self.assertNotIn("屿星璃结", result["prompt"])
            self.assertNotIn("屿星璃结", result["detail_options"])

    def test_keep_pin_during_costume_change(self):
        for outfit in ("常服", "银甲", "静谧态", "解放态"):
            with self.subTest(outfit=outfit):
                result = plan("--outfit", outfit, "--keep-pin")
                refs = [item["path"] for item in result["references"]]
                self.assertEqual(refs.count(scene.DAILY_PIN.as_posix()), 1)
                self.assertIn("竖晶藏星", result["prompt"])
                self.assertIn("竖晶藏星", "".join(result["review"]))
                self.assertNotRegex(result["prompt"], "上带|下带|两条淡紫缎带|玫瑰花形发饰")
                self.assertEqual("常服" == outfit, scene.DAILY_SHEET.as_posix() in refs)

    def test_current_prompt_files_use_crystal_pin(self):
        for path in (scene.ROOT / scene.BASE / "提示词").glob("*.json"):
            if path.name.startswith("C03_"):  # 旧罩衣单品存档
                continue
            item = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(file=path.name):
                self.assertIn("晶内一颗浅金四芒星", item["prompt"])
                self.assertNotRegex(item["prompt"], "下带|两条淡紫缎带|星纹在下|太阳穴上方的白玫瑰")
                if path.name[0] in "AB":
                    self.assertIn(scene.DAILY_PIN.as_posix(), item["refs"])

    def test_costume_is_local_to_one_scene(self):
        for name, feature in (("静谧态", "实体双环"), ("解放态", "星体球"), ("雨衣", "雨衣")):
            data = plan("--outfit", name)
            self.assertIn(feature, data["prompt"])
            self.assertFalse(any(k.startswith("C") or k == "D02" for k in data["selected"]))
        self.assertIn("C04", plan()["selected"])

    def test_incompatible_requests(self):
        for args in (("--view", "背面", "--expression", "惊讶"),
                     ("--frame", "头像", "--wings", "入画"),
                     ("--custom-expression", " ")):
            with self.assertRaises(ValueError):
                plan(*args)

    def test_inputs_are_live_and_missing_data_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            prompts = root / scene.BASE / "提示词"
            shutil.copytree(scene.ROOT / scene.BASE / "提示词", prompts)
            b05 = next(prompts.glob("B05_*.json"))
            data = json.loads(b05.read_text(encoding="utf-8"))
            data["prompt"] = data["prompt"].replace("两颊鼓起", "双颊微微鼓起")
            b05.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            result = plan("--frame", "头像", "--expression", "鼓腮", root=root)
            self.assertIn("双颊微微鼓起", result["prompt"])
            self.assertFalse(result["references"][0]["local_file"])
            b05.unlink()
            with self.assertRaisesRegex(ValueError, "B05"):
                plan(root=root)


class PoseRigTests(unittest.TestCase):
    def test_head_controls(self):
        p = plan("--frame", "头像", "--head", "-35", "10", "-14")
        self.assertEqual([p["rig"][k] for k in ("headYaw", "headPitch", "headRoll")], [-35,10,-14])
        self.assertIn("角尖自然高低差", p["prompt"])
        self.assertFalse(plan("--frame","半身","--upper-only","--wings","画外")["rig"]["close"])
        self.assertTrue(plan("--frame","半身","--upper-only","--wings","画外")["rig"]["upperBody"])
        self.assertFalse(plan("--frame","半身","--upper-only")["rig"]["close"])
        self.assertEqual(plan("--view","回眸")["rig"]["headYaw"], -60)
        self.assertEqual(plan("--view","回眸","--head","0","0","0")["rig"]["headYaw"], 0)
        for angles in (("66","0","0"),("0","-29","0"),("0","0","29"),("nan","0","0")):
            with self.assertRaises(ValueError):
                plan("--head", *angles)

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js")
    def test_mirrored_horns_follow_only_head_and_torso(self):
        import subprocess
        subprocess.run(["node","-e", """
const {buildRig} = require('./scripts/shuangli_rig.js')
const assert = require('node:assert/strict')
const near = (a,b) => assert(Math.abs(a-b)<1e-8)
const dist = (a,b) => Math.hypot(...a.map((v,i)=>v-b[i]))
const base = buildRig({wings:false}).horns
const arc = c => c.slice(1).reduce((s,p,i)=>s+dist(p,c[i]),0)
near(arc(base[0]),20.05953989974569)
near(dist(base[0][0],base[1][0]),12.9)
for (const [i,[x,y,z]] of base[0].entries()) near(dist([-x,y,z],base[1][i]),0)
for (const torso of [{},{twist:28,lean:-15,roll:12,open:70}]) {
 const neutral=buildRig(torso)
 for(const neck of [{headRoll:14},{headPitch:-24,headYaw:57,headRoll:-18}]){
  const rig=buildRig({...torso,...neck})
  assert.deepEqual(rig.skeleton,neutral.skeleton)
  assert.deepEqual(rig.legs,neutral.legs)
  for(const [side,c] of rig.horns.entries()){
   near(arc(c),arc(base[side]))
   for(const [i,p] of c.entries()){
    const [x,y,z]=base[side][i]
    near(dist(p,rig.head([x,y-39,z])),0)
   }
  }
  assert.deepEqual(rig.horns,buildRig({...torso,...neck,open:0}).horns)
 }
}
const tilt = buildRig({headRoll:14}).horns
near(Math.abs(tilt[0].at(-1)[1]-tilt[1].at(-1)[1]),dist(base[0].at(-1),base[1].at(-1))*Math.sin(14*Math.PI/180))
"""],cwd=scene.ROOT,check=True)

    def test_limb_controls_and_precedence(self):
        p = plan("--frame", "半身", "--upper-only", "--scene", "床上伸懒腰")
        self.assertEqual(p["rig"]["armPose"], "伸懒腰")
        self.assertEqual(p["rig"]["armR"], scene.ARM_POSES["伸懒腰"][0])
        self.assertTrue(p["rig"]["upperBody"])
        self.assertIn("上臂、前臂和手掌段长度固定", p["prompt"])
        p = plan("--scene", "伸懒腰", "--arm-right","95","75","92","15","20","-10",
                 "--legs","10","20","30","40","--leg-left","80","20","75","15","-10")
        self.assertEqual(p["rig"]["armR"], [95,75,92,15,20,-10])
        self.assertEqual(p["rig"]["armL"], scene.ARM_POSES["伸懒腰"][1])
        self.assertEqual(p["rig"]["legR"], [10,1,20,0,0])
        self.assertEqual(p["rig"]["legL"], [80,20,75,15,-10])
        for flag, values in (("--arm-right",["176","90","20","15","0","0"]),
                            ("--arm-left",["90","90","-1","0","0","0"]),
                            ("--arm-left",["90","90","10","0","0","nan"]),
                            ("--leg-right",["0","65","150","45","36"]),
                            ("--leg-left",["0","-21","0","0","0"])):
            with self.assertRaises(ValueError):
                plan(flag,*values)
        self.assertFalse(plan("--frame","头像","--scene","招手")["rig"]["close"])
        with self.assertRaises(ValueError):
            plan("--frame","头像","--leg-right","0","1","0","0","0")

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js")
    def test_arm_leg_lengths_and_independence(self):
        import subprocess
        subprocess.run(["node","-e", """
const {buildRig,armPresets}=require('./scripts/shuangli_rig.js')
const assert=require('node:assert/strict')
const dist=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]))
const near=(a,b)=>assert(Math.abs(a-b)<1e-8)
const base=buildRig(), mirror=([x,y,z])=>[-x,y,z]
for(const [a,b] of Object.values(armPresets)){
 const r=buildRig({armR:a,armL:b})
 assert.deepEqual(r.skeleton,base.skeleton);assert.deepEqual(r.horns,base.horns)
 assert.deepEqual(r.legs,base.legs)
 for(const [s,arm] of r.arms.entries()){
  const [shoulder,elbow,wrist,tip]=arm.points
  near(dist(shoulder,elbow),27);near(dist(elbow,wrist),24);near(dist(wrist,tip),15.5)
  assert(dist(shoulder,base.arms[s].points[0])<4.6)
  if([a,b][s?0:1][0]>120)assert(shoulder[1]>base.arms[s].points[0][1])
  assert.equal(arm.fingers.length,5)
  assert(arm.fingers.every(f=>f.length===4))
 }
 if(JSON.stringify(a)===JSON.stringify(b))
  r.arms[0].points.forEach((p,j)=>near(dist(mirror(p),r.arms[1].points[j]),0))
}
const arm=[130,70,42,17,30,-25],leg=[80,21,92,18,-12]
const r=buildRig({armR:arm,legL:leg})
assert.deepEqual(r.arms[0],base.arms[0]);assert.deepEqual(r.legs[1],base.legs[1])
assert.deepEqual(r.skeleton,base.skeleton);assert.deepEqual(r.horns,base.horns)
const [h,k,a,f]=r.legs[0];near(dist(h,k),44);near(dist(k,a),42)
const ankle=buildRig({armR:arm,legL:[...leg.slice(0,4),25]})
assert.deepEqual(ankle.legs[0].slice(0,3),r.legs[0].slice(0,3))
near(dist(a,f),dist(a,ankle.legs[0][3]));assert(dist(f,ankle.legs[0][3])>1)
const neck=buildRig({armR:arm,legL:leg,headRoll:24,open:100})
assert.deepEqual(neck.arms,r.arms);assert.deepEqual(neck.legs,r.legs)
const chest=buildRig({armR:arm,legL:leg,twist:26,lean:15,roll:-11})
r.arms.forEach((a,s)=>a.points.forEach(([x,y,z],j)=>near(dist(chest.arms[s].points[j],chest.back([x,y-39,z])),0)))
assert.deepEqual(chest.legs,r.legs)
"""],cwd=scene.ROOT,check=True)

    def test_rig_scope(self):
        self.assertTrue(plan("--frame", "头像")["rig"]["close"])
        self.assertFalse(plan("--wings", "画外")["rig"]["wings"])
        self.assertEqual(plan("--wing-pose", "收拢")["rig"]["open"], 0)
        self.assertEqual(plan("--outfit", "解放态")["rig"]["open"], 100)
        self.assertEqual(plan("--scene", "低机位抬右膝")["rig"]["right"], 80)
        self.assertEqual(plan("--scene", "仰拍抬左膝")["rig"]["el"], -30)

    def test_explicit_angles_take_priority(self):
        q = plan("--scene", "仰拍抬左膝", "--legs", "45", "30", "0", "0",
                 "--camera", "160", "12", "240", "--torso", "15", "8", "-6")
        r = q["rig"]
        self.assertEqual([r[k] for k in ("right", "left", "el", "roll")], [45, 0, 12, -6])
        with self.assertRaises(ValueError):
            plan("--camera", "0", "0", "nan")

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js")
    def test_wings_follow_chest_and_leg_lengths_hold(self):
        import subprocess
        subprocess.run(["node", "-e", """
const {buildRig}=require('./scripts/shuangli_rig.js')
const dist=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]))
const close=(a,b)=>{if(Math.abs(a-b)>1e-8)throw Error([a,b])}
const base=buildRig()
for(const open of [0,44,70,100]){
 const neutral=buildRig({open})
 const moved=buildRig({open,twist:35,lean:-12,roll:15,right:88,bendR:65})
 for(let i=0;i<2;i++){
  const w=moved.skeleton[i]
  neutral.skeleton[i].forEach(([x,y,z],j)=>close(dist(w[j],moved.back([x,y-39,z])),0))
  close(dist(w[0],w[1]),10.6)
  close(dist(w[1],w[2]),20.8)
  const [h,k,a]=moved.legs[i]
  close(dist(h,k),44);close(dist(k,a),42)
  close(dist(h,base.legs[i][0]),0)
 }
 close(dist(...moved.skeleton.map(w=>w[0])),11.6)
}
"""], cwd=scene.ROOT, check=True)

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js")
    def test_render_is_real_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "pose.png"
            result = plan("--rig-out", str(target), "--scene", "仰视抬右膝")
            self.assertTrue(target.read_bytes().startswith(b"\x89PNG"))
            self.assertTrue(result["references"][-1]["local_file"])
            self.assertIn("未传图", result["status"])
            with self.assertRaises(FileExistsError):
                plan("--rig-out", str(target))

    def test_full_rig_controls(self):
        r = plan("--scene", "坐在床边右手握拳", "--hand-left", "持剑",
                 "--tail-rig", "-90", "12", "8", "132", "--pelvis", "5", "6", "7")["rig"]
        self.assertTrue(r["seated"])
        self.assertEqual(r["legL"], [90, 0, 90, 0, 0])
        self.assertEqual([r[k] for k in ("gr","gl","py","pp","pr","sweep","length")],
                         [2,4,5,6,7,-90,132])
        self.assertFalse(plan("--tail", "画外")["rig"]["tail"])
        for args in [("--toes", "80"), ("--mass","-1","5"), ("--pelvis","0","0","nan"),
                     ("--tail-rig","0","0","0","0")]:
            with self.assertRaises(ValueError):
                plan(*args)

    def test_tail_roll_scene_linkage(self):
        name = "D05_龙尾背棘扭转结构.webp"
        for tail in ("入画", "画外"):
            r = plan("--frame", "半身", "--tail", tail, "--tail-roll", "110")
            self.assertEqual(r["rig"]["tailRoll"], 110)
            self.assertEqual(any(x["path"].endswith(name) for x in r["references"]), tail == "入画")
            self.assertEqual("旧三维背棘的55%" in r["prompt"], tail == "入画")
            self.assertEqual("D05 背棘：" in "".join(r["review"]), tail == "入画")
        self.assertEqual(plan()["rig"]["tailRoll"], 0)
        for value in ("181", "-181", "nan"):
            with self.assertRaises(ValueError):
                plan("--tail-roll", value)

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js")
    def test_tail_roll_geometry(self):
        import subprocess
        subprocess.run(["node", "-e", """
const {buildRig, render}=require('./scripts/shuangli_rig.js')
const assert=require('node:assert/strict')
const dot=(a,b)=>a.reduce((s,x,k)=>s+x*b[k],0), sub=(a,b)=>a.map((x,k)=>x-b[k]), norm=a=>Math.hypot(...a)
for(const pose of [{sweep:60,curl:20},{sweep:-90,curl:55,py:25,pp:13,pr:-12}]){
 const a=buildRig({...pose,tailRoll:0})
 for(const roll of [110,-125,180,-180]){
  const b=buildRig({...pose,tailRoll:roll}),t=b.tail
  assert.deepEqual(a.tail.points,t.points)
  assert.deepEqual(a.tail.radii,t.radii)
  assert.deepEqual(a.arms,b.arms);assert.deepEqual(a.legs,b.legs);assert.deepEqual(a.skeleton,b.skeleton)
  assert.equal(t.spines.length,a.tail.spines.length)
  assert.deepEqual(t.frames[0],a.tail.frames[0])
  assert.notDeepEqual(t.frames[30],a.tail.frames[30])
  for(const s of t.spines){
   assert(Math.abs(dot(sub(s.foot,t.points[s.i]),s.dorsal)-(t.radii[s.i]-.12))<1e-7)
   assert(Math.abs(dot(sub(s.tip,s.foot),s.dorsal)-3.6*(1-s.i/48)*.55)<1e-7)
   assert(s.i<43)
  }
  for(let j=1;j<t.points.length;j++)assert(Math.abs(norm(sub(t.points[j],t.points[j-1]))-126/48)<1e-7)
 }
}
const opt={wings:false,tailOnly:true,dorsalGuide:true,sweep:60,curl:20,lift:25,az:35}
assert.notDeepEqual(render({...opt,tailRoll:0},180,200),render({...opt,tailRoll:110},180,200))
"""], cwd=scene.ROOT, check=True, timeout=60)

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js")
    def test_full_rig_geometry(self):
        import subprocess
        subprocess.run(["node", "-e", """
const {buildRig,render}=require('./scripts/shuangli_rig.js')
const assert=require('node:assert/strict')
const straight=[0,0,0,0,0],opt={legL:straight,legR:straight,detect:true}
const a=buildRig(opt),b=buildRig({...opt,legR:[80,12,65,7,-12],gr:2})
assert(a.report.margin>0 && b.report.margin<0)
assert.deepEqual(a.report.hits,[])
assert.deepEqual(a.gaps,[0,0])
assert(a.soles.every(s=>s.length===9))
assert.notDeepEqual(a.arms[1].fingers,b.arms[1].fingers)
assert.deepEqual(a.arms[0].fingers,b.arms[0].fingers)
const c=buildRig({...opt,py:25,armR:[57,15,110,70,0,0],armL:[47,15,108,83,0,0]})
assert(c.report.hits.some(([n])=>n==='左臂·右臂'))
assert.deepEqual(c.tail.points[0],c.pelvis([0,6,8]))
assert.deepEqual(c.skeleton,a.skeleton)
assert.equal(c.tail.points.length,49)
c.tail.points.slice(1).forEach((p,i)=>assert(Math.abs(Math.hypot(...p.map((v,j)=>v-c.tail.points[i][j]))-126/48)<1e-8))
const pose={armR:[57,15,110,70,0,0],armL:[47,15,108,83,0,0]}
assert.deepEqual(render(pose,160,180),render({...pose,detect:true},160,180))
"""],check=True,timeout=60)
