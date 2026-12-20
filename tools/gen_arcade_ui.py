#!/usr/bin/env python3
"""乐动时代街机风 UI 素材生成器。

参考《乐动时代》原版界面：
  - 深绿/青绿均衡器方块背景 + 绿色光斑
  - 银白高光齿轮圆形按钮 + 彩色粗体英文/中文
  - 绿色主题曲库列表 / 暗绿玻璃面板
  - 镀铬亮银胶囊按钮
输出到 assets/ui/。
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "assets", "ui")
FONT_BOLD = os.path.join(ROOT, "assets", "fonts", "NotoSansSC-Bold.otf")
FONT_REG = os.path.join(ROOT, "assets", "fonts", "NotoSansSC-Regular.otf")
os.makedirs(UI, exist_ok=True)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def font(size):
    return ImageFont.truetype(FONT_BOLD, int(size))


def vgrad_rgba(w, h, stops):
    """竖向多段渐变图。stops = [(pos0..1, (r,g,b,a)), ...]"""
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    ys = np.linspace(0.0, 1.0, max(1, h))
    for y in range(h):
        t = ys[y]
        c0 = stops[0]
        c1 = stops[-1]
        for i in range(len(stops) - 1):
            if stops[i][0] <= t <= stops[i + 1][0]:
                c0, c1 = stops[i], stops[i + 1]
                break
        span = max(1e-6, c1[0] - c0[0])
        k = min(1.0, max(0.0, (t - c0[0]) / span))
        col = lerp(c0[1], c1[1], k)
        arr[y, :, :] = col
    return Image.fromarray(arr, "RGBA")


def rounded_mask(size, radius):
    w, h = size
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    return m


# ---------------------------------------------------------------------------
# 首页背景：深绿街机均衡器方块墙 + 光斑 + 暗角
# ---------------------------------------------------------------------------
def make_home_bg():
    W, H = 1920, 1080
    # 基础竖向渐变
    base = vgrad_rgba(W, H, [
        (0.0, (3, 12, 12, 255)),
        (0.42, (7, 38, 30, 255)),
        (0.78, (8, 48, 36, 255)),
        (1.0, (2, 10, 9, 255)),
    ]).convert("RGB")
    arr = np.array(base).astype(np.float32)

    # 中央柔和绿色辉光
    yy, xx = np.mgrid[0:H, 0:W]
    cxk, cyk = W * 0.46, H * 0.62
    d = np.sqrt(((xx - cxk) / (W * 0.52)) ** 2 + ((yy - cyk) / (H * 0.58)) ** 2)
    glow = np.clip(1.0 - d, 0.0, 1.0) ** 2
    arr[:, :, 1] += glow * 46
    arr[:, :, 2] += glow * 26
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # 均衡器方块列：左右两侧更亮，中间偏暗
    rng = random.Random(20261220)
    block = 18
    gap = 10
    step = block + gap
    y_bottom = 1040
    squares = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(squares)
    colors = [
        (72, 240, 128), (36, 200, 120), (110, 255, 165),
        (40, 220, 205), (20, 160, 132), (150, 255, 180),
    ]
    for col in range(0, W // step + 1):
        cx = col * step + 8
        side = abs(cx - W * 0.5) / (W * 0.5)  # 0 中间 1 边缘
        edge_w = 0.22 + 0.78 * (side ** 1.25)
        # 每列高度形成参差均衡器柱
        bar_h = 5 + int((0.5 + 0.5 * math.sin(col * 0.63 + 1.1)) * 22 + rng.randint(-4, 8))
        for row in range(bar_h):
            cy = y_bottom - row * step
            if cy < 30:
                break
            lit = 0.16 + 0.84 * (row / max(1, bar_h - 1)) ** 1.4
            wave = 0.55 + 0.45 * math.sin(col * 0.37 + row * 0.19)
            a = int(255 * min(1.0, 0.10 + 0.62 * edge_w * lit * wave + rng.random() * 0.08))
            colr = colors[(col * 3 + row * 5 + rng.randint(0, 1)) % len(colors)]
            # 中间只保留很淡的格子
            if side < 0.16:
                a = int(a * 0.35)
            sd.rectangle([cx, cy, cx + block, cy + block], fill=colr + (a,))
    glow_sq = squares.filter(ImageFilter.GaussianBlur(9))
    base = Image.alpha_composite(base, glow_sq)
    base = Image.alpha_composite(base, squares)

    # 斜向高光光带（原版右上角的光束感）
    streaks = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    st = ImageDraw.Draw(streaks)
    st.polygon([(1340, 0), (1440, 0), (1080, 610), (1000, 570)], fill=(180, 255, 235, 30))
    st.polygon([(1520, 0), (1570, 0), (1150, 560), (1108, 540)], fill=(140, 240, 255, 22))
    streaks = streaks.filter(ImageFilter.GaussianBlur(16))
    base = Image.alpha_composite(base, streaks)

    # 底部/四周散景光斑
    bokeh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bokeh)
    for _ in range(26):
        bx = rng.randint(40, W - 40)
        by = rng.choice([rng.randint(40, 340), rng.randint(780, 1050)])
        br = rng.randint(8, 34)
        bc = rng.choice([(120, 255, 170), (80, 250, 210), (210, 255, 200), (60, 210, 255)])
        bd.ellipse([bx - br, by - br, bx + br, by + br], fill=bc + (rng.randint(30, 95),))
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(14))
    base = Image.alpha_composite(base, bokeh)

    # 底部绿色光带
    floor = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(floor)
    fd.ellipse([-200, 960, 1100, 1250], fill=(40, 230, 130, 46))
    fd.ellipse([900, 980, 2100, 1260], fill=(30, 210, 190, 40))
    floor = floor.filter(ImageFilter.GaussianBlur(60))
    base = Image.alpha_composite(base, floor)

    # 暗角
    vig = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-W * 0.16, -H * 0.20, W * 1.16, H * 1.20], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(160))
    dark = Image.new("RGBA", (W, H), (0, 5, 4, 255))
    base = Image.composite(base, dark, vig)

    out = base.convert("RGB")
    out.save(os.path.join(UI, "home_bg.jpg"), quality=92)


# ---------------------------------------------------------------------------
# 渐变文字（粗黑描边 + 高光渐变）
# ---------------------------------------------------------------------------
def draw_grad_text(img, text, center, fnt, top_col, bot_col, stroke=10, shadow=True):
    W, H = img.size
    cx, cy = center
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((cx, cy + stroke * 0.45), text, font=fnt, anchor="mm",
                                fill=(0, 0, 0, 150), stroke_width=stroke + 2, stroke_fill=(0, 0, 0, 150))
        sh = sh.filter(ImageFilter.GaussianBlur(max(1, stroke * 0.25)))
        img.alpha_composite(sh)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(out).text((cx, cy), text, font=fnt, anchor="mm",
                             fill=(6, 12, 12, 255), stroke_width=stroke, stroke_fill=(4, 8, 8, 255))
    img.alpha_composite(out)
    # 渐变填充蒙版
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).text((cx, cy), text, font=fnt, anchor="mm", fill=255)
    bbox = mask.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        g = vgrad_rgba(W, H, [
            (0.0, (255, 255, 255, 255)),
            (max(0.02, (y0 + (y1 - y0) * 0.45) / H), top_col + (255,)),
            (min(0.98, (y0 + (y1 - y0) * 0.80) / H), bot_col + (255,)),
            (1.0, bot_col + (255,)),
        ])
        img.paste(g, (0, 0), mask)
        # 顶部白色反光条
        hi = Image.new("RGBA", img.size, (0, 0, 0, 0))
        hd = ImageDraw.Draw(hi)
        hy = y0 + (y1 - y0) * 0.24
        hd.line([(x0 + 8, hy), (x1 - 8, hy)], fill=(255, 255, 255, 110), width=max(2, (y1 - y0) // 9))
        hi = hi.filter(ImageFilter.GaussianBlur(1.2))
        hi.putalpha(Image.composite(hi.getchannel("A"), Image.new("L", img.size, 0), mask))
        img.alpha_composite(hi)


# ---------------------------------------------------------------------------
# 齿轮圆形主菜单按钮
# ---------------------------------------------------------------------------
def make_orb(filename, S, eng, chn, accent_top, accent_bot, big=False):
    SS = 2  # 超采样
    W = H = S * SS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx = cy = W / 2.0
    R = W * 0.385
    tooth_r = R + W * 0.035

    # 投影
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - R * 1.02, cy - R * 0.92 + W * 0.035, cx + R * 1.02, cy + R * 1.08 + W * 0.035],
                               fill=(0, 0, 0, 170))
    sh = sh.filter(ImageFilter.GaussianBlur(W * 0.02))
    img.alpha_composite(sh)

    # 齿轮形状（12 齿）
    teeth = 12
    poly = []
    for k in range(teeth * 4):
        ang = 2 * math.pi * k / (teeth * 4)
        if k % 4 in (0, 1):
            rr = tooth_r
        else:
            rr = R
        poly.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
    gear_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(gear_mask).polygon(poly, fill=255)
    steel = vgrad_rgba(W, H, [
        (0.0, (248, 252, 254, 255)),
        (0.30, (214, 224, 230, 255)),
        (0.60, (150, 164, 172, 255)),
        (0.86, (88, 102, 110, 255)),
        (1.0, (54, 66, 72, 255)),
    ])
    img.paste(steel, (0, 0), gear_mask)
    d = ImageDraw.Draw(img)
    # 齿轮外描边
    d.line(poly + [poly[0]], fill=(10, 16, 18, 255), width=int(W * 0.014), joint="curve")
    d.line(poly + [poly[0]], fill=(255, 255, 255, 90), width=max(2, int(W * 0.004)), joint="curve")

    # 外圈黑银环
    r_ring = R - W * 0.020
    ring_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(ring_mask).ellipse([cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring], fill=255)
    ring_grad = vgrad_rgba(W, H, [
        (0.0, (78, 92, 100, 255)),
        (0.45, (30, 40, 46, 255)),
        (1.0, (8, 14, 16, 255)),
    ])
    img.paste(ring_grad, (0, 0), ring_mask)

    # 内盘半径
    r_disc = R - W * 0.070
    # 彩色内描边
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([cx - r_disc - W * 0.012, cy - r_disc - W * 0.012,
                cx + r_disc + W * 0.012, cy + r_disc + W * 0.012],
               outline=accent_bot + (230,), width=int(W * 0.020))
    glow = glow.filter(ImageFilter.GaussianBlur(W * 0.006))
    img.alpha_composite(glow)

    # 银白高光内盘
    disc_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(disc_mask).ellipse([cx - r_disc, cy - r_disc, cx + r_disc, cy + r_disc], fill=255)
    disc = vgrad_rgba(W, H, [
        (0.0, (255, 255, 252, 255)),
        (0.34, (244, 248, 247, 255)),
        (0.62, (212, 222, 224, 255)),
        (0.86, (160, 174, 178, 255)),
        (1.0, (118, 132, 138, 255)),
    ])
    img.paste(disc, (0, 0), disc_mask)
    d = ImageDraw.Draw(img)
    d.ellipse([cx - r_disc, cy - r_disc, cx + r_disc, cy + r_disc],
              outline=(12, 18, 20, 255), width=int(W * 0.012))
    d.ellipse([cx - r_disc + W * 0.014, cy - r_disc + W * 0.014,
               cx + r_disc - W * 0.014, cy + r_disc - W * 0.014],
              outline=accent_top + (150,), width=int(W * 0.007))

    # 上半球白色高光
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    hd.ellipse([cx - r_disc * 0.80, cy - r_disc * 0.92, cx + r_disc * 0.80, cy - r_disc * 0.10],
               fill=(255, 255, 255, 110))
    hl = hl.filter(ImageFilter.GaussianBlur(W * 0.018))
    hl.putalpha(Image.composite(hl.getchannel("A"), Image.new("L", (W, H), 0), disc_mask))
    img.alpha_composite(hl)

    # 文字：英文上 / 中文下
    eng_sz = int(W * (0.225 if big else 0.235))
    chn_sz = int(W * (0.270 if big else 0.280))
    stroke = max(6, int(W * 0.026))
    draw_grad_text(img, eng, (cx, cy - H * 0.085), font(eng_sz), accent_top, accent_bot, stroke)
    draw_grad_text(img, chn, (cx, cy + H * 0.125), font(chn_sz), accent_top, accent_bot, stroke)

    img = img.resize((S, S), Image.LANCZOS)
    img.save(os.path.join(UI, filename))


# ---------------------------------------------------------------------------
# Logo
# ---------------------------------------------------------------------------
def make_logo():
    W, H = 760, 220
    SS = 2
    img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    f1 = font(152 * SS)
    f2 = font(126 * SS)
    draw_grad_text(img, "乐动时代", (W * SS * 0.40, H * SS * 0.52), f1,
                   (250, 255, 255), (86, 235, 190), stroke=20 * SS, shadow=True)
    draw_grad_text(img, "4K", (W * SS * 0.855, H * SS * 0.54), f2,
                   (255, 246, 150), (255, 168, 38), stroke=16 * SS, shadow=True)
    # 绿色速度线装饰
    d = ImageDraw.Draw(img)
    d.polygon([(40 * SS, 196 * SS), (620 * SS, 196 * SS), (596 * SS, 210 * SS), (16 * SS, 210 * SS)],
              fill=(72, 240, 150, 230))
    img = img.resize((W, H), Image.LANCZOS)
    img.save(os.path.join(UI, "logo.png"))


# ---------------------------------------------------------------------------
# 暗绿玻璃九宫格：panel / card / row
# ---------------------------------------------------------------------------
def make_glass_tex(name, W, H, radius, stops, border, rim, bottom_glow=None, top_highlight=True):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # 阴影
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([4, 6, W - 4, H - 2], radius=radius, fill=(0, 0, 0, 175))
    sh = sh.filter(ImageFilter.GaussianBlur(3))
    img.alpha_composite(sh)
    mask = rounded_mask((W, H), radius)
    grad = vgrad_rgba(W, H, stops)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    # 外粗框
    d.rounded_rectangle([1, 1, W - 2, H - 2], radius=radius, outline=border, width=5)
    # 内亮边
    d.rounded_rectangle([6, 6, W - 7, H - 7], radius=max(2, radius - 5), outline=rim, width=2)
    if top_highlight:
        hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(hl).rounded_rectangle([10, 8, W - 10, H * 0.36], radius=max(2, radius - 8),
                                             fill=(200, 255, 230, 26))
        hl = hl.filter(ImageFilter.GaussianBlur(4))
        hl.putalpha(Image.composite(hl.getchannel("A"), Image.new("L", (W, H), 0), mask))
        img.alpha_composite(hl)
    if bottom_glow is not None:
        d.rounded_rectangle([8, H - 12, W - 9, H - 6], radius=3, fill=bottom_glow)
    img.save(os.path.join(UI, name))


def make_panels():
    make_glass_tex("panel.png", 256, 256, 30,
                   [(0.0, (11, 46, 38, 245)), (0.5, (6, 28, 24, 245)), (1.0, (3, 14, 12, 248))],
                   border=(2, 10, 9, 255), rim=(84, 200, 150, 130), bottom_glow=(96, 240, 150, 190))
    make_glass_tex("card.png", 256, 256, 26,
                   [(0.0, (16, 62, 50, 238)), (0.45, (7, 34, 28, 240)), (1.0, (4, 18, 16, 245))],
                   border=(2, 10, 9, 255), rim=(96, 235, 165, 165), bottom_glow=(120, 255, 165, 210))
    make_glass_tex("row.png", 256, 128, 14,
                   [(0.0, (10, 46, 36, 215)), (0.55, (5, 26, 21, 225)), (1.0, (3, 15, 13, 235))],
                   border=(2, 12, 10, 255), rim=(70, 190, 140, 95), bottom_glow=(90, 240, 145, 170))
    make_glass_tex("row_hover.png", 256, 128, 14,
                   [(0.0, (22, 84, 62, 235)), (0.5, (10, 48, 37, 240)), (1.0, (5, 24, 19, 245))],
                   border=(3, 16, 12, 255), rim=(150, 255, 190, 200), bottom_glow=(160, 255, 190, 240))
    make_glass_tex("row_off.png", 256, 128, 14,
                   [(0.0, (28, 34, 33, 200)), (1.0, (14, 18, 18, 220))],
                   border=(6, 10, 10, 255), rim=(90, 100, 98, 80), bottom_glow=(70, 80, 78, 120))
    make_glass_tex("chip.png", 128, 64, 12,
                   [(0.0, (10, 48, 38, 230)), (1.0, (4, 20, 17, 235))],
                   border=(2, 10, 9, 255), rim=(90, 220, 160, 140), bottom_glow=None, top_highlight=False)


# ---------------------------------------------------------------------------
# 镀铬胶囊按钮
# ---------------------------------------------------------------------------
ACCENTS = {
    "cyan": (46, 205, 255),
    "gold": (255, 190, 48),
    "pink": (255, 92, 158),
    "purple": (168, 124, 255),
    "red": (255, 86, 100),
    "green": (96, 235, 110),
    "steel": (150, 168, 180),
}


def make_button(name, accent_key, state):
    W, H = 256, 96
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    acc = ACCENTS.get(accent_key, ACCENTS["steel"])
    if state == "normal":
        stops = [(0.0, (250, 253, 255, 255)), (0.38, (214, 224, 230, 255)),
                 (0.58, (182, 196, 204, 255)), (0.80, (126, 142, 152, 255)), (1.0, (84, 100, 110, 255))]
        border = (8, 14, 18, 255)
        rim = acc + (220,)
    elif state == "hover":
        light = lerp(acc, (255, 255, 255), 0.55)
        stops = [(0.0, (255, 255, 255, 255)), (0.36, light + (255,)),
                 (0.62, lerp(acc, (210, 220, 226), 0.55) + (255,)),
                 (0.84, lerp(acc, (70, 88, 96), 0.35) + (255,)), (1.0, (74, 92, 102, 255))]
        border = (8, 14, 18, 255)
        rim = (255, 255, 255, 220)
    else:  # pressed
        stops = [(0.0, (120, 136, 146, 255)), (0.45, (88, 104, 114, 255)),
                 (0.75, (58, 72, 80, 255)), (1.0, (38, 48, 54, 255))]
        border = (4, 8, 10, 255)
        rim = acc + (170,)
    # 阴影
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shd = ImageDraw.Draw(sh)
    shd.rounded_rectangle([5, 8, W - 5, H - 2], radius=H // 2, fill=(0, 0, 0, 170))
    sh = sh.filter(ImageFilter.GaussianBlur(3))
    img.alpha_composite(sh)
    radius = H // 2 - 6
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([2, 2, W - 3, H - 3], radius=radius, fill=255)
    img.paste(vgrad_rgba(W, H, stops), (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 2, W - 3, H - 3], radius=radius, outline=border, width=5)
    d.rounded_rectangle([7, 7, W - 8, H - 8], radius=max(2, radius - 5), outline=rim, width=3)
    # 上沿白色高光
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle([16, 9, W - 16, H * 0.42], radius=max(2, radius - 8),
                                         fill=(255, 255, 255, 110 if state != "pressed" else 40))
    hl = hl.filter(ImageFilter.GaussianBlur(3))
    hl.putalpha(Image.composite(hl.getchannel("A"), Image.new("L", (W, H), 0), mask))
    img.alpha_composite(hl)
    img.save(os.path.join(UI, "btn_%s_%s.png" % (accent_key, state)))


def make_buttons():
    accents = ["cyan", "gold", "pink", "purple", "red", "steel", "green"]
    for a in accents:
        for st in ["normal", "hover", "pressed"]:
            make_button("btn_%s_%s.png" % (a, st), a, st)


def make_slider_grabber():
    S = 48
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cx = cy = S / 2
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([5, 8, S - 5, S - 2], fill=(0, 0, 0, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(2))
    img.alpha_composite(sh)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([4, 4, S - 5, S - 5], fill=255)
    img.paste(vgrad_rgba(S, S, [(0.0, (255, 255, 255, 255)), (0.5, (198, 212, 220, 255)),
                                (1.0, (86, 102, 112, 255))]), (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, S - 5, S - 5], outline=(8, 14, 18, 255), width=3)
    d.ellipse([9, 9, S - 10, S - 10], outline=(96, 235, 150, 230), width=2)
    img.save(os.path.join(UI, "slider_grabber.png"))


def main():
    make_home_bg()
    make_logo()
    make_panels()
    make_buttons()
    make_slider_grabber()
    make_orb("orb_songs.png", 480, "SONG", "曲库", (190, 255, 90), (44, 190, 60), big=True)
    make_orb("orb_stage.png", 320, "STAR", "闯关", (140, 240, 255), (24, 140, 235))
    make_orb("orb_pet.png", 320, "PET", "宠物", (255, 246, 150), (240, 150, 24))
    make_orb("orb_set.png", 320, "SET", "设置", (230, 200, 255), (140, 84, 240))
    print("arcade UI generated ->", UI)


if __name__ == "__main__":
    main()