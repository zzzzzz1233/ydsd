#!/usr/bin/env python3
"""生成《乐动时代 4K》全部程序化美术素材。
输出:
  assets/notes/note_0..3.png, note_fever.png
  assets/pads/pad_idle.png, pad_press.png
  assets/fx/flame_0..3.png, glow.png
  assets/ui/top_ring.png, home_bg.png, logo.png, judge_line.png
  assets/pets/cat.png, cat_blink.png, rabbit.png, rabbit_blink.png
  icon.png, icon_192.png
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "assets")
CJK_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
CJK_BLACK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"

LANE_COLORS = [(255, 77, 109), (255, 194, 75), (63, 224, 208), (111, 155, 255)]
FEVER_COLOR = (255, 196, 64)
OUTLINE = (22, 26, 46, 255)


def ensure(path):
    os.makedirs(path, exist_ok=True)


def font(size, black=False):
    for p in ([CJK_BLACK, CJK_BOLD] if black else [CJK_BOLD]):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


def radial_rgba(size, radius, color, power=2.0, max_alpha=255):
    """白色/彩色径向渐变 (圆形)，返回 RGBA。"""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2.0, h / 2.0
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
    a = np.clip(1.0 - d, 0.0, 1.0) ** power * max_alpha
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., 0] = color[0]
    out[..., 1] = color[1]
    out[..., 2] = color[2]
    out[..., 3] = a.astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def circle_grad(size, r, c_top, c_bottom, cx=None, cy=None):
    """带垂直线性渐变的圆。"""
    w, h = size
    cx = w / 2.0 if cx is None else cx
    cy = h / 2.0 if cy is None else cy
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    t = np.clip((yy - (cy - r)) / (2 * r), 0, 1)
    rgb = np.zeros((h, w, 4), dtype=np.uint8)
    for i in range(3):
        rgb[..., i] = (c_top[i] + (c_bottom[i] - c_top[i]) * t).astype(np.uint8)
    rgb[..., 3] = np.clip(r + 1.0 - d, 0, 1).astype(np.uint8) * 255
    return Image.fromarray(rgb, "RGBA")


# ------------------------------------------------------------------ notes
def make_note(inner_color, glow_color, fever=False, path=""):
    S = 2
    N = 512 * S
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    c = N / 2.0
    # outer glow
    glow = radial_rgba((N, N), N * 0.5, glow_color, power=2.2, max_alpha=230 if fever else 170)
    img = Image.alpha_composite(img, glow)

    d = ImageDraw.Draw(img)
    R = int(N * 0.40)
    # vinyl body
    body = circle_grad((N, N), R, (46, 50, 66), (8, 9, 16))
    img.alpha_composite(body)
    d = ImageDraw.Draw(img)
    # grooves
    for k in range(1, 9):
        rr = int(R * (0.60 + 0.045 * k))
        col = (255, 255, 255, 26) if k % 2 == 1 else (0, 0, 0, 70)
        d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=col, width=int(3 * S))
    # outer colored rim
    d.ellipse([c - R, c - R, c + R, c + R], outline=(*inner_color, 235), width=int(7 * S))
    # specular arc
    d.arc([c - R * 0.86, c - R * 0.86, c + R * 0.86, c + R * 0.86], 200, 250,
          fill=(255, 255, 255, 120), width=int(10 * S))
    # label
    LR = int(R * 0.50)
    label = circle_grad((N, N), LR, tuple(min(255, int(v * 1.25 + 25)) for v in inner_color),
                        tuple(int(v * 0.62) for v in inner_color))
    img.alpha_composite(label)
    d = ImageDraw.Draw(img)
    d.ellipse([c - LR, c - LR, c + LR, c + LR], outline=(255, 255, 255, 130), width=int(4 * S))
    # star sparkle on label
    if fever:
        pts = []
        for i in range(8):
            ang = math.pi / 4 * i - math.pi / 2
            rr = LR * (0.62 if i % 2 == 0 else 0.26)
            pts.append((c + math.cos(ang) * rr, c + math.sin(ang) * rr))
        d.polygon(pts, fill=(255, 252, 235, 240))
    # spindle hole
    hr = int(R * 0.13)
    d.ellipse([c - hr, c - hr, c + hr, c + hr], fill=(14, 16, 26, 255))
    d.ellipse([c - hr, c - hr, c + hr, c + hr], outline=(255, 255, 255, 130), width=int(3 * S))
    # rim glow line
    img = img.resize((512, 512), Image.LANCZOS)
    ensure(os.path.dirname(path))
    img.save(path)


def make_notes():
    out = os.path.join(A, "notes")
    ensure(out)
    for i, col in enumerate(LANE_COLORS):
        make_note(col, col, False, os.path.join(out, f"note_{i}.png"))
    make_note(FEVER_COLOR, (255, 140, 40), True, os.path.join(out, "note_fever.png"))


# ------------------------------------------------------------------ pads
def make_pad(pressed: bool, path: str):
    S = 2
    N = 512 * S
    c = N / 2.0
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    if pressed:
        img = Image.alpha_composite(img, radial_rgba((N, N), N * 0.5, (90, 220, 255), 2.0, 230))
    else:
        img = Image.alpha_composite(img, radial_rgba((N, N), N * 0.5, (120, 160, 230), 2.4, 90))
    d = ImageDraw.Draw(img)
    R = int(N * (0.395 if pressed else 0.395))
    # soft shadow bottom
    d.ellipse([c - R * 0.98, c - R * 0.94, c + R * 0.98, c + R * 1.04], fill=(0, 0, 0, 90))
    # white disc
    top = (255, 255, 255) if pressed else (250, 251, 255)
    bot = (214, 226, 244) if pressed else (196, 204, 220)
    img.alpha_composite(circle_grad((N, N), R, top, bot))
    d = ImageDraw.Draw(img)
    d.ellipse([c - R, c - R, c + R, c + R], outline=(120, 132, 150, 255) if not pressed else (80, 210, 255, 255),
              width=int((7 if pressed else 5) * S))
    # inner bevel
    r2 = int(R * 0.86)
    d.ellipse([c - r2, c - r2, c + r2, c + r2], outline=(255, 255, 255, 160), width=int(3 * S))
    # black ring
    rr_out = int(R * 0.70)
    rr_in = int(R * 0.55)
    ring_col = (16, 18, 26, 255)
    d.ellipse([c - rr_out, c - rr_out, c + rr_out, c + rr_out], fill=ring_col)
    if pressed:
        d.ellipse([c - rr_out, c - rr_out, c + rr_out, c + rr_out], outline=(90, 225, 255, 255), width=int(6 * S))
    # inner white ring highlight
    d.ellipse([c - int(rr_out * 0.97), c - int(rr_out * 0.97), c + int(rr_out * 0.97), c + int(rr_out * 0.97)],
              outline=(255, 255, 255, 48), width=int(3 * S))
    # dark hole
    hole = circle_grad((N, N), rr_in, (44, 50, 66) if not pressed else (22, 40, 60), (4, 5, 10))
    img.alpha_composite(hole)
    d = ImageDraw.Draw(img)
    if pressed:
        d.ellipse([c - rr_in, c - rr_in, c + rr_in, c + rr_in], outline=(120, 235, 255, 235), width=int(5 * S))
    # big specular highlight
    d.arc([c - R * 0.90, c - R * 0.90, c + R * 0.90, c + R * 0.90], 205, 250,
          fill=(255, 255, 255, 190), width=int(9 * S))
    img = img.resize((512, 512), Image.LANCZOS)
    img.save(path)


def make_pads():
    out = os.path.join(A, "pads")
    ensure(out)
    make_pad(False, os.path.join(out, "pad_idle.png"))
    make_pad(True, os.path.join(out, "pad_press.png"))


# ------------------------------------------------------------------ flame
def make_flame_frames():
    out = os.path.join(A, "fx")
    ensure(out)
    W, H = 256, 384
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2.0) / (W / 2.0)
    ny = 1.0 - yy / (H - 1)  # 0 底部 -> 1 顶部
    rng = random.Random(7)
    for f in range(4):
        phase = f * 1.35
        height = [0.62, 0.86, 1.0, 0.78][f]
        width = [0.78, 0.92, 1.0, 0.86][f]
        # 顶部抖动中心线
        cx = 0.10 * np.sin(ny * 7.0 + phase) * ny + 0.05 * np.sin(ny * 15.0 + phase * 2.3) * ny
        # 宽度轮廓: 底部宽, 顶部收尖
        prof = np.clip(1.0 - ny / max(height, 0.01), 0.0, 1.0) ** 0.72
        prof = prof * (0.72 + 0.28 * np.sin(ny * 11.0 + phase * 1.7))
        prof = prof * width * 0.80
        dx = np.abs(nx - cx) / np.maximum(prof, 1e-3)
        body = np.clip(1.0 - dx, 0.0, 1.0)
        # 内部温度场
        core = np.clip(1.0 - dx * 1.55, 0.0, 1.0) * np.clip(1.0 - ny / (height * 0.92), 0.0, 1.0)
        turb = 0.08 * np.sin(nx * 9.0 + ny * 21.0 + phase * 2.0) * np.sin(ny * 33.0 - phase)
        v = np.clip(body + core * 0.55 + turb * body, 0.0, 1.0)
        # 颜色映射: 深红 -> 橙 -> 黄 -> 白
        r = np.clip(v * 2.1, 0, 1)
        g = np.clip((v - 0.28) * 1.75, 0, 1)
        b = np.clip((v - 0.72) * 2.1, 0, 1)
        alpha = np.clip((v - 0.04) * 3.2, 0.0, 1.0)
        # 底部淡出一点边缘
        alpha *= np.clip(1.0 - (1.0 - ny) * 1.6, 0.0, 1.0) ** 0.6 if f == 3 else 1.0
        arr = np.zeros((H, W, 4), dtype=np.uint8)
        arr[..., 0] = (r * 255).astype(np.uint8)
        arr[..., 1] = (g * 255).astype(np.uint8)
        arr[..., 2] = (b * 255).astype(np.uint8)
        arr[..., 3] = (alpha * 235).astype(np.uint8)
        im = Image.fromarray(arr, "RGBA")
        if f >= 2:
            d = ImageDraw.Draw(im)
            for _ in range(12 if f == 2 else 20):
                ex = rng.uniform(W * 0.18, W * 0.82)
                ey = rng.uniform(H * 0.05, H * 0.55)
                er = rng.uniform(1.5, 4.5)
                d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(255, rng.randint(150, 230), 60, 220))
        # 轻微发光
        glow = im.filter(ImageFilter.GaussianBlur(6))
        glow.putalpha(glow.getchannel("A").point(lambda a: int(a * 0.55)))
        im = Image.alpha_composite(glow, im)
        im.save(os.path.join(out, f"flame_{f}.png"))


def make_glow_and_ring():
    out = os.path.join(A, "fx")
    ensure(out)
    ensure(os.path.join(A, "ui"))
    radial_rgba((256, 256), 128, (255, 255, 255), 2.2, 255).save(os.path.join(out, "glow.png"))

    # 顶部唱片环: 椭圆光环 + 内凹暗盘
    W, H = 1024, 320
    S = 2
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = W * S / 2, H * S * 0.58
    rx, ry = W * S * 0.34, H * S * 0.46
    # 外发光环
    glow = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i, a in [(26, 26), (16, 46), (8, 90)]:
        gd.ellipse([cx - rx - i, cy - ry - i, cx + rx + i, cy + ry + i], outline=(80, 190, 255, a), width=int(10 * S))
    glow = glow.filter(ImageFilter.GaussianBlur(14 * S))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(4, 7, 16, 235))
    for k in range(1, 5):
        f = 1.0 - k * 0.13
        d.ellipse([cx - rx * f, cy - ry * f, cx + rx * f, cy + ry * f], outline=(120, 190, 255, 40 + 12 * (4 - k)), width=int(3 * S))
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=(150, 230, 255, 240), width=int(7 * S))
    d.ellipse([cx - rx * 0.92, cy - ry * 0.90, cx + rx * 0.92, cy + ry * 0.90], outline=(255, 255, 255, 110), width=int(3 * S))
    img = img.resize((W, H), Image.LANCZOS)
    img.save(os.path.join(A, "ui", "top_ring.png"))


# ------------------------------------------------------------------ home bg
def make_home_bg():
    out = os.path.join(A, "ui")
    ensure(out)
    W, H = 1280, 720
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # 深蓝渐变
    t = yy / H
    r = 5 + 10 * t
    g = 8 + 16 * t
    b = 22 + 44 * t
    arr = np.stack([r, g, b, np.full_like(r, 255)], axis=-1).astype(np.uint8)
    img = Image.fromarray(arr, "RGBA")
    # 右侧大唱片
    disc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(disc)
    cx, cy, R = 900, 330, 290
    for i, a in [(30, 20), (18, 36), (8, 70)]:
        d.ellipse([cx - R - i, cy - R - i, cx + R + i, cy + R + i], outline=(60, 170, 255, a), width=8)
    disc = disc.filter(ImageFilter.GaussianBlur(10))
    img = Image.alpha_composite(img, disc)
    d = ImageDraw.Draw(img)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(9, 11, 20, 255))
    for k in range(1, 14):
        rr = R * (0.38 + 0.045 * k)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(90, 130, 190, 24 if k % 2 else 48), width=2)
    d.arc([cx - R * 0.9, cy - R * 0.9, cx + R * 0.9, cy + R * 0.9], 200, 255, fill=(140, 220, 255, 150), width=10)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(90, 210, 255, 220), width=5)
    # 中心标签
    lr = int(R * 0.34)
    d.ellipse([cx - lr, cy - lr, cx + lr, cy + lr], fill=(230, 60, 120, 255))
    d.ellipse([cx - lr, cy - lr, cx + lr, cy + lr], outline=(255, 190, 220, 200), width=4)
    d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=(10, 12, 20, 255), outline=(255, 255, 255, 160), width=3)
    # 底部均衡器条
    rnd = random.Random(42)
    for i in range(0, W, 28):
        bh = rnd.randint(18, 120)
        d.rectangle([i, H - bh, i + 14, H], fill=(50, 180, 255, 26))
    # 左侧暗角便于放文字
    grad = np.zeros((H, W), dtype=np.float32)
    gx = np.linspace(0, 1, W)[None, :]
    grad = np.clip(1.0 - gx * 1.5, 0, 1) * 130
    dark = np.zeros((H, W, 4), dtype=np.uint8)
    dark[..., 3] = grad.astype(np.uint8)
    img = Image.alpha_composite(img, Image.fromarray(dark, "RGBA"))
    img.convert("RGB").save(os.path.join(out, "home_bg.jpg"), quality=90)


def make_logo_icon():
    out = os.path.join(A, "ui")
    ensure(out)
    # 标题 Logo
    W, H = 900, 280
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f1 = font(128, True)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.text((40, 12), "乐动时代", font=f1, fill=(60, 190, 255, 255), stroke_width=6, stroke_fill=(60, 190, 255, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(12))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    # 渐变填充文字
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text((40, 12), "乐动时代", font=f1, fill=255, stroke_width=3, stroke_fill=255)
    grad = np.zeros((H, W, 4), dtype=np.uint8)
    for y in range(H):
        cc = (255, 255, 255) if y < 110 else (120, 220, 255)
        grad[y, :, 0] = int(255 - 110 * min(1, y / 170))
        grad[y, :, 1] = int(255 - 45 * min(1, y / 170))
        grad[y, :, 2] = 255
        grad[y, :, 3] = 255
    grad_img = Image.fromarray(grad, "RGBA")
    img.paste(grad_img, (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.text((52, 162), "4K  RHYTHM  ·  LIVE", font=font(40, True), fill=(255, 200, 80, 255))
    d.rectangle([50, 216, 500, 220], fill=(255, 200, 80, 200))
    img.save(os.path.join(out, "logo.png"))

    # 应用图标
    for sz, name in [(512, "icon.png"), (192, "icon_192.png")]:
        S = 4
        N = sz * S
        im = Image.new("RGBA", (N, N), (0, 0, 0, 255))
        d = ImageDraw.Draw(im)
        # 圆角底
        rad = int(N * 0.20)
        d.rounded_rectangle([0, 0, N - 1, N - 1], radius=rad, fill=(10, 14, 32, 255))
        # 背景光
        glow = radial_rgba((N, N), N * 0.52, (40, 140, 255), 2.0, 170)
        im = Image.alpha_composite(im, glow)
        d = ImageDraw.Draw(im)
        c = N / 2
        R = N * 0.34
        # 四色轨道条
        for i, col in enumerate(LANE_COLORS):
            x0 = N * (0.20 + 0.15 * i)
            d.rounded_rectangle([x0, N * 0.66, x0 + N * 0.11, N * 0.88], radius=int(N * 0.02), fill=(*col, 255))
        # 唱片
        d.ellipse([c - R, c - R, c + R, c + R], fill=(12, 15, 26, 255), outline=(90, 210, 255, 255), width=int(12 * S))
        for k in range(1, 5):
            rr = R * (0.50 + 0.1 * k)
            d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=(110, 150, 210, 60), width=int(4 * S))
        lr = R * 0.42
        d.ellipse([c - lr, c - lr, c + lr, c + lr], fill=(240, 66, 120, 255))
        hr = R * 0.14
        d.ellipse([c - hr, c - hr, c + hr, c + hr], fill=(12, 15, 26, 255), outline=(255, 255, 255, 200), width=int(4 * S))
        im.resize((sz, sz), Image.LANCZOS).save(os.path.join(ROOT, name))


# ------------------------------------------------------------------ pets
def draw_pet_cat(blink: bool, path: str):
    S = 2
    W, H = 480 * S, 560 * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lw = 6 * S
    # 尾巴 (右侧卷起)
    d.arc([300 * S, 330 * S, 470 * S, 520 * S], 280, 80, fill=OUTLINE, width=30 * S)
    d.arc([300 * S, 330 * S, 470 * S, 520 * S], 280, 80, fill=(250, 250, 255, 255), width=18 * S)
    # 身体
    d.ellipse([120 * S, 260 * S, 360 * S, 520 * S], fill=(250, 251, 255, 255), outline=OUTLINE, width=lw)
    # 肚子阴影
    d.ellipse([165 * S, 350 * S, 315 * S, 510 * S], fill=(228, 234, 250, 255))
    # 前爪
    for px in (160, 255):
        d.rounded_rectangle([px * S, 455 * S, (px + 82) * S, 520 * S], radius=40 * S,
                            fill=(250, 251, 255, 255), outline=OUTLINE, width=lw)
        d.line([(px + 28) * S, 490 * S, (px + 28) * S, 512 * S], fill=(190, 200, 225, 255), width=4 * S)
        d.line([(px + 52) * S, 490 * S, (px + 52) * S, 512 * S], fill=(190, 200, 225, 255), width=4 * S)
    # 耳朵
    d.polygon([(105 * S, 165 * S), (128 * S, 48 * S), (215 * S, 118 * S)], fill=(250, 251, 255, 255))
    d.polygon([(105 * S, 165 * S), (128 * S, 48 * S), (215 * S, 118 * S)], outline=OUTLINE, width=lw)
    d.polygon([(375 * S, 165 * S), (352 * S, 48 * S), (265 * S, 118 * S)], fill=(250, 251, 255, 255))
    d.polygon([(375 * S, 165 * S), (352 * S, 48 * S), (265 * S, 118 * S)], outline=OUTLINE, width=lw)
    d.polygon([(135 * S, 132 * S), (145 * S, 82 * S), (188 * S, 118 * S)], fill=(255, 176, 196, 255))
    d.polygon([(345 * S, 132 * S), (335 * S, 82 * S), (292 * S, 118 * S)], fill=(255, 176, 196, 255))
    # 头
    d.ellipse([78 * S, 100 * S, 402 * S, 348 * S], fill=(250, 251, 255, 255), outline=OUTLINE, width=lw)
    # 眼睛
    if not blink:
        for ex in (178, 302):
            d.ellipse([(ex - 30) * S, 196 * S, (ex + 30) * S, 252 * S], fill=(30, 34, 58, 255))
            d.ellipse([(ex - 14) * S, 204 * S, (ex + 8) * S, 228 * S], fill=(255, 255, 255, 255))
            d.ellipse([(ex + 8) * S, 232 * S, (ex + 20) * S, 244 * S], fill=(255, 255, 255, 200))
    else:
        for ex in (178, 302):
            d.arc([(ex - 32) * S, 198 * S, (ex + 32) * S, 258 * S], 200, 340, fill=(30, 34, 58, 255), width=7 * S)
    # 腮红
    d.ellipse([118 * S, 248 * S, 168 * S, 278 * S], fill=(255, 170, 190, 160))
    d.ellipse([312 * S, 248 * S, 362 * S, 278 * S], fill=(255, 170, 190, 160))
    # 鼻子 / 嘴
    d.polygon([(226 * S, 256 * S), (254 * S, 256 * S), (240 * S, 274 * S)], fill=(255, 130, 150, 255))
    d.arc([214 * S, 270 * S, 240 * S, 296 * S], 10, 170, fill=OUTLINE, width=5 * S)
    d.arc([240 * S, 270 * S, 266 * S, 296 * S], 10, 170, fill=OUTLINE, width=5 * S)
    # 胡须
    for dy in (-6, 8):
        d.line([(92 * S), (270 + dy) * S, (30 * S), (262 + dy * 2) * S], fill=(150, 160, 190, 255), width=4 * S)
        d.line([(388 * S), (270 + dy) * S, (450 * S), (262 + dy * 2) * S], fill=(150, 160, 190, 255), width=4 * S)
    # 额头斑纹
    d.arc([205 * S, 118 * S, 275 * S, 168 * S], 200, 340, fill=(255, 196, 90, 255), width=7 * S)
    img.resize((480, 560), Image.LANCZOS).save(path)


def draw_pet_rabbit(blink: bool, path: str):
    S = 2
    W, H = 480 * S, 560 * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lw = 6 * S
    # 月亮
    d.ellipse([50 * S, 330 * S, 430 * S, 545 * S], fill=(255, 206, 84, 255), outline=(120, 78, 20, 255), width=lw)
    d.ellipse([130 * S, 300 * S, 450 * S, 500 * S], fill=(0, 0, 0, 0))
    # 用背景色挖出月牙——由于背景透明, 改为重绘: 先画完整的月牙形
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    moon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(moon)
    md.ellipse([40 * S, 330 * S, 440 * S, 548 * S], fill=(255, 206, 84, 255))
    md.ellipse([120 * S, 270 * S, 470 * S, 480 * S], fill=(0, 0, 0, 0))
    # 裁掉右上部分形成月牙, 用像素操作保证干净
    m_arr = np.array(moon)
    yy, xx = np.mgrid[0:H, 0:W]
    cut = ((xx - 470 * S) ** 2 / (350 * S) ** 2 + (yy - 270 * S) ** 2 / (210 * S) ** 2) < 1.0
    m_arr[cut, 3] = 0
    moon = Image.fromarray(m_arr, "RGBA")
    img = Image.alpha_composite(img, moon)
    d = ImageDraw.Draw(img)
    d.arc([40 * S, 330 * S, 440 * S, 548 * S], 20, 170, fill=(150, 98, 24, 255), width=5 * S)
    # 耳朵
    for ex, tilt in ((170, -1), (310, 1)):
        d.ellipse([(ex - 34) * S, 30 * S, (ex + 30) * S, 210 * S], fill=(252, 252, 255, 255), outline=OUTLINE, width=lw)
        d.ellipse([(ex - 16) * S, 62 * S, (ex + 14) * S, 180 * S], fill=(255, 178, 200, 255))
    # 身体
    d.ellipse([150 * S, 300 * S, 330 * S, 450 * S], fill=(252, 252, 255, 255), outline=OUTLINE, width=lw)
    # 头
    d.ellipse([120 * S, 160 * S, 360 * S, 380 * S], fill=(252, 252, 255, 255), outline=OUTLINE, width=lw)
    # 眼睛
    if not blink:
        for ex in (198, 282):
            d.ellipse([(ex - 24) * S, 248 * S, (ex + 24) * S, 302 * S], fill=(30, 34, 58, 255))
            d.ellipse([(ex - 12) * S, 255 * S, (ex + 6) * S, 276 * S], fill=(255, 255, 255, 255))
            d.ellipse([(ex + 4) * S, 282 * S, (ex + 15) * S, 293 * S], fill=(255, 255, 255, 200))
    else:
        for ex in (198, 282):
            d.arc([(ex - 26) * S, 250 * S, (ex + 26) * S, 306 * S], 200, 340, fill=(30, 34, 58, 255), width=7 * S)
    d.ellipse([150 * S, 300 * S, 190 * S, 324 * S], fill=(255, 170, 190, 160))
    d.ellipse([290 * S, 300 * S, 330 * S, 324 * S], fill=(255, 170, 190, 160))
    d.polygon([(228 * S, 304 * S), (252 * S, 304 * S), (240 * S, 320 * S)], fill=(255, 130, 150, 255))
    d.arc([222 * S, 318 * S, 240 * S, 336 * S], 10, 170, fill=OUTLINE, width=5 * S)
    d.arc([240 * S, 318 * S, 258 * S, 336 * S], 10, 170, fill=OUTLINE, width=5 * S)
    # 小爪子
    for px in (170, 250):
        d.ellipse([px * S, 396 * S, (px + 60) * S, 446 * S], fill=(252, 252, 255, 255), outline=OUTLINE, width=5 * S)
    img.resize((480, 560), Image.LANCZOS).save(path)


def make_pets():
    out = os.path.join(A, "pets")
    ensure(out)
    draw_pet_cat(False, os.path.join(out, "cat.png"))
    draw_pet_cat(True, os.path.join(out, "cat_blink.png"))
    draw_pet_rabbit(False, os.path.join(out, "rabbit.png"))
    draw_pet_rabbit(True, os.path.join(out, "rabbit_blink.png"))
    # 小尺寸图标用于曲库角落
    for n in ("cat", "rabbit"):
        im = Image.open(os.path.join(out, n + ".png"))
        im.resize((160, 187), Image.LANCZOS).save(os.path.join(out, n + "_small.png"))


def main():
    make_notes()
    make_pads()
    make_flame_frames()
    make_glow_and_ring()
    make_home_bg()
    make_logo_icon()
    make_pets()
    print("assets generated")


if __name__ == "__main__":
    main()