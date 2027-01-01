"""本地预检和参考板排版。只处理本次计划列出的文件，不上传或改写原图。"""
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def convert(*args):
    exe = shutil.which("magick") or shutil.which("convert")
    if not exe:
        raise ValueError("制作参考板需要 ImageMagick 7 或 6")
    try:
        proc = subprocess.run([exe, "-regard-warnings", *args], capture_output=True,
                              check=True, timeout=120)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ValueError("ImageMagick 无法解码或排版：" +
                         (exc.stderr or b"timeout").decode(errors="replace")[:300]) from exc
    return proc.stdout.decode().strip()


def inspect_image(path):
    # 用像素签名检查完整解码，文件扩展名可能与实际格式不同。
    if not path.is_file():
        raise ValueError(f"缺图 {path}")
    try:
        info = convert(str(path.resolve()), "-format", "%m %w %h %#", "info:")
        fmt, w, h, signature = info.split()
        if fmt not in {"PNG", "JPEG", "WEBP"} or len(signature) != 64:
            raise ValueError("需要单帧 PNG、JPEG 或 WebP")
        return int(w), int(h), signature
    except ValueError as exc:
        raise ValueError(f"损坏或格式异常 {path}：{exc}") from exc


def inspect_sources(root, refs):
    signatures, errors = {}, []
    for ref in refs:
        path = root / ref["path"]
        try:
            w, h, key = inspect_image(path)
            if key in signatures:
                raise ValueError(f"重复图片 {path} 与 {signatures[key]}")
            signatures[key] = path
            ref.update(size=[w, h], sha256=digest(path))
        except ValueError as exc:
            errors.append(str(exc))
    if errors:
        raise ValueError("\n".join(errors))


def make_board(root, refs, output):
    """优先展示两张脸的局部，另保留每张完整原图。记录每个格子的范围。"""
    faces = [r for r in refs if r["role"].startswith("面部身份：")]
    cols = 1 if len(refs) == 1 and not faces else (2 if len(refs) <= 6 else 3)
    width = 920 if cols == 1 else 3000
    top = 1120 if faces else 0
    rows = math.ceil(len(refs) / cols)
    row_h = 1100 if cols == 1 else min(980, (4800 - top) // rows)
    height = top + rows * row_h
    cmd = ["-size", f"{width}x{height}", "xc:white"]
    cells = []

    def place(ref, box, crop=None):
        x, y, w, h = box
        cmd.extend(["(", str((root / ref["path"]).resolve())])
        if crop:
            cmd.extend(["-crop", crop, "+repage"])
        inner = f"{w-20}x{h-20}"
        cmd.extend(["-resize", inner, "-background", "white", "-gravity", "center",
                    "-extent", inner, "+repage", ")", "-gravity", "NorthWest",
                    "-geometry", f"+{x+10}+{y+10}", "-composite"])
        cells.append(dict(role=ref["role"], source=ref["path"], box=box, crop=crop))

    for n, face in enumerate(faces):
        w, h = face["size"]
        # 两张指定母图的归一化取景，保留完整脸颊、下巴和两耳。
        left, top_y, span, high = ((.26, .10, .49, .22) if n == 0 else (.13, .21, .58, .48))
        crop = f"{max(1,round(w*span))}x{max(1,round(h*high))}+{round(w*left)}+{round(h*top_y)}"
        place(face, [n*1500, 0, 1500, top], crop)
    for n, ref in enumerate(refs):
        place(ref, [n % cols * (width // cols), top + n // cols * row_h, width // cols, row_h])
    convert(*cmd, "-strip", "-quality", "95", str(output))
    if inspect_image(output)[:2] != (width, height):
        raise ValueError(f"拼板尺寸错误 {output}")
    return cells


def package(root, refs, checks, folder, previous=None):
    groups = {"style": [], "identity": [], "structure": []}
    for ref in refs:
        role = ref["role"]
        if role.startswith(("统一画风参考", "旧双图画风参考")):
            group = "style"
        elif role.startswith(("角色三视图", "尖耳", "面部身份", "婚戒", "左鬓")):
            group = "identity"
        else:
            group = "structure"
        groups[group].append(ref)
    slots = [root / r["path"] for r in groups["style"]]
    manifest = {}
    for name in ("identity", "structure"):
        members = groups[name]
        if not members:
            continue
        target = folder / (name + ".jpg")
        cells = make_board(root, members, target)
        if [c["source"] for c in cells if not c["crop"]] != [r["path"] for r in members]:
            raise ValueError(f"{name} 拼板缺少素材")
        manifest[name] = dict(cells=cells, sha256=digest(target))
        slots.append(target)
    if previous:
        if len(slots) != 5:
            raise ValueError("复核两张旧板仅适用于三张画风原图和两张板的场景")
        for supplied, fresh in zip(previous, slots[-2:]):
            if inspect_image(supplied) != inspect_image(fresh):
                raise ValueError(f"旧板与当次参考不一致，请去掉 --boards 重新排版：{supplied}")
    if len(slots) > 5 or len(set(map(digest, slots))) != len(slots):
        raise ValueError("输入重复或超过五张")
    for ref in refs:
        if digest(root / ref["path"]) != ref["sha256"]:
            raise ValueError(f"排版过程中素材发生变化：{ref['path']}")
    payload = dict(input_slots=[str(p.resolve()) for p in slots], boards=manifest)
    (folder / "manifest.json").write_text(json.dumps(dict(payload, references=refs),
                                         ensure_ascii=False, indent=2), encoding="utf-8")
    review = folder / "review.md"
    review.write_text("# 霜璃成图验收（待人工看图）\n\n逐项填通过、未通过、遮挡无法判断或不适用。\n\n"
                      + "".join(f"- [ ] {item}\n" for item in checks), encoding="utf-8")
    return dict(payload, review_file=str(review), output_dir=str(folder))


def workdir(parent):
    if parent:
        parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="shuangli-", dir=parent)).resolve()
