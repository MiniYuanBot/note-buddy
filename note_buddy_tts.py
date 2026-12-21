#!/usr/bin/env python3
"""Note Buddy 中文笔记转 MP3。适用于 Windows、WSL 和 macOS。Python 3.9+。

把本文件放在 note-buddy 根目录。每个系统使用自己的 Python 环境。
Windows PowerShell（已有可用的 python 时可直接使用）
    python -m venv "$HOME/.venvs/note-buddy"
    & "$HOME/.venvs/note-buddy/Scripts/python.exe" -m pip install -U edge-tts
    & "$HOME/.venvs/note-buddy/Scripts/python.exe" note_buddy_tts.py --sample

WSL / macOS（bash、zsh）
    python3 -m venv "$HOME/.venvs/note-buddy"
    source "$HOME/.venvs/note-buddy/bin/activate"
    python -m pip install -U edge-tts
    python note_buddy_tts.py --sample

下面以当前环境的 python 为例。若在 PowerShell 未激活环境，沿用上面的 python.exe 路径。
    python -m pip install -U edge-tts
    python note_buddy_tts.py --dry-run
    python note_buddy_tts.py
    python note_buddy_tts.py --only operating-system/output/L09 --rate=+10%
    python note_buddy_tts.py --only "*/L09/chapters/01-*.md" --preview

生成时会把清洗后的文本发送给微软在线合成。--preview 和 --dry-run 完全离线。
默认输出到笔记库根目录下的 audio/，保持相对路径。只复制 MP3 和
playlist.m3u8 即可在手机上听。请保留电脑上的 .state 以便增量更新和续传。
Windows 与 WSL 可以共用同一份笔记和音频。切换系统前先结束上一批任务。
--root 和 --out 可传带空格的路径，请加引号。--only 匹配笔记库内相对路径。
原笔记只读。删除笔记不会自动删除已有音频。公式为规则转换，请抽查复杂推导。
"""

from __future__ import annotations

import argparse
import asyncio
import fnmatch
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from xml.sax.saxutils import escape

