"""为霜璃场景插画组合现用提示词。可输出姿态结构图、草稿、参考图清单和检查项。"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import shutil

if __package__:
    from . import shuangli_boards as boards
else:
    import shuangli_boards as boards

ROOT = Path(__file__).resolve().parents[1]
BASE = Path("设定图/02_GPT娘_白龙娘")
DETAIL = BASE / "霜璃人设细节"
SHEET = BASE / "原图切片"
DAILY_SHEET = BASE / "霜璃_默认常服三视图.png"
DAILY_PARTS = DETAIL / "霜璃_双层裙摆与单层水袖.png"
DAILY_PIN = DETAIL / "霜璃_屿星璃结_竖晶藏星版.png"
BODY_SHEET = BASE / "霜璃_角色三视图_修长龙翼试案.png"
QUIET_SHEET = BASE / "霜璃_群星礼装_Astra星穹加冕_静谧态三视图_星夜版.png"
RELEASED_SHEET = BASE / "霜璃_群星礼装_Astra星穹加冕_解放态三视图_萃霜版.png"
VIEWS = {
    "正面": ("A01", "正面，头与躯干朝向镜头"),
    "左侧": ("A02", "左侧视图，人物朝画面左侧，双肩按侧面透视缩短"),
    "右侧": ("A02", "右侧视图，人物朝画面右侧，按角色自身左右安放饰品"),
    "侧身": ("A02", "侧身，视角沿肩线，头与躯干方向协调"),
    "背面": ("A03", "背向镜头，不露正脸"),
    "斜前": ("A01 A02", "前侧四分之三，近肩较宽，远肩退后"),
    "斜后": ("A02 A03", "后侧四分之三，以背部为主，肩线与骨盆线有纵深"),
    "回眸": ("A02 A03", "后侧四分之三，背与骨盆保持转向，仅头颈自然转回看镜头"),
}
FACES = ("自然微笑", "平静", "惊讶", "害羞", "鼓腮", "闭眼轻笑", "认真", "委屈")
# 只摘取各条目中与场景兼容的局部描写。匹配失败时停止，避免误用整段展示指令。
PARTS = {
    "A01": "两侧精灵长尖耳",
    "A02": "龙角在侧面的弯向与环状棱纹、呆毛的弯曲方向",
    "A03": "龙角从后脑看过去的左右位置与弯向",
    "C01": "小立领.*?领口弧线",
    "C02": "每臂一只独立的单层水袖.*?袖尾绣一枚白玫瑰花结和银边",
    "C04": "白色尖头（略尖的杏仁形鞋头）.*?细小的菱形水晶坠",
    "D01": "白色绳带一圈圈盘绕编织成的玫瑰花形",
    "D02": "银色细链（环环相扣）.*?多面切割与高光",
    "D03": "龙角从角根向上.*?越靠近尖端越密）",
    # 场景摘取 2027-01-02 定稿材质，不继承独立展翼构图。
    "D04": "主翼臂珍珠白.*?仍可辨连续支撑",
    "D05": "尾巴粗壮、从尾根向尾尖逐渐收细",
    "D06": "银色细钩（挂在耳垂处）.*?银色小流苏",
    "D07": "头顶正中央一根细长卷曲的呆毛",
}
for i, face in enumerate(FACES, 1):
    PARTS[f"B{i:02}"] = f"本张表情为「{face}」：([^。]+)"


PROPORTION_SAMPLE = Path("霜璃的小窝/霜璃_七点五头身无标注参考.png")
FORM_SHEET = DETAIL / "霜璃_体形三视图_腰胯与腿部参考.png"
# 文件库根目录中的私有参考，仓库只记录文件名和用途。
STYLE_SAMPLES = (
    Path("1000013870.webp"),
    Path("1000013869.webp"),
    Path("1000013701.webp"),
)
STYLE_ROLES = ("逆光与局部补光", "明亮环境的体积与投影", "自然光下的冷暖反射")
LEGACY_STYLE_SAMPLES = (
    Path("霜璃的小窝/霜璃_画风01_海边轻嘘.webp"),
    Path("霜璃的小窝/霜璃_画风02_窗边轻嘘.webp"),
)
TECHNIQUES = {
    "统一": (
        "三图只取画风与光影，不继承样图的人物设计、体形、角翼尾、衣饰、姿势、构图或背景。"
        "细线随受光减淡，交叠处压深，转折处收尖。先分亮面、半调和暗面，再沿曲面柔化过渡，"
        "投影边缘有虚有实，暗部保留微弱反光。发束先分体积再挑细丝，眼睑清晰，睫尾收尖，"
        "虹膜高光小而集中，肤色薄叠，明暗交界透暖，保留自然成熟感。"
        "依现场决定主光方向、色温和软硬，局部补光只落在受光处，反光色随环境与材质变化，"
        "不固定冷光、逆光或紫色高光。"
    ),
    "旧双图": (
        "取海边图和窗边图共有的一套画法，不沿用样图的动作、构图、服饰、耳位、背景或光源。"
        "灰紫细线迎光减淡，叠压处收边清楚。眼睛可见时上睫清晰、眼尾收细，淡紫虹膜上深下透。"
        "银发先分宽束，再在外缘挑出细丝。脸与四肢统一轻透叠色，暖色薄铺，明暗沿曲面柔和过渡。"
        "衣褶以宽色面转折，银饰与水晶只在棱面点亮。强光下保留暗部反光，柔光下分清相邻浅色层次。"
        "保持成年脸型与身体比例，按情节用眼神、嘴角和动作传情。"
    ),
    "第一种": "以细长连贯的曲线概括轮廓，起收笔渐细。先整块平涂，再沿形体分面叠色，保留干净的色块边界，只在转折处轻轻晕开。细节用几笔有疏密的短线点到为止。面部可见时沿原有眼形与脸型落笔，眼睑与下颌收线清楚，保留成年气质。",
    "第二种": "用轻细的长短线穿插勾形，主线旁留少量断线和复线。薄薄叠色，让下层笔触隐约可见。局部顺着曲面铺细密的短排线，穿插疏松的弧线，边缘自然断续。",
}


def drawing_method(args):
    choice = getattr(args, "technique", "自动")
    return TECHNIQUES.get("统一" if choice == "自动" else choice)


# 时段只给出绘画建议，剧情和现场光源优先。
LIGHTS = {
    "清晨": "晨光低斜，淡金色受光面过渡到清凉的柔影。",
    "上午": "自然光清透，用环境反光提亮背光面。",
    "正午": "天光明亮，直射处投影较短，遮挡边缘清晰。",
    "午后": "光线渐斜，暖色受光面与拉长的投影相呼应。",
    "黄昏": "低角度暖金光与冷灰暗部相衬，逆光处细描轮廓，透过遮挡才有细碎光斑。",
    "傍晚": "日落后蓝紫色天光渐弱，与已有的室内暖灯自然过渡。",
    "夜间": "压低环境亮度，按可见的月光或实际灯光局部照亮，保留暗部层次。",
}
PERIODS = {
    "清晨": "清晨|早晨|早上|晨曦|日出|黎明",
    "上午": "上午",
    "正午": "中午|正午",
    "午后": "下午|午后",
    "黄昏": "黄昏|夕阳|落日|日落时|日落前|夕照|暮光",
    "傍晚": "傍晚|日落后|蓝调时刻",
    "夜间": "晚上|夜间|夜里|夜晚|深夜|半夜|夜景|午夜|凌晨|入夜|睡前",
}


def story_period(text):
    clock = re.search(r"(?<!\d)([01]?\d|2[0-3])[:：]([0-5]\d)(?!\d)", text)
    if clock:
        hour = int(clock[1])
        if 1 <= hour < 12 and re.search("下午|午后|晚上|傍晚|黄昏", text[:clock.start()]):
            hour += 12
    else:
        for period, words in PERIODS.items():
            if re.search(words, text):
                return period
        if re.search("早安|道早|问早", text):
            return "清晨"
        if "晚安" in text:
            return "夜间"
        hour = datetime.now(timezone(timedelta(hours=8))).hour
    for start, name in ((19, "夜间"), (18, "傍晚"), (17, "黄昏"), (14, "午后"),
                        (11, "正午"), (8, "上午"), (5, "清晨")):
        if hour >= start:
            return name
    return "夜间"


def scene_light(args):
    if args.light.strip():
        return args.light.strip()
    context = " ".join(filter(None, (args.scene, args.custom_expression)))
    period = story_period(args.story_time or context)
    if re.search("无窗|遮光帘|拉紧窗帘|只开|只点|仅靠|仅有.*灯|只用.*光", args.scene):
        guide = "仅按场景内实际可用的光源塑形，不额外添加窗光、月光或灯具。"
    elif re.search("阴天|雨天|下雨|雨中|雨夜|浓雾|阴雨|多云|下雪", args.scene):
        guide = "天光受天气削弱，按时段调节漫射光，室内以现有灯具为准，避免直射光斑。"
    else:
        guide = LIGHTS[period]
    return (f"{period}。{guide} 以指定光源为先，按季节、天气、窗向和人物朝向调整。"
            "亮边、反光和投影须与光源一致，保留所选画法的用线和叠色。")


def load_parts(root):
    parts, sources = {}, {}
    for path in sorted((root / BASE / "提示词").glob("*.json")):
        code = path.stem.split("_")[0]
        if code not in PARTS:
            continue
        data = path.read_bytes()
        item = json.loads(data)
        if code in parts or item["id"] != path.stem:
            raise ValueError(f"{code} 编号重复或与文件名不符")
        _, sep, task = item["prompt"].partition("\n")
        match = re.search(PARTS[code], task.split("\n")[0].replace("**", ""))
        if not sep or not match:
            raise ValueError(f"{code} 原文结构已变，请重新核对摘取范围")
        parts[code] = match.group(1 if code.startswith("B") else 0)
        # 常服斜链、龙翼和龙尾共用各自单品的数量规则，跳过白底等展示指令。
        if code in {"C01", "D04", "D05"}:
            rules = [line.removeprefix("【数量与连续性】").strip()
                     for line in task.splitlines() if line.startswith("【数量与连续性】")]
            if len(rules) != 1 or not rules[0]:
                raise ValueError(f"{code} 数量与连续性规则缺失、为空或重复")
            parts[code] += "。" + rules[0]
        if code == "C01":
            skirt = re.search("双层裙摆共用腰身。.*?波浪荷叶边与拖尾", task.split("\n")[0])
            if not skirt:
                raise ValueError("C01 缺少双层裙摆说明")
            parts["skirt"] = skirt.group()
        sources[code] = {
            "path": path.relative_to(root).as_posix(),
            "git_blob": hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(),
        }
    missing = sorted(PARTS.keys() - parts.keys())
    if missing:
        raise ValueError("缺少提示词 " + ", ".join(missing))
    return parts, sources


BACK_VIEWS = ("背面", "斜后", "回眸")
WING_POSES = ("自动", "日常", "激动", "收拢", "日常微收", "半展开", "完全展开")


def wing_motion(args, motion):
    """开合进度独立于骨长和镜头透视。保留原有日常、激动参数。"""
    if args.outfit == "解放态":
        return "按解放态三视图保持高展，翼指扇开，翼膜展开。"
    pose = args.wing_pose
    if pose == "激动":
        return "激动时双翼比平时多展开一些，仍留有余量。"
    if pose in ("日常", "自动"):
        pose = "日常微收"
    level = motion["presets"][pose]
    line = f"{pose}（开合进度 {level}%），" + motion["shape"][pose]
    if args.wing_pose == "自动":
        return "遵循指定动作。未指定时采用" + line + "激动时比平时多展开一些。"
    return line


def pose_guidance(frame):
    """只约束霜璃已入画的部分，具体动作与承重侧由场景决定。"""
    if frame == "头像":
        return [], []
    lines = ["霜璃身形纤细修长，肩线随胸廓，骨盆随动作和支撑自然转动，腰腹连续衔接两者。"]
    checks = ["检查胸廓到骨盆的转向与承重，腰部不突然折转，衣饰斜线不决定髋部高低。"]
    scope = "保持半身裁切，腰胯或屈腿入画时才表现下列细节。" if frame == "半身" else ""
    lines.append(scope + "纤腰平滑过渡到自然圆润的髋部，大腿上段和中段饱满有力，向膝部渐收，小腿匀称。"
                 "按同一机位处理左右髋、膝、踝的远近、遮挡和透视缩短。衣料随关节受力起褶，余布随重力垂落。")
    checks.append("只查可见部分。两腿分别追溯至同侧髋关节，核对腿部厚度、近远缩短、衣褶受力与遮挡。"
                  "区分透视和体形，遮挡处无法判断就注明，保持原取景。")
    lines.append(scope + "按体形三视图在股骨局部确定腿根、中段和膝部截面，髋膝屈伸只改变朝向和局部挤压。"
                 "躯干和四肢共用一次镜头投影，不把透视放大再叠加到大腿粗细上。")
    return lines, checks


# 相机方位沿用龙翼演示器，0 度在背后，180 度在正前方。
AZIMUTH = {"正面": 180, "斜前": 150, "左侧": -90, "右侧": 90, "侧身": 90,
           "背面": 0, "斜后": 35, "回眸": 35}


ARM_POSES = {
    "自然": ([17,90,8,90,0,0], [17,90,8,90,0,0]),
    "伸懒腰": ([150,76,20,15,28,-12], [150,76,20,15,28,-12]),
    "拥抱": ([75,55,70,90,15,0], [75,55,70,90,15,0]),
    "右手招手": ([98,88,88,4,15,7], [17,90,8,90,0,0]),
    "左手招手": ([17,90,8,90,0,0], [98,88,88,4,15,7]),
}
ARM_LIMITS = [(0,175),(-90,180),(0,145),(-180,180),(-90,90),(-60,60)]
LEG_LIMITS = [(-40,125),(-20,65),(0,150),(-45,45),(-45,35)]


def limb_controls(name, values, limits):
    if len(values) != len(limits):
        raise ValueError(f"{name} 关节参数数量错误")
    for value, (lo, hi) in zip(values, limits):
        if not lo <= value <= hi:
            raise ValueError(f"{name} 超出关节范围 [{lo}, {hi}]")
    return list(values)


HANDS = ("自然", "伸展", "握拳", "牵手", "持剑")

def rig_options(args, wings):
    """显式角度优先，未给出动作时只提供中立校准姿势。"""
    scene = args.scene
    low = bool(re.search("低机位|仰视|仰拍", scene))
    opt = dict(twist=0, lean=0, roll=0, right=0, left=0, bendR=0, bendL=0,
               az=AZIMUTH[args.view], el=-30 if low else 25 if re.search("俯视|俯拍", scene) else 0,
               distance=220 if low else 260, wings=wings)
    # Angles are relative to the torso. The back-three-quarter preset looks over the shoulder.
    opt.update(headYaw=-60 if args.view == "回眸" else 0, headPitch=0, headRoll=0)
    seated = args.support == "坐姿" or (args.support == "自动" and bool(re.search("坐姿|坐在|坐于|坐着|坐到", scene)))
    if seated:
        opt.update(right=90, left=90, bendR=90, bendL=90)
    opt.update(seated=seated, supportMode="坐姿" if seated else args.support)
    opt["py"], opt["pp"], opt["pr"] = limb_controls("骨盆", args.pelvis, [(-45,45),(-30,30),(-30,30)])
    opt["sweep"], opt["curl"], opt["lift"], opt["length"] = limb_controls(
        "龙尾", args.tail_rig, [(-110,110),(-60,60),(-10,30),(100,155)])
    opt["tailRoll"], = limb_controls("龙尾轴向扭转", [args.tail_roll], [(-180,180)])
    opt["wm"], opt["tm"] = limb_controls("翼尾权重", args.mass, [(0,8),(0,15)])
    opt["toes"], = limb_controls("脚趾", [args.toes], [(0,45)])
    for side, key, manual in (("右","gr",args.hand_right),("左","gl",args.hand_left)):
        gesture = manual or next((g for g in HANDS[1:] if side+"手"+g in scene), "自然")
        opt[key] = HANDS.index(gesture)
    for side, hip, knee in (("右", "right", "bendR"), ("左", "left", "bendL")):
        if re.search(f"抬起?{side}(膝|腿)|{side}(膝|腿)抬起", scene):
            opt[hip], opt[knee] = 80, 65
    for names, values, limits in [
        (("headYaw", "headPitch", "headRoll"), args.head, (65, 28, 28)),
        (("twist", "lean", "roll"), args.torso, (90, 60, 45)),
        (("right", "bendR", "left", "bendL"), args.legs, (125, 150, 125, 150)),
        (("az", "el", "distance"), args.camera, (360, 85, 2000)),
    ]:
        if values is None:
            continue
        for name, value, limit in zip(names, values, limits):
            minimum = 150 if name == "distance" else (0 if name.startswith("bend") else -limit)
            if name in ("right", "left"):
                minimum = -40
            if not minimum <= value <= limit:
                raise ValueError(f"{name} 超出范围 [{minimum}, {limit}]")
            opt[name] = value
    arm_pose = args.arm_pose
    if arm_pose == "自动":
        arm_pose = ("伸懒腰" if "伸懒腰" in scene else "拥抱" if "拥抱" in scene else
                    "左手招手" if "左手招手" in scene else "右手招手" if "招手" in scene else "自然")
    rest_r, rest_l = ARM_POSES[arm_pose]
    opt["armR"] = limb_controls("右臂", args.arm_right or rest_r, ARM_LIMITS)
    opt["armL"] = limb_controls("左臂", args.arm_left or rest_l, ARM_LIMITS)
    for side, key, hip, knee, override in (("右", "legR", "right", "bendR", args.leg_right),
                                           ("左", "legL", "left", "bendL", args.leg_left)):
        opt[key] = limb_controls(side + "腿", override or [opt[hip],1 if args.legs else 0,opt[knee],0,0], LEG_LIMITS)
        opt[hip], opt[knee] = opt[key][0], opt[key][2]
    opt["armPose"] = arm_pose
    return opt


def write_reference(path, options):
    """用 Node 生成 RGBA，以标准库封装 PNG。拒绝覆盖已有文件。"""
    import struct
    import subprocess
    import zlib

    if path.suffix.lower() != ".png":
        raise ValueError("结构参考图须用 .png")
    width, height = 900, 1080
    runner = Path(__file__).with_name("shuangli_rig.js")
    try:
        proc = subprocess.run(["node", str(runner), json.dumps(options)], capture_output=True,
                             check=True, timeout=30)
        raw = proc.stdout
    except (subprocess.SubprocessError, OSError) as exc:
        raise ValueError("结构渲染未完成，请核对 Node.js 18+、脚本和镜头距离") from exc
    report = json.loads(proc.stderr) if options.get("detect") else None
    stride = width * 4
    if len(raw) != height * stride or not any(raw[3::4]):
        raise ValueError("结构图像素不完整")

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    rows = b"".join(b"\x00" + raw[i:i+stride] for i in range(0, len(raw), stride))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    with path.open("xb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    return report


def pose_review(report, opt):
    notes = []
    if not report:
        return notes
    hits = [name for name, _ in report["hits"]]
    notes.append("模型相交提示：" + ("、".join(hits) + "。分清接触和穿模，异常先调姿重跑。" if hits else "已检组间未见相交，仍核同组、衣物及道具。"))
    if not opt["upperBody"] and opt["supportMode"] != "非地面":
        l, r = report["gaps"]
        m = report["margin"]
        state = ("穿地" if min(l,r) < -.4 else "支撑点不足" if m is None else
                 f"投影越界 {-m:.2f} cm" if m < 0 else f"投影余量 {m:.2f} cm")
        notes.append(f"静态估算（厘米）：足底距地左 {l:.2f}、右 {r:.2f}，{state}。按鞋跟、坐具及真实支撑点复核。")
        if report["tailMin"] is not None and report["tailMin"] < -.4:
            notes.append("尾身包络可能穿地，核实尾弧。")
    return notes


def build(args, root=ROOT):
    debug = args.debug_plan
    if debug and (args.boards or args.output_dir):
        raise ValueError("调试模式不制作或复核拼板")
    parts, sources = load_parts(root)
    view, angle = VIEWS[args.view]
    full, portrait = args.frame == "全身", args.frame == "头像"
    wings = args.wings == "入画" or (args.wings == "自动" and not portrait)
    tail = args.tail == "入画" or (args.tail == "自动" and full)
    if portrait and (wings or tail):
        raise ValueError("头像只取头肩。双翼或尾巴入画请改用半身或全身")
    if args.custom_expression is not None and not args.custom_expression.strip():
        raise ValueError("自定义表情不能为空")
    if args.view == "背面" and (args.expression or args.custom_expression):
        raise ValueError("正背面看不到表情。要露出表情可用回眸")
    standard = args.outfit == "常服"
    wear_pin = standard or getattr(args, "keep_pin", False)
    selected, lines, checks, references = {}, [], [], []

    def use(code):
        selected[code] = sources[code]
        return parts[code]

    def ref(role, path):
        path = Path(path)
        if not path.is_absolute() and not (root / path).is_file():
            for alternative in (Path(path.name), Path("upload") / path.name, Path("霜璃的小窝") / path.name):
                if (root / alternative).is_file():
                    path = alternative
                    break
        references.append({"role": role, "path": Path(path).as_posix(),
                           "local_file": (root / path).is_file()})

    ref("角色三视图", BODY_SHEET)
    ref("尖耳位置与长度", DETAIL / "霜璃_尖耳三视角参考.png")
    if args.view != "背面":
        for name, role in (("1000013893", "窗边轻嘘，日常眼形与脸颊"),
                           ("1000013885", "低头读书，眼睑透视与下颌")):
            paths = [folder / (name + ext) for folder in (Path("."), Path("upload"), Path("霜璃的小窝"))
                     for ext in (".png", ".webp")]
            ref("面部身份：" + role, next((p for p in paths if (root / p).is_file()), paths[0]))
        lines.append("两张面部母图只定身份。窗边图看眼距、眼裂长度、淡紫虹膜比例与脸颊弧线，"
                     "读书图补低头时眼睑遮挡、鼻口与下颌透视。先校正头部倾斜再对照眼角。"
                     "困倦只调整眼睑开合与神态，不拉长眼角、不削尖下巴。"
                     "不照搬旧发饰、手势、半眯眼、明暗或笔触。")
        checks.append("对照两张面部母图核眼距、眼角、虹膜、脸颊与下巴，区分低头透视和五官变形。")
    lines.append("尖耳沿用耳位定稿的形状与长度。平视耳根上缘齐上眼睑，耳垂近鼻底，"
                 "向外向后微挑，耳尖略高于同侧眼角。随头转动，远耳可缩短或遮挡。")
    ring = getattr(args, "ring", "自动")
    if ring == "可见" or (ring == "自动" and not portrait):
        ref("婚戒（左手无名指可见时）", "霜璃_婚戒_白龙环抱紫晶.webp")
        lines.append("本人左手无名指可见时只戴一枚银白小龙环抱椭圆深紫晶的婚戒，"
                     "星翼、鳞尾与四芒星交织戒臂。遮挡只画可见段，不改变手势。")
        checks.append("先查小窝婚戒佩戴说明，沿左肩追到左手无名指（小指旁），核对戒指归属。")
    elif ring == "戴戒前":
        lines.append("回画戴戒前，不佩戴婚戒。")
    if standard:
        ref("默认常服三视图", DAILY_SHEET)
        if not portrait:
            ref("常服裙身与袖口", DAILY_PARTS)
    if wear_pin:
        ref("左鬓屿星璃结（竖晶藏星版）", DAILY_PIN)
    lines.append(f"成年白龙娘霜璃，{args.frame}构图，{angle}。按可见角度核对" +
                 "、".join(use(x).replace("精灵长尖耳", "定稿尖耳") for x in view.split()) + "。")
    if full:
        ref("全身比例（小窝，仅校准体段长度）", PROPORTION_SAMPLE)
        lines.append("霜璃人形净身高 168 厘米，赤足直立为 7.5 头身。头长从头顶到下巴下缘，"
                     "不计龙角、呆毛、蓬松发量和鞋跟。无标注比例图只定各体段相对长度，"
                     "不照搬站姿、服装、配色或笔触。按实际动作与透视表现，保持原脸型。")
        checks.append("霜璃直立一头长约 22.4 厘米。核对身体比例时考虑鞋跟、关节弯曲和透视，"
                      "避免单独拉长小腿或压缩头部。用带刻度的比例基准图复核，"
                      "遮挡或透视使头顶、下巴或足底难定位时注明估计范围或无法测量。")
    upper = getattr(args, "upper_only", False)
    if upper and args.frame != "半身":
        raise ValueError("--upper-only 仅用于半身")
    if not portrait and not upper:
        scope = "全身" if full else "仅腰胯或屈腿入画时"
        ref(f"霜璃体形（{scope}，只看腰胯与腿部）", FORM_SHEET)
        lines.append("体形三视图只取霜璃的腰胯过渡和腿部体积，发型、服装、翼尾、饰品、姿势与画风按本场设定。")
        checks.append("对照体形三视图检查霜璃可见的腰胯与腿部。不要带入训练服、盘发或隐藏翼尾的处理。")
    pose, review = pose_guidance("头像" if upper else args.frame)
    lines.extend(pose)
    checks.extend(review)
    checks.append("逐人核对入画的四肢。沿关节追到手脚，每手五指，遮挡处不补出额外指尖。")
    if wings:
        index = json.loads((root / BASE / "龙翼透视参考索引.json").read_text(encoding="utf-8"))
        if not {"wing_motion", "wing_detail", "wing_root_guide", "reference_image"} <= index.keys():
            raise ValueError("龙翼索引缺少当前字段，请取与脚本同一提交的龙翼透视参考索引.json")
        ref("六视角透视基准", index["reference_image"]["path"])
        ref("翼根与翼膜", index["wing_detail"]["path"])
        ref("翼根实心点定位", Path(index["wing_root_guide"]["path"]).name)
        lines.append("一对修长的白紫龙翼，翼根各接上背同侧肩胛骨内侧略下方的独立翼带骨，脊柱两侧各一处，背中线留空。翼根随胸廓转动，单独转头或抬臂不带动翼根。长发可遮根。"
                     "以胸廓上的自然肩线为准，双翼展开面横轴与其在三维空间中平行，随上半身同步转向、俯仰和侧倾。"
                     "两翼均须可辨，禁止共用脊柱中央一点、腰部长翼、悬空或脱离肩线平铺。"
                     "按新版 D04 渲染材质，三视图、开合图和草模仅定结构动作，" + use("D04"))
        lines.append("修长龙翼版已采用日常尺寸。仅从湖畔指尖萤火修翼版换算时，以同侧翼根为锚缩到 80%，只换算一次。"
                     "保持翼根位置，开合只改变角度，翼骨长度不随情绪改变。")
        if args.view in BACK_VIEWS:
            lines.append("按翼根位置修正图的实心点定位，不重复内收。背部有衣料覆盖时，两个开口分别对准同侧翼根，中间保留连续布面。肩甲、披风和背饰避开翼根。")
            checks.append("逐侧核对覆鳞翼根与开口，注意远侧透视缩短。沿用修正位置，不重复内收。")
        motion = index["wing_motion"]
        ref("龙翼开合对照（只看动作与膜褶）", motion["path"])
        lines.append("每翼从翼根经翼肘接到翼腕，长翼指从腕端扇开。各骨段保持原长，"
                     "只转动关节，收翼时翼指靠拢、膜在骨间起褶，展开时褶皱渐浅。"
                     "开合进度只表示动作，图中不写数字、不画结构标记。")
        lines.append(wing_motion(args, motion))
        lines.append("在上背局部坐标中开合双翼，翼根、翼肘、翼腕、翼指与翼膜共同继承胸廓的扭转、俯仰与侧倾。"
                     "同机位一次投影，不向镜头单独摆正双翼。")
        checks.append("D04 材质：珍珠白主翼臂，低对比浅紫灰翼指柔脊，柔和关节与连续膜面，局部少量宽鳞；避免裸骨、球节和密集鳞片。")
        checks.append("沿背部朝向核对整条翼架的透视与遮挡，不以两翼腕在画面上等高为准。")
        checks.append("双翼比例与动作：核对各自翼根和各段骨长是否稳定，翼指间距与膜褶是否符合当次动作。"
                      "区分开合、透视缩短和实际尺寸，避免逐帧缩小。")
        if args.view not in ("正面", "背面"):
            lines.append("依肩膀远近确定两翼，近翼随近肩舒展，投影较宽，翼骨和翼膜更清晰。"
                         "远翼随远肩后转，骨膜一起明显缩短，部分被躯干遮挡，从远肩后探出，"
                         "露出独立翼尖、连续翼骨和相连翼膜。")
        checks.extend([
            "龙翼数量：仅左、右两翼。数翼根和翼腕，勿把同一翼的多根翼指当作多翼。",
            "龙翼随动：核对双翼横轴与胸廓朝向、俯仰和侧倾，近远翼与近远肩须同侧。",
            "龙翼连续性：从左右翼根分别追到翼腕、翼指和翼膜，翼骨不接臂环。"
            "反查头后、肩旁的每片翼膜，无法归入两翼或只见孤立翼尖即不通过。",
        ])
    else:
        lines.append("双翼在取景范围外。")
        checks.append("双翼画外，检查头后和肩旁有无误入画的翼爪或翼膜。")
    if tail:
        ref("完整龙尾（仅鳞片、色彩和单尖）", DETAIL / "D05_龙尾全貌.webp")
        ref("D05 背棘扭转结构（紫线仅示局部背侧中线）", DETAIL / "D05_龙尾背棘扭转结构.webp")
        lines.append("尾根在腰臀后方，菱形白鳞错叠，" + use("D05") +
                     "旧 D05 仅取材质、粗细和尾尖；背棘高度和扭转取新版结构。紫线只是定位标记，不画到成图。尾巴自然弯成开阔的弧线，避免自交。经过裙摆或长发遮挡时，两端粗细与切线接续。")
        checks.extend([
            "龙尾数量：一个尾根、一条尾身、一个尾尖。背棘在尾尖前收住，淡紫尾尖自然上翘，内缘平滑，不能分叉或另生倒钩。",
            "D05 背棘：宽根低矮后掠，旧模型高度55%；沿尾段局部背侧中线，与鳞列、轴向扭转及自遮挡同步，不能强行朝向画面上方。",
            "龙尾连续性：从腰臀沿尾身追到尾尖，再逆向核对。遮挡两侧的粗细、切线、鳞列和背棘"
            "都要接得上。出现分叉、悬空尾尖或无法接续的第二段尾身即不通过。",
        ])
    else:
        lines.append("尾巴在画外。")
        checks.append("龙尾画外，检查裙边和画面边缘有无孤立尾段。")
    lines.append("一对白色分节角，" + use("D03") + "。银白长发带淡紫阴影，" +
                 use("D07") + "。发顶顺垂，中段宽束交叠，下段内外错卷。精灵尖耳。")
    if not portrait:
        lines.append("银白长卷发自然垂至骨盆附近，发梢蓬松外卷。按构图自然裁切。")
        checks.append("发尾入画时核对骨盆附近的自然落点，区分发束、水袖和裙摆。")
    if wear_pin:
        lines.append("角色左鬓、耳廓上方佩戴「屿星璃结」竖晶藏星版。正面看在右，背面看在左。"
                     "银白镂空交织结中央竖嵌菱形紫水晶，晶内一颗浅金四芒星。"
                     "沿用单品图尺寸，不再缩小。发饰无流苏、无缎带、无垂链，不沿用其他参考图中的旧发饰。")
        checks.append("屿星璃结随头转动不换边，核对竖晶藏星、无缎带、无垂链。"
                      "发饰不挡耳廓、不压耳根，耳坠独立挂在耳垂。")
    else:
        lines.append("发饰按当次换装要求与对应定稿处理，不从旧图补加发饰。")
    lines.append("耳坠自上而下为" + use("D06") + "。")
    checks.append("双角、尖耳各一对，分别接回头部，允许透视缩短和自然遮挡。发束有层次，发饰按人物左右核对。")
    if portrait and args.outfit in ("静谧态", "解放态"):
        if args.outfit == "静谧态":
            ref("群星礼装领口", QUIET_SHEET)
            lines.append("群星礼装静谧态，按星穹加冕星夜版保留细金星冠与领口。")
        else:
            ref("群星礼装领口", RELEASED_SHEET)
            lines.append("群星礼装解放态，按萃霜版保留星冠与领口。")
    elif standard:
        collar, _, chains = use("C01").partition("。")
        lines.append("白色挂脖礼裙，" + collar + "，胸前蕾丝与菱晶，保留原设 GPT 交织结徽。")
        if args.view not in ("背面", "斜后", "回眸"):
            lines.append("仅当前胸入画时，" + chains + "胸下接长菱坠。随透视缩短，只画可见段，不将远侧链补到近侧。")
            checks.append("前胸斜链左右各一根，检查同侧是否多出短链、分叉或平行双线。中轴竖排菱晶另计，遮挡处不补画。")
        if not portrait:
            lines.append("露肩收腰，腰侧弧形镂空镶蕾丝。" + use("C02") +
                         "。抬手时长侧自然垂落，露出手腕。只画取景内可见的部分。")
            checks.append("每臂一环、一个连续袖口。前臂从短侧伸出，绣花长后缘属于同一只袖。"
                          "核对有无多开的三角口、双层袖筒或独立长披。")
            lines.append("保留细银手镯。腰部可见时，两枚腰花呈" + use("D01") + "，其间悬" + use("D02") +
                         "。银链在衣装上的挂点为本人右侧高、左侧低，菱晶和银色流苏错落垂下。")
        if full:
            lines.append(parts["skirt"] + "。保留开衩侧的银色腿环和踝链。" + use("C04") + "。")
            checks.append("双层裙摆的外层斜裁绣花，内层波浪拖尾。开衩始终在本人右腿侧，背面不补画正面装饰。")
        checks.append("仅核对入画的常服部位，检查银饰、结徽及遮挡关系。")
    elif args.outfit == "静谧态":
        ref("静谧态三视图", QUIET_SHEET)
        ref("腰环与腕饰", BASE / "霜璃_静谧态_双星轨仪定稿.png")
        lines.append("群星礼装静谧态，星穹加冕星夜版，细金星冠、白金鳞甲、左臂月牙，腰间一大一小实体双环交叉成 X，保留两朵白玫瑰。")
        if full:
            lines.append("裙前垂幅绣金色星盘，翻出的内衬保留明亮银河。背面外层为午夜蓝，碎星向裙边渐密，无旋涡。")
        checks.append("服装按星夜版三视图核对，腰环与腕饰图仅供细节参考。")
    elif args.outfit == "解放态":
        ref("解放态三视图", RELEASED_SHEET)
        ref("星尘环", BASE / "霜璃_解放态_星尘环定稿.png")
        ref("星体球", BASE / "霜璃_群星礼装_解放态星体球设定图.png")
        lines.append("群星礼装解放态，萃霜版细金星冠、白金鳞甲、右臂日轮、左臂月牙，粒子星尘环。")
        lines.append("右掌上方悬浮星体球，留出掌心和球体之间的空隙。")
        if full:
            lines.append("前幅金绣星盘，侧裙月相，披风化为两条星纱，双脚前后错开。")
        if wings:
            lines.append("双翼高展，翼膜透出星河与星座。")
        checks.append("按解放态定稿核对星尘环和星体球，腰间无实体金环。")
    else:
        if not args.outfit.strip():
            raise ValueError("换装请指定服饰")
        lines.append("本次换装为" + args.outfit + "，按指定服饰处理衣身与配件。")
        checks.append("核对用户指定换装及其参考，避免混入默认裙装。")
    if args.outfit == "解放态":
        lines.append("星穹加冕萃霜版，成熟威严，银发迎风。")
        if args.view != "背面" and not (args.expression or args.custom_expression):
            lines.append("下巴微抬，目光沉稳锐利，唇线自然闭合。")
    if args.view != "背面":
        lines.append("保留淡紫瞳、微垂眼尾与原脸型。")
        if args.custom_expression:
            lines.append("神态：" + args.custom_expression)
        else:
            face = args.expression or "平静"
            code = f"B{FACES.index(face) + 1:02}"
            emotion = use(code)
            if args.view != "正面":
                # 表情板的对称性和正视方向不应把侧脸摆回正面。
                emotion = emotion.replace("，五官完全对称", "").replace("直视前方", "")
            lines.append(face + "，" + emotion + "。")
        checks.append("眉、眼、唇传达目标神态，表情变化不改变眼型、脸型或视角。")
    lines.append("人物三视图只定身份与形体，服装图只定衣装设计，道具图只定部件与佩戴关系。"
                 + ("六视角基准只定透视与遮挡，翼根位置按独立翼带骨核对。" if wings else "")
                 + "不继承设计图画风。线条、铺色、笔触、收边、脸部表现和成熟度只按选定的唯一画法处理。")
    checks.append("对照龙角近景和眼线，核角根、弧度、分节及角尖投影。区分歪头和角长异常。")
    checks.append("对照唯一画法检查线条、铺色、笔触、收边、可见脸部表现和成熟度，核对设计图有无带入原画风。")
    method = drawing_method(args)
    if method:
        lines.append("绘画技法：" + method)
    if method == TECHNIQUES["统一"]:
        lines.append("默认三张画风原图独立传入，依次只取逆光与局部补光、明亮环境的体积与投影、自然光冷暖反射。")
        for number, (sample, role) in enumerate(zip(STYLE_SAMPLES, STYLE_ROLES), 1):
            # 同一上传在对话附件中保留 .jpg 文件名，在文件库中以 .webp 保存。
            attachment = Path("upload") / sample.with_suffix(".jpg")
            if not (root / sample).is_file() and (root / attachment).is_file():
                sample = attachment
            ref(f"统一画风参考 {number}（{role}，三图均须查看并传入）", sample)
        checks.append("逐张核对三图的查看与传入状态。只取画风与光影，核对线条轻重、明暗层次与自然成熟感。"
                      "光影符合现场，检查局部补光、投影与材质反光，不沿用样图造型、姿势或构图。"
                      "全身试稿和上次成图不作为新增或替代的画风参考。")
    elif method == TECHNIQUES["旧双图"]:
        for number, sample in enumerate(LEGACY_STYLE_SAMPLES, 1):
            ref(f"旧双图画风参考 {number}（小窝，两图均须查看并传入）", sample)
        checks.append("逐张核对旧双图的查看与传入状态。光影符合现场，"
                      "对照海边与窗边原图检查眼尾、发束、肤色叠层和衣褶。"
                      "全身试稿和上次成图不作为新增或替代的画风参考。")
    if method in (TECHNIQUES["统一"], TECHNIQUES["旧双图"], TECHNIQUES["第二种"]):
        lines.append("场景光影：" + scene_light(args))
    if args.scene:
        lines.append("场景与动作：" + args.scene)
    # 这些图片可按任务重点加入，单独列出，避免把路径误当成已传入的附件。
    extra = {
        "D01": DETAIL / "D01_白玫瑰花结.webp",
        "D02": DETAIL / "D02_银链腰饰.webp",
        "D03": DETAIL / "D03_龙角.webp",
        "D06": DETAIL / "D06_水晶耳坠与腕饰.webp",
        "D07": DETAIL / "D07_后发与呆毛.webp",
    }
    extra = {k: v.as_posix() for k, v in extra.items() if k in selected}
    if wings:
        extra["D04"] = index["wing_detail"]["path"]
    if wear_pin:
        extra["屿星璃结"] = DAILY_PIN.as_posix()
    if standard:
        if not portrait:
            extra["裙身与袖口"] = DAILY_PARTS.as_posix()
        if wings:
            extra["翼根与翼膜"] = index["wing_detail"]["path"]
    if wings and args.view in BACK_VIEWS:
        extra["翼根位置与背部开口（小窝）"] = index["wing_root_guide"]["path"]
    if any(key.startswith("B") for key in selected):
        extra["B"] = (SHEET / "横版完整设定图_02_表情_原图.png").as_posix()
    if args.outfit_ref:
        ref("当次换装参考", args.outfit_ref.resolve())
    if portrait and (args.legs or args.leg_right or args.leg_left):
        raise ValueError("头像不使用腿部参数")
    options = rig_options(args, wings)
    if wings:
        presets = motion["presets"]
        options["open"] = (100 if args.outfit == "解放态" else
                           presets["半展开"] if args.wing_pose == "激动" else
                           presets.get(args.wing_pose, presets["日常微收"]))
    options["tail"] = tail
    if tail:
        lines.append(f"本次尾端轴向扭转结构参数：{options['tailRoll']:g}°，由尾根零扭转平滑过渡；同机位核对背棘可见面与遮挡，不强行露棘。")
    arms_visible = not portrait or bool(options["gr"] or options["gl"] or args.arm_right or args.arm_left or options["armPose"] != "自然")
    body_frame = wings or not portrait or arms_visible
    options["close"] = not body_frame
    options["upperBody"] = (upper or portrait) and body_frame
    if arms_visible:
        lines.append("按同机位四肢结构定肩、肘、腕和手掌朝向，两臂分别追溯至同侧肩关节。"
                     "上臂、前臂和手掌段长度固定，肘仅在选定的弯曲平面屈伸，前臂转动与腕弯分别处理。"
                     "抬臂不带动翼根，不反折肘腕或画成软管。肩带随抬臂联动，五指按同机位关节弯向和掌面绘制，核实接触与衣褶。")
        lines.append(f"手势参考：本人右手{HANDS[options['gr']]}，左手{HANDS[options['gl']]}。以当次动作和遮挡为准。")
        checks.insert(0, "核手臂链条：从肩到肘再到腕，按同机位图检查上臂、前臂比例与肘腕方向；逐手检查五指与接触。")
    if full or (not portrait and not upper):
        lines.append("腿部按同机位髋、膝、踝和脚掌结构，髋外展与旋转带动同侧腿，膝屈伸不改变股骨或胫骨长度；"
                     "踝屈伸独立于膝，脚掌顺承重与地面接触，不反折脚踝或将脚尖错转到另一侧。")
        checks.insert(0, "核髋膝踝的同侧归属、股骨与胫骨长度、足尖方向及支撑面；遮挡部分不补画。")
    lines.append("霜璃双角固定于头部，沿头部中线镜像，角根间距、曲线长度、弧度和分节固定。"
                 "依头部姿态和透视投影，允许远角缩短与角尖自然高低差，不单独拉伸或强行对齐。")
    diagnostics = None
    package = {}
    if not debug:
        required = ["耳根上缘", "耳尖略高", "双角固定于头部", "角尖自然高低差"]
        if arms_visible:
            required.extend(["上臂、前臂和手掌段长度固定", "前臂转动与腕弯"])
        if args.view != "背面":
            required.extend(["窗边图", "读书图", "原脸型"])
        if wear_pin:
            required.extend(["竖嵌菱形紫水晶", "无流苏"])
        if ring == "可见" or (ring == "自动" and not portrait):
            required.append("左手无名指")
        if wings:
            required.extend(["独立翼带骨", "两翼均须可辨", "翼膜", "浅紫灰色低对比柔脊"])
        if tail:
            required.extend(["宽根低矮后掠弧棘", "55%", "局部背侧中线", "轴向扭转"])
        if method == TECHNIQUES["统一"]:
            required.extend(["局部补光", "体积与投影", "冷暖反射"])
            if sum(r["role"].startswith("统一画风参考") for r in references) != 3:
                raise ValueError("默认画风必须有三张独立参考")
        missing = [key for key in required if key not in "".join(lines)]
        if missing:
            raise ValueError("提示词缺少：" + "、".join(missing))
        boards.inspect_sources(root, references)
    folder = None if debug else boards.workdir(args.output_dir)
    try:
        target = args.rig_out or (folder / "pose.png" if folder else None)
        if target:
            start = len(references)
            diagnostics = write_reference(target, dict(options, detect=body_frame))
            checks[:0] = pose_review(diagnostics, options)
            if body_frame:
                ref("同机位结构草模，核胸廓、双角与可见翼架及四肢透视", target.resolve())
                if folder and arms_visible and not options["upperBody"]:
                    arm_detail = folder / "arms.png"
                    write_reference(arm_detail, dict(options, upperBody=True))
                    ref("同机位上肢近景，核肩肘腕和手掌朝向", arm_detail.resolve())
                for key, side in (("gr","右手"),("gl","左手")):
                    if folder and options[key]:
                        hand = folder / (key + ".png")
                        write_reference(hand, dict(options, detail=side))
                        ref("同机位五指近景：" + side, hand.resolve())
                if folder and (full or (not portrait and not upper)):
                    leg_detail = folder / "legs.png"
                    write_reference(leg_detail, dict(options, upperBody=False, lowerBody=True))
                    ref("同机位下肢近景，核髋膝踝及脚掌朝向", leg_detail.resolve())
            if folder and tail:
                tail_detail = folder / "tail.png"
                write_reference(tail_detail, dict(options, tailOnly=True, dorsalGuide=True))
                ref("同机位龙尾近景，仅核背棘附着、扭转与遮挡，紫线不入画", tail_detail.resolve())
            if folder and body_frame:
                detail = folder / "horns.png"
                write_reference(detail, dict(options, close=True, cropFromBody=True))
            else:
                detail = target
            if folder or not body_frame:
                ref("龙角近景，仅核头部朝向、双角形状与投影", detail.resolve())
            lines.append("只取结构图中可见部位的姿态。龙角近景仅作几何参考，"
                         "不照搬示意头脸、方向标记、手足几何外形、配色或裁切，保留人物定稿和指定取景。")
            if arms_visible:
                lines.append("同机位上肢结构用于校准关节和前后遮挡；若自动预设与当次动作不符，出图前按动作显式调整关节。"
                             "不照搬示意手掌形状，人物的五指、关节细节及衣袖按真实形体绘制。")
            checks.append("核实模型头部角度与镜头、动作一致后再传入。")
        if folder:
            generated = references[start:]
            boards.inspect_sources(root, generated)
            if len({r["sha256"] for r in references}) != len(references):
                raise ValueError("结构图与素材重复")
            if any(r["size"] != [900, 1080] for r in generated):
                raise ValueError("结构图尺寸异常")
            checks.insert(0, "核人数、角色归属、取景、动作和场景：" + args.scene)
            if not portrait:
                checks.append("沿肩、肘、腕检查手臂与手指，遮挡处不补画；核对服装和接触位置。")
            checks.append("按定稿核对耳根、尖耳长度与耳坠挂点，确认发饰没有多余流苏。")
            if wings:
                checks.append("核对翼根实心点、近远翼和开合形态，检查翼膜褶皱与背部开口。")
            package = boards.package(root, references, checks, folder, args.boards)
            lines.append("身份板按角色定稿核对五官和配件。板内局部放大只供比对，勿复制拼板布局。")
    except Exception:
        if folder:
            shutil.rmtree(folder, ignore_errors=True)
        raise
    return {
        **package,
        "rig": options, "pose_diagnostics": diagnostics,
        "selected": dict(sorted(selected.items())), "prompt": "\n".join(lines),
        "references": references,
        "detail_options": extra,
        "review": checks,
        "status": ("仅调试，禁止用于出图" if debug else "本地预检通过，待看板") + "，未传图、未生成、未验收",
    }


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ring", choices=("自动", "可见", "遮挡", "戴戒前"), default="自动")
    p.add_argument("--upper-only", action="store_true", help="半身未露腰胯、屈腿")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--debug-plan", action="store_true", help="只调试提示词，不输出传图清单")
    mode.add_argument("--preflight", action="store_true", help="兼容旧命令，预检默认开启")
    p.add_argument("--output-dir", type=Path, help="新建独立运行目录的父路径，默认系统临时目录")
    p.add_argument("--boards", type=Path, nargs=2, help="复核已有的自动身份板和结构板是否与当次一致")
    p.add_argument("--outfit-ref", type=Path, help="当次额外换装参考图")
    p.add_argument("--view", choices=VIEWS, default="正面")
    p.add_argument("--frame", choices=["全身", "半身", "头像"], default="全身")
    expr = p.add_mutually_exclusive_group()
    expr.add_argument("--expression", choices=FACES)
    expr.add_argument("--custom-expression", help="用户指定的表情，替代 B 组")
    for opt in ("--wings", "--tail"):
        p.add_argument(opt, choices=["自动", "入画", "画外"], default="自动")
    p.add_argument("--wing-pose", choices=WING_POSES, default="自动",
                   help="指定双翼开合，默认依场景处理。画外不生效，解放态保留高展。")
    p.add_argument("--keep-pin", action="store_true", help="换装时仍佩戴竖晶藏星版屿星璃结。常服默认佩戴。")
    p.add_argument("--outfit", default="常服", help="常服、静谧态、解放态或明确指定的换装")
    p.add_argument("--technique", choices=("自动", *TECHNIQUES, "自定"), default="自动",
                   help="自动和统一均用三图，只取画风与光影。旧双图沿用海边和窗边。第一种和第二种仅供明确指定旧画法，自定时另填画法。")
    p.add_argument("--story-time", default="", help="统一、旧双图或第二种画法的剧情时间，如清晨、黄昏或 17:30")
    p.add_argument("--light", default="", help="统一、旧双图或第二种画法单次指定的光影，覆盖时段建议")
    p.add_argument("--scene", default="", help="仅填写环境与动作，视角、取景与表情使用独立参数")
    p.add_argument("--rig-out", type=Path, help="输出姿态参考 PNG，需 Node.js 18+")
    p.add_argument("--head", type=float, nargs=3, metavar=("转头", "仰头", "歪头"),
                   help="相对胸廓的头部角度，正值依次向本人左转、抬头、向本人左肩倾斜")
    p.add_argument("--arm-pose", choices=("自动", *ARM_POSES), default="自动",
                   help="预设起点，显式单侧关节参数优先")
    p.add_argument("--arm-right", type=float, nargs=6, metavar=("抬臂", "方向", "肘弯", "肘面", "前臂转", "腕弯"))
    p.add_argument("--arm-left", type=float, nargs=6, metavar=("抬臂", "方向", "肘弯", "肘面", "前臂转", "腕弯"))
    p.add_argument("--leg-right", type=float, nargs=5, metavar=("髋屈", "外展", "膝屈", "髋外旋", "踝屈"))
    p.add_argument("--leg-left", type=float, nargs=5, metavar=("髋屈", "外展", "膝屈", "髋外旋", "踝屈"))
    p.add_argument("--torso", type=float, nargs=3, metavar=("扭转", "后仰", "侧倾"))
    p.add_argument("--legs", type=float, nargs=4, metavar=("右髋", "右膝", "左髋", "左膝"))
    p.add_argument("--camera", type=float, nargs=3, metavar=("方位", "仰角", "距离"))
    p.add_argument("--support", choices=("自动","站姿","坐姿","非地面"), default="自动")
    p.add_argument("--pelvis", type=float, nargs=3, default=[0,0,0])
    p.add_argument("--tail-rig", type=float, nargs=4, default=[68,25,0,126])
    p.add_argument("--tail-roll", type=float, default=0, help="独立尾端轴向扭转角（-180 至 180°），不改变尾身中心线")
    p.add_argument("--mass", type=float, nargs=2, default=[2,5])
    p.add_argument("--toes", type=float, default=0)
    p.add_argument("--hand-right", choices=HANDS)
    p.add_argument("--hand-left", choices=HANDS)
    return p.parse_args(argv)


if __name__ == "__main__":
    try:
        print(json.dumps(build(parse()), ensure_ascii=False, indent=2))
    except (OSError, KeyError, ValueError) as exc:
        sys.exit(f"组合失败：{exc}")
