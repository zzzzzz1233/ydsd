#!/usr/bin/env python3
"""把 osu!mania 的 .osz 谱面包 / 文件夹批量转换为游戏格式 (new-my_type)。

用法:
    python3 tools/convert_osz.py --osz-dir <含 .osz 的目录> --out-dir new-my_type
    python3 tools/convert_osz.py --origin-dir data/origin --out-dir new-my_type   # 与 osz 同时给也可以

每个曲目输出:
    <folder>/audio.ogg          统一转码为 ogg vorbis
    <folder>/bg.jpg             16:9 1280x720 基础背景
    <folder>/bg_fever.jpg       40 连击爆气背景 (提亮 + 加饱和 + 金光)
    <folder>/<难度>.json        游戏谱面 {metadata, timing_points, notes}
    manifest.json               曲库清单
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

LANES = 4
MAX_DIFFS = 5
BG_SIZE = (1280, 720)
AUDIO_BITRATE_Q = "3"  # libvorbis -q:a 3 ≈ 112kbps
IMG_EXT = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def sanitize(name: str, max_len: int = 80) -> str:
    name = name.replace("\r", " ").replace("\n", " ")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name)
    name = re.sub(r"\s+", " ", name).strip().strip(".")
    return name[:max_len].strip() or "Unknown"


def parse_osu(path: str):
    """解析单个 .osu 文件。返回 (metadata, timing_points, notes, events)。"""
    meta = {
        "title": "", "title_unicode": "", "artist": "", "artist_unicode": "",
        "creator": "", "version": "", "audio": "", "preview_time": 0.0,
        "beatmap_id": 0, "beatmap_set_id": 0,
        "hp": 0.0, "od": 0.0, "cs": 4.0, "mode": 0,
    }
    timing_points = []
    notes = []
    bg_files = []
    section = ""
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("//"):
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1]
                continue
            if section == "General":
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                v = v.strip()
                if k == "AudioFilename": meta["audio"] = v
                elif k == "PreviewTime":
                    try: meta["preview_time"] = round(int(v) / 1000.0, 3)
                    except ValueError: pass
                elif k == "Mode":
                    try: meta["mode"] = int(float(v))
                    except ValueError: pass
                continue
            if section == "Metadata":
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                v = v.strip()
                if k == "Title": meta["title"] = v
                elif k == "TitleUnicode": meta["title_unicode"] = v
                elif k == "Artist": meta["artist"] = v
                elif k == "ArtistUnicode": meta["artist_unicode"] = v
                elif k == "Creator": meta["creator"] = v
                elif k == "Version": meta["version"] = v
                elif k == "AudioFilename": meta["audio"] = v
                elif k == "PreviewTime":
                    try: meta["preview_time"] = round(int(v) / 1000.0, 3)
                    except ValueError: pass
                elif k == "BeatmapID":
                    try: meta["beatmap_id"] = int(v)
                    except ValueError: pass
                elif k == "BeatmapSetID":
                    try: meta["beatmap_set_id"] = int(v)
                    except ValueError: pass
            elif section == "Difficulty":
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                try:
                    if k == "HPDrainRate": meta["hp"] = float(v)
                    elif k == "OverallDifficulty": meta["od"] = float(v)
                    elif k == "CircleSize": meta["cs"] = float(v)
                    elif k == "Mode": meta["mode"] = int(float(v))
                except ValueError:
                    pass
            elif section == "Events":
                # 0,0,"bg.jpg",0,0   或 0,0,"bg.png",0,0
                m = re.match(r'^0\s*,\s*0\s*,\s*"([^"]+)"', line)
                if m:
                    name = m.group(1)
                    if name.lower().endswith(IMG_EXT):
                        bg_files.append(name)
            elif section == "TimingPoints":
                parts = line.split(",")
                if len(parts) >= 7 and parts[6].strip() == "1":
                    try:
                        t = round(int(float(parts[0])) / 1000.0, 3)
                        beat = float(parts[1])
                        if beat > 0:
                            timing_points.append({"time": t, "bpm": round(60000.0 / beat, 2)})
                    except ValueError:
                        pass
            elif section == "HitObjects":
                parts = line.split(",")
                if len(parts) < 5:
                    continue
                try:
                    x = int(float(parts[0]))
                    t_ms = int(float(parts[2]))
                    typ = int(parts[3])
                except ValueError:
                    continue
                # 4K: x 0..512 -> 4 列
                lane = max(0, min(LANES - 1, int(x * LANES / 512)))
                t = round(t_ms / 1000.0, 3)
                is_hold = (typ & 128) != 0
                if is_hold:
                    end_ms = t_ms
                    if len(parts) >= 6:
                        head = parts[5].split(":")[0].strip()
                        try:
                            end_ms = int(float(head))
                        except ValueError:
                            if len(parts) >= 7:
                                try: end_ms = int(float(parts[6]))
                                except ValueError: pass
                    end_t = round(end_ms / 1000.0, 3)
                    notes.append({"time": t, "lane": lane, "type": "hold", "end_time": max(t, end_t)})
                else:
                    notes.append({"time": t, "lane": lane, "type": "tap", "end_time": t})
    timing_points.sort(key=lambda p: p["time"])
    notes.sort(key=lambda n: (n["time"], n["lane"]))
    return meta, timing_points, notes, bg_files


def crop_16x9(img: Image.Image, size=BG_SIZE) -> Image.Image:
    img = img.convert("RGB")
    w, h = img.size
    target_ratio = size[0] / size[1]
    ratio = w / h
    if ratio > target_ratio:
        nw = int(h * target_ratio)
        left = (w - nw) // 2
        img = img.crop((left, 0, left + nw, h))
    elif ratio < target_ratio:
        nh = int(w / target_ratio)
        top = (h - nh) // 2
        img = img.crop((0, top, w, top + nh))
    return img.resize(size, Image.LANCZOS)


def make_fever(img: Image.Image) -> Image.Image:
    """由基础背景派生爆气版: 提亮 + 加饱和 + 对比 + 金黄/品红霓虹光晕 + 暗角。"""
    w, h = img.size
    out = ImageEnhance.Brightness(img).enhance(1.22)
    out = ImageEnhance.Color(out).enhance(1.65)
    out = ImageEnhance.Contrast(out).enhance(1.15)
    out = out.convert("RGBA")

    # 叠加径向日冕光晕 (顶部中央金黄 + 底部两角品红/青)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = glow.load()
    cx, cy = w * 0.5, h * 0.38
    max_d = (w * w + h * h) ** 0.5
    step = 4  # 4px 采样后放大，保证速度
    small_w, small_h = w // step, h // step
    small = Image.new("RGBA", (small_w, small_h))
    sp = small.load()
    for y in range(small_h):
        dy = y * step - cy
        for x in range(small_w):
            dx = x * step - cx
            d = (dx * dx + dy * dy) ** 0.5 / max_d
            a = max(0.0, 1.0 - d * 1.55)
            a = a * a
            # 金 -> 橙红 -> 品红
            r = 255
            g = int(210 - 70 * min(1.0, d * 2.2))
            b = int(60 + 150 * min(1.0, d * 2.6))
            sp[x, y] = (r, g, b, int(150 * a))
    glow = small.resize((w, h), Image.BICUBIC)
    out = Image.alpha_composite(out, glow)

    # 上下渐变条纹光
    stripes = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripes)
    for i in range(0, h, 6):
        a = int(26 * (1 - i / h))
        sd.line([(0, i), (w, i)], fill=(255, 220, 120, a))
    out = Image.alpha_composite(out, stripes)

    # 暗角
    vig = Image.new("L", (small_w, small_h), 0)
    vp = vig.load()
    for y in range(small_h):
        for x in range(small_w):
            dx = (x * step - w * 0.5) / (w * 0.5)
            dy = (y * step - h * 0.5) / (h * 0.5)
            d = (dx * dx + dy * dy) ** 0.5
            vp[x, y] = int(max(0.0, min(1.0, (d - 0.55) * 1.4)) * 150)
    vig = vig.resize((w, h), Image.BICUBIC)
    dark = Image.new("RGBA", (w, h), (8, 6, 24, 255))
    dark.putalpha(vig)
    out = Image.alpha_composite(out, dark)
    return out.convert("RGB")


def placeholder_bg(title: str, artist: str) -> Image.Image:
    w, h = BG_SIZE
    img = Image.new("RGB", (w, h), (8, 10, 22))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(10 + 30 * t), int(12 + 18 * t), int(34 + 60 * t)))
    for i in range(0, w + h, 90):
        d.line([(i, 0), (i - h, h)], fill=(30, 60, 110))
    font = load_font(74)
    small = load_font(36)
    d.text((w // 2, h // 2 - 30), title[:26], font=font, fill=(235, 245, 255), anchor="mm")
    d.text((w // 2, h // 2 + 46), artist[:36], font=small, fill=(140, 190, 230), anchor="mm")
    return img


def load_font(size: int):
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_image_from_dir(path: str):
    try:
        with Image.open(path) as im:
            im.load()
            return im.convert("RGB")
    except Exception:
        return None


def pick_background(work_dir: str, bg_files: list):
    """按 Events 声明的顺序找, 找不到再在根目录里找一个像背景的图片。"""
    for name in bg_files:
        cand = os.path.join(work_dir, name.replace("\\", "/"))
        if os.path.isfile(cand):
            im = load_image_from_dir(cand)
            if im is not None and im.size[0] >= 64 and im.size[1] >= 64:
                return im
    # 文件名包含 bg / background / jacket / cover 的根目录图片
    best = None
    for root, dirs, files in os.walk(work_dir):
        # 跳过音效/皮肤子目录
        rel = os.path.relpath(root, work_dir)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        if depth > 1:
            dirs[:] = []
            continue
        for fn in sorted(files):
            low = fn.lower()
            if not low.endswith(IMG_EXT):
                continue
            p = os.path.join(root, fn)
            try:
                if os.path.getsize(p) < 5000:
                    continue
            except OSError:
                continue
            score = 0
            if "bg" in low or "back" in low:
                score += 3
            if "cover" in low or "jacket" in low or "banner" in low:
                score += 2
            if depth == 0:
                score += 1
            if best is None or score > best[0]:
                best = (score, p)
    if best is not None:
        return load_image_from_dir(best[1])
    return None


def find_file_ci(work_dir: str, name: str):
    name = name.strip().replace("\\", "/")
    p = os.path.join(work_dir, name)
    if os.path.isfile(p):
        return p
    # 大小写不敏感 + 递归查找同名文件
    target = os.path.basename(name).lower()
    for root, _dirs, files in os.walk(work_dir):
        for fn in files:
            if fn.lower() == target:
                return os.path.join(root, fn)
    return None


def convert_audio(src: str, dst: str) -> bool:
    """转成 44.1kHz ogg vorbis。"""
    if not src or not os.path.isfile(src):
        return False
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-map", "0:a:0",
           "-ac", "2", "-ar", "44100", "-c:a", "libvorbis", "-q:a", AUDIO_BITRATE_Q, dst]
    try:
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=300)
        if r.returncode == 0 and os.path.exists(dst) and os.path.getsize(dst) > 1000:
            return True
    except Exception as e:
        print("    ffmpeg error:", e)
    return False


def audio_duration(path: str) -> float:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nw=1:nk=1", path], capture_output=True, text=True, timeout=30)
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def stars_from_od(od: float, notes_count: int, duration: float) -> int:
    density = notes_count / max(duration, 1.0)
    score = od + min(2.0, density * 0.18)
    if score < 5.5:
        return 1
    if score < 7.0:
        return 2
    if score < 8.2:
        return 3
    if score < 9.4:
        return 4
    return 5


def set_id_from_name(name: str) -> str:
    m = re.match(r"^(\d+)", os.path.basename(name))
    return m.group(1) if m else "0"


def process_work_dir(work_dir: str, out_dir: str, fallback_id: str, fallback_title: str = "", folder_hint: str = ""):
    """处理一个解压后的曲目目录，返回 manifest 条目或 None。"""
    osu_files = []
    for root, _dirs, files in os.walk(work_dir):
        for fn in files:
            if fn.lower().endswith(".osu"):
                osu_files.append(os.path.join(root, fn))
    osu_files.sort()
    if not osu_files:
        return None

    parsed = []
    for p in osu_files:
        try:
            meta, tps, notes, bg_files = parse_osu(p)
        except Exception as e:
            print("    parse fail", os.path.basename(p), e)
            continue
        # 只接受 4K mania (Mode 3, CS≈4)；其他键型无法在 4 轨游玩
        if meta["mode"] != 3:
            continue
        if abs(float(meta["cs"]) - float(LANES)) > 0.35:
            continue
        if not notes:
            continue
        parsed.append((p, meta, tps, notes, bg_files))
    if not parsed:
        return None

    # 元信息取第一个有效谱面
    base_meta = parsed[0][1]
    set_id = str(base_meta.get("beatmap_set_id") or 0)
    if set_id in ("0", ""):
        set_id = fallback_id
    title = (base_meta["title_unicode"] or base_meta["title"] or fallback_title or "Unknown").strip()
    artist = (base_meta["artist_unicode"] or base_meta["artist"] or "Unknown").strip()
    folder = sanitize(f"{set_id} {artist} - {title}", 90)
    if folder_hint:
        folder = sanitize(folder_hint, 90)

    song_out = os.path.join(out_dir, folder)
    os.makedirs(song_out, exist_ok=True)

    # ---------- 音频 ----------
    audio_out = os.path.join(song_out, "audio.ogg")
    audio_ok = False
    for _p, meta, _tps, _notes, _bg in parsed:
        src = find_file_ci(work_dir, meta["audio"]) if meta["audio"] else None
        if src:
            if convert_audio(src, audio_out):
                audio_ok = True
                break
    if not audio_ok:
        print("    ! 音频转换失败，跳过", folder)
        return None
    duration = audio_duration(audio_out)

    # ---------- 背景 ----------
    bg = None
    all_bg_names = []
    for _p, _meta, _tps, _notes, bgs in parsed:
        for b in bgs:
            if b not in all_bg_names:
                all_bg_names.append(b)
    bg = pick_background(work_dir, all_bg_names)
    if bg is None:
        bg = placeholder_bg(title, artist)
    bg = crop_16x9(bg)
    bg.save(os.path.join(song_out, "bg.jpg"), quality=88, optimize=True)
    make_fever(bg).save(os.path.join(song_out, "bg_fever.jpg"), quality=86, optimize=True)

    # ---------- 谱面：按难度从易到难排序，最多保留 5 个 ----------
    def _difficulty_key(item):
        _p, m, _tps, ns, _bg = item
        last = max(float(n["end_time"]) for n in ns)
        dur = max(duration if duration > 0 else last, 1.0)
        density = len(ns) / dur
        return (round(float(m["od"]) + min(2.2, density * 0.16), 3), len(ns))

    parsed.sort(key=_difficulty_key)
    parsed = parsed[:MAX_DIFFS]

    diffs = []
    used_names = set()
    for p, meta, tps, notes, _bg in parsed:
        ver = meta["version"] or os.path.splitext(os.path.basename(p))[0]
        name = sanitize(ver, 48)
        if name in used_names and meta["creator"]:
            name = sanitize(f"{ver} ({meta['creator']})", 48)
        base_name = name
        k = 2
        while name in used_names:
            name = f"{base_name} {k}"
            k += 1
        used_names.add(name)
        last_end = max(float(n["end_time"]) for n in notes)
        chart_duration = max(last_end, duration if duration > 0 else last_end, 1.0)
        chart_meta = {
            "title": meta["title"], "title_unicode": meta["title_unicode"],
            "artist": meta["artist"], "artist_unicode": meta["artist_unicode"],
            "creator": meta["creator"], "version": name,
            "audio": "audio.ogg", "preview_time": meta["preview_time"],
            "beatmap_id": meta["beatmap_id"], "beatmap_set_id": meta["beatmap_set_id"],
            "hp": meta["hp"], "od": meta["od"], "cs": meta["cs"],
        }
        chart = {"metadata": chart_meta, "timing_points": tps, "notes": notes}
        with open(os.path.join(song_out, f"{name}.json"), "w", encoding="utf-8") as jf:
            json.dump(chart, jf, ensure_ascii=False, separators=(",", ":"))
        diffs.append({
            "name": name,
            "stars": stars_from_od(meta["od"], len(notes), chart_duration),
            "notes_count": len(notes),
            "od": round(meta["od"], 1),
            "duration": round(chart_duration, 1),
        })
    diffs.sort(key=lambda d: (d["stars"], d["notes_count"], d["name"]))
    print(f"    {folder}: {len(diffs)} diffs, audio {duration:.0f}s")
    return {
        "folder": folder,
        "title": title,
        "artist": artist,
        "audio": "audio.ogg",
        "bg": "bg.jpg",
        "bg_fever": "bg_fever.jpg",
        "duration": round(duration, 1),
        "difficulties": diffs,
    }


def process_osz(osz_path: str, out_dir: str):
    stem = os.path.splitext(os.path.basename(osz_path))[0]
    sid = set_id_from_name(stem)
    tmp = tempfile.mkdtemp(prefix="osz_")
    try:
        try:
            with zipfile.ZipFile(osz_path) as zf:
                zf.extractall(tmp)
        except Exception as e:
            print("  ! unzip fail", stem, e)
            return None
        return process_work_dir(tmp, out_dir, sid, folder_hint=stem)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--osz-dir", default="")
    ap.add_argument("--origin-dir", default="")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    entries = {}      # set_id -> entry（同一曲目只保留一份，osz 优先于 origin）
    priorities = {}
    failed = []

    if args.origin_dir and os.path.isdir(args.origin_dir):
        print("== origin folders ==")
        for fn in sorted(os.listdir(args.origin_dir)):
            p = os.path.join(args.origin_dir, fn)
            if not os.path.isdir(p):
                continue
            sid = set_id_from_name(fn)
            # origin 文件夹名本身就是最终 folder 名
            e = process_work_dir(p, args.out_dir, sid, folder_hint=sanitize(fn, 90))
            if e:
                entries[sid] = e
                priorities[sid] = 1
            else:
                failed.append(fn)

    if args.osz_dir and os.path.isdir(args.osz_dir):
        print("== osz files ==")
        files = sorted(f for f in os.listdir(args.osz_dir) if f.lower().endswith(".osz"))
        for i, fn in enumerate(files, 1):
            print(f"[{i}/{len(files)}] {fn}")
            sid = set_id_from_name(fn)
            if priorities.get(sid, 0) >= 2:
                print("    (duplicate set id, skip)", sid)
                continue
            e = process_osz(os.path.join(args.osz_dir, fn), args.out_dir)
            if e:
                entries[sid] = e
                priorities[sid] = 2
            else:
                failed.append(fn)

    # 清理旧版本残留（同 set id 但 folder 名不同的重复目录）
    valid_folders = {e["folder"] for e in entries.values()}
    for d in os.listdir(args.out_dir):
        full = os.path.join(args.out_dir, d)
        if os.path.isdir(full) and d not in valid_folders:
            print("  remove stale folder:", d)
            shutil.rmtree(full, ignore_errors=True)

    manifest = sorted(entries.values(), key=lambda s: s["title"].lower())
    with open(os.path.join(args.out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    total_charts = sum(len(s["difficulties"]) for s in manifest)
    print(f"\nDONE: {len(manifest)} songs, {total_charts} charts, failed {len(failed)}: {failed}")


if __name__ == "__main__":
    main()