VOICE = "zh-CN-XiaoyiNeural"
SKIP_DIRS = {"input", "workspace", "node_modules", "venv", "__pycache__"}
COMMANDS = {
    "times": "乘以",
    "cdot": "乘以",
    "div": "除以",
    "pm": "正负",
    "mp": "负正",
    "lt": "小于",
    "gt": "大于",
    "le": "小于等于",
    "leq": "小于等于",
    "leqslant": "小于等于",
    "ge": "大于等于",
    "geq": "大于等于",
    "geqslant": "大于等于",
    "neq": "不等于",
    "ne": "不等于",
    "approx": "约等于",
    "equiv": "恒等于",
    "sim": "波浪号",
    "propto": "正比于",
    "infty": "无穷大",
    "partial": "偏导",
    "nabla": "纳布拉",
    "ldots": "一直到",
    "cdots": "一直到",
    "dots": "一直到",
    "prime": "撇",
    "bmod": "模",
    "mod": "模",
    "to": "趋于",
    "rightarrow": "指向",
    "Rightarrow": "推出",
    "implies": "推出",
    "iff": "当且仅当",
    "Leftrightarrow": "当且仅当",
    "in": "属于",
    "notin": "不属于",
    "subseteq": "包含于",
    "subset": "真包含于",
    "cup": "并",
    "cap": "交",
    "emptyset": "空集",
    "forall": "任意",
    "exists": "存在",
    "land": "且",
    "lor": "或",
    "neg": "非",
    "alpha": "阿尔法",
    "beta": "贝塔",
    "gamma": "伽马",
    "delta": "德尔塔",
    "Delta": "大写德尔塔",
    "theta": "西塔",
    "epsilon": "艾普西隆",
    "varepsilon": "艾普西隆",
    "sigma": "西格玛",
    "rho": "柔",
    "mu": "缪",
    "lambda": "兰姆达",
    "pi": "派",
    "Pi": "大写派",
    "omega": "欧米伽",
    "phi": "斐",
    "varphi": "斐",
    "tau": "陶",
    "log": "对数",
    "ln": "自然对数",
    "lim": "极限",
    "min": "最小值",
    "max": "最大值",
    "lfloor": "向下取整，",
    "rfloor": "，",
    "lceil": "向上取整，",
    "rceil": "，",
    "langle": "左尖括号",
    "rangle": "右尖括号",
    "lvert": "绝对值",
    "rvert": "",
    "quad": "，",
    "qquad": "，",
}
SYMBOLS = {
    "+": "加",
    "-": "减",
    "−": "减",
    "*": "乘以",
    "/": "除以",
    "×": "乘以",
    "=": "等于",
    "<": "小于",
    ">": "大于",
    "≤": "小于等于",
    "≥": "大于等于",
    "≠": "不等于",
    "≈": "约等于",
    "∞": "无穷大",
    "→": "指向",
    "!": "的阶乘",
    "(": "左括号",
    ")": "右括号",
    "[": "左方括号",
    "]": "右方括号",
    "&": "",
    ",": "，",
}
FORMULA = re.compile(
    r"(?<!\\)\$\$(.+?)(?<!\\)\$\$|\\\[(.+?)\\\]|"
    r"(?<![\\$])\$(?![\s$])([^\n$]+?)(?<![\\\s])\$|\\\((.+?)\\\)",
    re.DOTALL,
)
FENCE = re.compile(r"^(`{3,}|~{3,})")
LINK = re.compile(r"(!?)\[([^\]\n]*)\]\((?:[^()\n]|\([^()\n]*\))*\)")
NAV = re.compile(r"^\[(?:本讲目录|课程目录|返回目录|上一节|下一节|上一讲|下一讲)[^\]]*\]\(")
ATTR = re.compile(r"^---[ \t]*\n(.*?)^(?:---|\.\.\.)[ \t]*(?:\n|$)", re.MULTILINE | re.DOTALL)


def say_math(expr: str) -> str:
    """递归读取常用 LaTeX 参数。未识别的标记保留名称，不推断等式含义。"""
    s = re.sub(r"\\(?:begin|end)\{[^{}]*\}|\\(?:left|right|limits|displaystyle)\b", "", expr)
    s = re.sub(r"\\[!,;: ]", " ", s).replace(r"\\", "，").replace(r"\%", "%")
    s = s.replace("<=", "≤").replace(">=", "≥").replace("!=", "≠")
    tokens = re.findall(r"\\[a-zA-Z]+|\\.|[0-9]+(?:\.[0-9]+)?|[a-zA-Z]+|[^\s]", s)
    i = 0

    def peek():
        return tokens[i] if i < len(tokens) else ""

    def take():
        nonlocal i
        token = peek()
        i += 1
        return token

    def sequence(end=""):
        result = []
        while peek() and peek() != end:
            result.append(atom())
        if end and peek() == end:
            take()
        if result and result[0] == "减":
            result[0] = "负"
        return " ".join(x for x in result if x)

    def atom():
        t = take()
        if t == "{":
            return sequence("}")
        if t == "}":
            return ""
        if t == "_":
            return "下标 " + atom()
        if t == "^":
            power = atom()
            return {"2": "的平方", "3": "的立方", "撇": "撇"}.get(power, "的 " + power + " 次方")
        if not t.startswith("\\"):
            return SYMBOLS.get(t, t)
        name = t[1:]
        if name in ("frac", "tfrac", "dfrac"):
            numerator, denominator = atom(), atom()

            def group(x):
                return "左括号 " + x + " 右括号" if re.search("加|减|乘以|除以", x) else x

            return group(numerator) + " 除以 " + group(denominator)
        if name == "sqrt":
            if peek() == "[":
                take()
                degree = sequence("]")
                return atom() + " 的 " + degree + " 次方根"
            return "根号下 " + atom() + "，"
        if name == "binom":
            return "从 " + atom() + " 中选 " + atom() + " 的组合数"
        if name in ("sum", "prod", "int"):
            bounds = {}
            while peek() in ("_", "^"):
                side = take()
                bounds[side] = atom()
            low, high = bounds.get("_", ""), bounds.get("^", "")
            limit = ("从 " + low if low else "") + (" 到 " + high if high else "")
            return limit + "，" + {"sum": "求和", "prod": "连乘", "int": "积分"}[name] + "，"
        if name in ("overline", "bar", "hat", "widehat", "vec"):
            return {"overline": "上划线", "bar": "上划线", "vec": "向量"}.get(name, "帽子") + " " + atom()
        if name in (
            "text",
            "mathrm",
            "operatorname",
            "mathbf",
            "mathcal",
            "mathbb",
            "mathsf",
            "mathtt",
            "textbf",
            "mathit",
            "boldsymbol",
            "boxed",
        ):
            return atom()
        return COMMANDS.get(name, name)

    try:
        spoken = sequence()
    except RecursionError:
        return "此处公式请参阅原笔记"
    return re.sub(r"([\u4e00-\u9fff]) +(?=[\u4e00-\u9fff])", r"\1", spoken).strip(" ，")


def inline(line: str) -> str:
    line = re.sub(r"!\[\[.*?\]\]", "", line)
    line = re.sub(r"\[\[([^\]]+)\]\]", lambda m: m[1].split("|")[-1].split("/")[-1], line)
    line = LINK.sub(lambda m: "" if m[1] else m[2], line)
    line = re.sub(r"\[\^[^\]]+\]|https?://[^\s，。；）)>\]]+", "", line)
    line = re.sub(r"</?[A-Za-z][\w-]*(?:\s+[^>]*)?/?>", "", line)
    line = line.replace("**", "").replace("__", "")
    line = re.sub(r"\*([^\s*](?:[^*]*?[^\s*])?)\*", r"\1", line)
    line = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"\1", line)
    line = re.sub(r"(~~|==)(.+?)\1", r"\2", line)
    line = line.replace("`", "").replace(r"\$", "$")
    line = re.sub(r"\s*\^[a-zA-Z0-9-]+$", "", line)
    line = re.sub(r"\s+", " ", html.unescape(line)).strip(" ·")
    line = re.sub(r"，(?: *，)+", "，", line.replace("→", " 指向 "))
    line = re.sub(r"\$(\d[\d,]*(?:\.\d+)?)([Kk]?)", lambda m: m[1] + (" 千" if m[2] else "") + "美元", line)
    return re.sub(r" *([，。！？、；：]) *", r"\1", line)


def clean_note(raw: str, math_mode: str = "speak") -> tuple[str, str]:
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    meta = ATTR.match(raw)
    title = ""
    if meta:
        key = re.search(r"^title:\s*(.+)$", meta[1], re.MULTILINE)
        if key:
            title = key[1].strip().strip("'\"")
        raw = raw[meta.end() :]
    raw = re.sub(r"<!--.*?-->|%%.*?%%", "", raw, flags=re.DOTALL)
    lines = []
    fence = ""
    source = False
    footnote = False
    for row in raw.splitlines():
        quoted = row.lstrip().startswith(">")
        line = re.sub(r"^\s*(?:>\s*)+", "", row).strip()
        if fence:
            if re.fullmatch(re.escape(fence[0]) + f"{{{len(fence)},}}", line):
                fence = ""
            continue
        if source and quoted:
            continue
        source = False
        if footnote and (not line or row.startswith(("    ", "\t"))):
            continue
        footnote = bool(re.match(r"^\[\^[^\]]+\]:", line))
        if footnote or NAV.match(line) or re.fullmatch(r"[-*_]{3,}", line):
            continue
        if re.match(r"^\[[^\]]+\]:\s+\S+", line) or re.match(r"^%%", line):
            continue
        marker = FENCE.match(line)
        if marker:
            fence = marker[1]
            continue
        line = re.sub(r"^\[![\w-]+\][+-]?\s*", "", line)
        if quoted and re.fullmatch(r"(?:来源|资料来源|参考来源|可视化资源)[：:]?", line):
            source = True
            continue
        if line.startswith("# ") and not title:
            title = inline(line[2:])
        line = re.sub(r"^#{1,6}\s+|^[-*+]\s+(?:\[[ xX-]\]\s*)?", "", line)
        lines.append(line)

    def formula(m):
        expr = next(x for x in m.groups() if x is not None)
        if math_mode == "skip":
            return "此处公式略" if len(expr) > 24 else ""
        return " " + say_math(expr) + " "

    body = FORMULA.sub(formula, "\n".join(lines))
    speech = []
    headers = []
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("|") and line.count("|") >= 2:
            cells = [inline(x.replace(r"\|", "|")) for x in re.split(r"(?<!\\)\|", line.strip("|"))]
            if all(re.fullmatch(r":?-+:?", x) for x in cells):
                continue
            if not headers:
                headers = cells
                continue
            line = "，".join(
                (headers[i] + "，" if i < len(headers) and headers[i] else "") + x
                for i, x in enumerate(cells)
                if x
            )
        else:
            headers = []
            line = inline(line)
        if line and re.search(r"\w", line):
            speech.append(line if line[-1] in "。！？：；，…!?." else line + "。")
    return title, "\n".join(speech)


def chunk_text(text: str, budget: int = 3000) -> list[str]:
    """在 Edge 内部切片前先按停顿分段，计入 XML 转义的字节数。"""
    chunks, part, size = [], [], 0
    for sentence in re.split(r"(?<=[。！？；\n])", text):
        cost = len(escape(sentence).encode("utf-8"))
        if size + cost > budget:
            if "".join(part).strip():
                chunks.append("".join(part).strip())
            part, size = [], 0
        if cost <= budget:
            part.append(sentence)
            size += cost
        else:
            for char in sentence:
                n = len(escape(char).encode("utf-8"))
                if size + n > budget:
                    chunks.append("".join(part).strip())
                    part, size = [], 0
                part.append(char)
                size += n
    chunks.append("".join(part).strip())
    return [p for p in chunks if p]


def nfc(value: str) -> str:
    """让不同系统返回的组合、分解形式文件名使用同一个缓存键。"""
    return unicodedata.normalize("NFC", value)


def local_path(value: str) -> Path:
    """接受本机路径。在 Windows 和 WSL 之间转换常用的盘符路径。"""
    if not value.strip():
        raise argparse.ArgumentTypeError("路径不能为空")
    portable = value.replace("\\", "/")
    if os.sep == "\\":
        mount = re.fullmatch(r"/mnt/([a-zA-Z])(?:/(.*))?", portable)
        if mount:
            portable = f"{mount[1].upper()}:/{mount[2] or ''}"
    elif re.match(r"^[a-zA-Z]:/", portable):
        converter = shutil.which("wslpath") if sys.platform == "linux" else None
        if converter:
            try:
                result = subprocess.run(
                    [converter, "-u", portable],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    check=True,
                    timeout=5,
                ).stdout.rstrip("\r\n")
            except (OSError, subprocess.SubprocessError) as exc:
                raise argparse.ArgumentTypeError("盘符路径转换失败，请直接使用 WSL 路径") from exc
            if not result.startswith("/"):
                raise argparse.ArgumentTypeError("请使用 WSL 绝对路径")
            portable = result
        else:
            drive = Path("/mnt") / portable[0].lower()
            if sys.platform != "linux" or not drive.is_dir():
                raise argparse.ArgumentTypeError("请使用本机路径，例如 ~/Documents/note-buddy")
            portable = str(drive / portable[3:].lstrip("/"))
    try:
        return Path(portable).expanduser()
    except RuntimeError as exc:
        raise argparse.ArgumentTypeError(f"无法展开用户目录 {value}") from exc


def natural(s: str):
    return tuple((0, int(p)) if p.isdecimal() else (1, p.casefold()) for p in re.split(r"([0-9]+)", nfc(s)))


def note_order(p: Path):
    # 目录页在本讲的各节之前，课程的思考题汇总放在最后。
    name = {"index.md": "00", "questions.md": "zzzz"}.get(p.name.lower(), p.name)
    return tuple(natural(x) for x in (*p.parts[:-1], name))


def linked(p: Path) -> bool:
    return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)())


def discover(root: Path, out: Path) -> list[Path]:
    found = []

    def fail(error):
        raise error

    for base, dirs, files in os.walk(root, onerror=fail):
        folder = Path(base)
        dirs[:] = [
            d
            for d in dirs
            if not d.startswith(".")
            and d.lower() not in SKIP_DIRS
            and not (folder == root and d == "audio")
            and not linked(folder / d)
            and (folder / d).resolve() != out
        ]
        for name in files:
            path = folder / name
            if name.startswith(".") or path.suffix.lower() != ".md" or linked(path):
                continue
            if name.lower() in {"agents.md", "claude.md"} or (
                folder == root and name.lower() == "readme.md"
            ):
                continue
            if path.resolve().is_relative_to(root) and path.is_file():
                found.append(path.relative_to(root))
    return sorted(found, key=note_order)


def selected(p: Path, args) -> bool:
    if args.chapters_only and "chapters" not in (x.casefold() for x in p.parts):
        return False
    name = nfc(p.as_posix()).casefold()
    for key in args.only:
        key = nfc(key).replace("\\", "/").removeprefix("./").rstrip("/").casefold()
        if name.startswith(key + "/") or fnmatch.fnmatchcase(name, key):
            return True
    return not args.only


def track_name(p: Path, title: str):
    lecture = next((x for x in p.parts if re.fullmatch(r"L\d+", x, re.IGNORECASE)), "")
    title = title or p.stem
    return f"{lecture} {title}" if lecture and not title.startswith(lecture) else title


def id3(title: str, album: str) -> bytes:
    """ID3v2.3 文本标签，便于播放器显示中文标题。"""
    frames = bytearray()
    for key, value in [(b"TIT2", title), (b"TALB", album), (b"TPE1", "Note Buddy")]:
        payload = b"\x01\xff\xfe" + value.encode("utf-16le")
        frames.extend(key + len(payload).to_bytes(4, "big") + b"\0\0" + payload)
    size = bytes((len(frames) >> shift) & 127 for shift in (21, 14, 7, 0))
    return b"ID3\x03\x00\x00" + size + frames


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def portable_part(name: str, suffix: str = "") -> str:
    """输出文件兼容 Windows 保留名称及非法字符，普通名称保持不变。"""
    original = nfc(name)
    safe = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", original).rstrip(" .")
    if re.fullmatch(
        r"CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]", safe.partition(".")[0].rstrip(), re.IGNORECASE
    ):
        safe = "_" + safe
    # 为 .mp3 后缀和重名标记预留空间，限制按 UTF-8 字节计算。
    if len((safe + suffix).encode("utf-8")) > 255:
        safe = safe.encode("utf-8")[:236].decode("utf-8", errors="ignore")
    if not safe or safe != original:
        safe = (safe or "_") + "-" + digest(original.encode())[:10]
    return safe + suffix


def audio_path(rel: Path) -> Path:
    parts = [portable_part(x) for x in rel.parts[:-1]]
    return Path(*parts, portable_part(rel.stem, ".mp3"))


def plan_outputs(notes: list[Path]) -> dict[Path, Path]:
    """区分大小写的磁盘上的两份笔记不能在另一台机器上互相覆盖。"""
    result = {}
    used = set()
    for rel in sorted(notes, key=lambda p: (nfc(p.as_posix()), p.as_posix())):
        audio = audio_path(rel)
        candidate = audio
        seq = 0
        while candidate.as_posix().casefold() in used:
            seq += 1
            tag = digest(f"{seq}/{rel.as_posix()}".encode())[:10]
            candidate = audio.with_name(portable_part(audio.stem, f"-{tag}.mp3"))
        used.add(candidate.as_posix().casefold())
        result[rel] = candidate
    return result


def state_path(out: Path, audio_rel: Path) -> Path:
    key = digest(nfc(audio_rel.as_posix()).encode("utf-8"))
    return out / ".state" / (key + ".json")


def write_atomic(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def read_state(file: Path) -> dict:
    try:
        data = json.loads(file.read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def check_mp3(data: bytes):
    # edge-tts 返回由 MPEG 音频帧组成的片段，本脚本只在最终文件开头写一次标签。
    if len(data) < 100 or data[0] != 255 or (data[1] & 0xE0) != 0xE0:
        raise ValueError("没有收到有效的 MP3 帧")
    # 当前服务的 MPEG-2 Layer III / 24 kHz / 48 kbps。检查最后一帧是否完整。
    if data[1] & 0xFE == 0xF2 and data[2] & 0xFC == 0x64:
        pos = 0
        while pos < len(data):
            if (
                pos + 4 > len(data)
                or data[pos] != 255
                or data[pos + 1] & 0xFE != 0xF2
                or data[pos + 2] & 0xFC != 0x64
            ):
                raise ValueError("音频帧不完整")
            pos += 144 + ((data[pos + 2] >> 1) & 1)
        if pos != len(data):
            raise ValueError("末尾音频帧不完整")


class SpeechError(Exception):
    pass


async def request_audio(text: str, args) -> bytes:
    import edge_tts

    for attempt in range(1, 4):
        try:
            client = edge_tts.Communicate(text, voice=args.voice, rate=args.rate)
            audio = bytearray()
            async for event in client.stream():
                if event["type"] == "audio":
                    audio.extend(event["data"])
            check_mp3(audio)
            return bytes(audio)
        except Exception as exc:
            name = type(exc).__name__
            if attempt == 3 or "Certificate" in name or getattr(exc, "status", None) in (401, 403):
                raise SpeechError(f"{name}，{str(exc)[:210]}") from exc
            delay = (10 if getattr(exc, "status", None) == 429 else 2) * attempt
            print(f"    {name}，{delay} 秒后重试（{attempt}/2）", flush=True)
            await asyncio.sleep(delay)
    raise AssertionError("重试次数错误")


async def convert(task, args, out: Path):
    rel, title, text = task
    if args.sample:
        end = re.search(r"[。！？]", text[110:200])
        text = text[: 110 + end.end() if end else 200].strip()
    album = {
        "operating-system": "操作系统",
        "computer-organization-and-architecture": "计算机组织与体系结构",
    }.get(rel.parts[0], rel.parts[0] if len(rel.parts) > 1 else "Note Buddy")
    label = nfc(track_name(rel, title))
    tag = id3(label, nfc(album))
    audio_rel = Path(args.preview_path) if args.sample else args.targets[rel]
    dest = out / audio_rel
    if not dest.resolve().is_relative_to(out) or linked(dest):
        raise ValueError("输出路径指向目标目录以外或为链接")
    state_dir = out / ".state"
    if linked(state_dir) or not state_dir.resolve().is_relative_to(out):
        raise ValueError("状态目录指向输出目录以外")
    state = state_path(out, audio_rel)
    info = read_state(state)
    key = digest(tag + f"{args.voice}\0{args.rate}\0{text}".encode())
    if dest.exists() and not args.force:
        if not args.sample and nfc(info.get("source", rel.as_posix())) != nfc(rel.as_posix()):
            raise FileExistsError("此音频对应另一篇同名笔记，请更换输出目录或检查文件名")
        if "sha256" not in info or digest(dest.read_bytes()) != info["sha256"]:
            raise FileExistsError("已有未登记或被修改的同名音频。请先移走它，或用 --force 明确覆盖")
        if key == info.get("key"):
            return "跳过"
    pieces = chunk_text(text)
    cache = state_dir / key
    if linked(cache):
        raise ValueError("分段缓存目录不能是链接")
    audio = bytearray(tag)
    completed = []
    for i, piece in enumerate(pieces, 1):
        f = cache / (digest(piece.encode()) + ".part")
        chunk = None
        if not args.force and f.is_file() and not linked(f):
            try:
                chunk = f.read_bytes()
                check_mp3(chunk)
            except ValueError:
                chunk = None
        status = "复用" if chunk else "合成"
        print(f"    {status} {i}/{len(pieces)}", flush=True)
        if not chunk:
            chunk = await request_audio(piece, args)
            write_atomic(f, chunk)
        audio.extend(chunk)
        completed.append(f)
    write_atomic(dest, audio)
    info = {
        "key": key,
        "sha256": digest(audio),
        "title": label,
        "source": nfc(rel.as_posix()),
        "voice": args.voice,
        "rate": args.rate,
    }
    write_atomic(state, json.dumps(info, ensure_ascii=False, indent=2).encode())
    for f in completed:
        f.unlink(missing_ok=True)
    try:
        cache.rmdir()
    except OSError:
        pass
    return "完成"


def playlist(out, notes, targets):
    entries = ["#EXTM3U"]
    for rel in notes:
        name = targets[rel].as_posix()
        state = state_path(out, targets[rel])
        if not (out / name).is_file():
            continue
        info = read_state(state)
        if nfc(info.get("source", "")) == nfc(rel.as_posix()):
            label = info.get("title") or rel.stem
            entries += [f"#EXTINF:-1,{label}", "./" + name]
    if len(entries) > 1:
        write_atomic(out / "playlist.m3u8", ("\n".join(entries) + "\n").encode("utf-8"))


def parse_args():
    ap = argparse.ArgumentParser(
        description="按目录把 Note Buddy 笔记转换成中文 MP3。合成需联网，原笔记只读。"
    )
    ap.add_argument("--root", type=local_path, help="笔记库根目录，默认自动查找 note-buddy")
    ap.add_argument("--out", type=local_path, help="音频目录，默认为笔记库根目录下的 audio/")
    ap.add_argument("--voice", default=VOICE, help=f"音色，默认 {VOICE}")
    ap.add_argument("--rate", default="+0%", help="相对语速，如 --rate=+10%% 或 --rate=-10%%")
    ap.add_argument("--math", choices=("speak", "skip"), default="speak", help="常用公式口语化，或跳过")
    ap.add_argument(
        "--only", action="append", default=[], help="仅转换相对目录、文件或通配符匹配项，可重复"
    )
    ap.add_argument("--chapters-only", action="store_true", help="仅转换 chapters 里的正文")
    ap.add_argument("--limit", type=int, help="最多处理前 N 篇匹配的笔记")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="离线列出要处理的文件和字数")
    mode.add_argument("--preview", action="store_true", help="离线打印清洗后的讲稿，不合成")
    mode.add_argument("--sample", action="store_true", help="仅合成首篇正文开头约 150 字，保存为 试听.mp3")
    ap.add_argument("--force", action="store_true", help="强制重做，允许覆盖输出目录内同名音频")
    a = ap.parse_args()
    if a.limit is not None and a.limit < 1:
        ap.error("--limit 至少为 1")
    if not re.fullmatch(r"[+-]\d+%", a.rate):
        ap.error("语速需要正负号和百分号，例如 --rate=+10%")
    if a.root is None:
        for folder in (Path(__file__).resolve().parent, Path.cwd()):
            if folder.name.lower() == "note-buddy" or (folder / "operating-system/output").is_dir():
                a.root = folder
                break
            if (folder / "note-buddy").is_dir():
                a.root = folder / "note-buddy"
                break
    if not a.root or not a.root.is_dir():
        ap.error("未找到 note-buddy，请把脚本放在仓库根目录，或用 --root 指定笔记库路径")
    a.root = a.root.resolve()
    if not a.root.name:
        ap.error("请指定笔记库，不能使用磁盘或文件系统根目录")
    a.out = (a.out or a.root / "audio").resolve()
    if a.root.is_relative_to(a.out):
        ap.error("请使用独立的音频目录，不能将输出设为笔记库根目录或其父目录")
    return a


async def run(args) -> int:
    root, out = args.root, args.out
    notes = discover(root, out)
    args.targets = plan_outputs(notes)
    files = [p for p in notes if selected(p, args)]
    if args.sample:
        args.preview_path = "试听.mp3"
        names = {p.as_posix().casefold() for p in args.targets.values()}
        while args.preview_path.casefold() in names:
            args.preview_path = "试听-" + args.preview_path
        files.sort(key=lambda p: "chapters" not in p.parts)
    files = files[:1] if args.sample else files[: args.limit]
    if not files:
        print(f"没有匹配的 Markdown 笔记，请检查 {root} 或 --only 条件。", file=sys.stderr)
        return 1
    print(f"笔记库  {root}\n输出到  {out}\n音色    {args.voice}  {args.rate}")
    offline = args.dry_run or args.preview
    if not offline:
        try:
            import edge_tts  # noqa: F401
        except ImportError as exc:
            prefix = "& " if os.name == "nt" else ""
            print(
                f'{exc}\n请在当前 Python 环境中安装依赖\n{prefix}"{sys.executable}" -m pip install -U edge-tts',
                file=sys.stderr,
            )
            return 2
        print("清洗后的朗读内容将发送给微软在线语音服务。按 Ctrl+C 停止，再次执行可继续。")
    done = reused = empty = chars = failures = failed_in_row = 0
    for n, rel in enumerate(files, 1):
        try:
            title, text = clean_note((root / rel).read_text("utf-8-sig"), args.math)
            if not text:
                empty += 1
                print(f"无可朗读内容  {rel}")
                continue
            chars += len(text)
            info = "仅试听开头" if args.sample else f"{len(text):,} 字符"
            print(f"[{n}/{len(files)}] {rel}  ·  {info}", flush=True)
            if offline:
                if args.preview:
                    print(text + "\n")
                continue
            result = await convert((rel, title, text), args, out)
            print("    " + result)
            done += result == "完成"
            reused += result == "跳过"
            if result == "完成":
                failed_in_row = 0
            if args.sample:
                print(f"试听文件  {out / args.preview_path}")
                break
        except (SpeechError, OSError, ValueError, RuntimeError) as exc:
            print(f"    失败  {rel}  {exc}", file=sys.stderr, flush=True)
            failures += 1
            if args.sample:
                break
            if isinstance(exc, SpeechError):
                failed_in_row += 1
                if failed_in_row >= 3:
                    print(
                        f"连续三篇合成失败，暂停请求。还有 {len(files) - n} 篇未处理，请检查网络和语音服务。",
                        file=sys.stderr,
                    )
                    break
    if offline:
        print(f"离线检查  {len(files)} 篇，{chars:,} 字符，空白 {empty}，失败 {failures}。未发送内容。")
    else:
        if not args.sample:
            playlist(out, notes, args.targets)
        print(f"完成 {done}，跳过 {reused}，空白 {empty}，失败 {failures}。")
        if failures:
            print("解决错误后重新执行同一条命令即可续跑。")
    return 1 if failures or not chars else 0


if __name__ == "__main__":
    # 终端和重定向文件都使用 UTF-8，避免 Windows 默认代码页丢失中文和数学符号。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(asyncio.run(run(parse_args())))
    except KeyboardInterrupt:
        print("\n已停止。已生成的音频和完整的分段会保留，再次运行即可继续。")
        sys.exit(130)
    except OSError as exc:
        sys.exit(f"文件操作失败，{exc}")
