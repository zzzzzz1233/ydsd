#!/usr/bin/env python3
"""生成厚重科技风 UI 贴图（九宫格面板/按钮/卡片/背景/Logo）。

风格参考《乐动时代》：深色拉丝金属、粗倒角、厚描边、铆钉、琥珀橙 + 青蓝霓虹，
不使用细线同心圆。输出到 assets/ui/。
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "assets", "ui")
FONT_BOLD = os.path.join(ROOT, "assets", "fonts", "NotoSansSC-Bold.otf")
FONT_REG = os.path.join(ROOT, "assets", "fonts", "NotoSansSC-Regular.otf")

os.makedirs(UI, exist_ok=True)

C_TEXT = (234, 244, 255, 255)
C_CYAN = (56, 198, 255)
C_GOLD = (255, 180, 58)
C_PINK = (255, 92, 158)
C_PURPLE = (155, 123, 255)
C_RED = (255, 85, 102)
C_STEEL = (127, 156, 189)

ACCENTS = {
    "cyan": C_CYAN,
    "gold": C_GOLD,
    "pink": C_PINK,
    "purple": C_PURPLE,
    "red": C_RED,
    "steel": C_STEEL,
}


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def vgrad(size, top, bot):
    w, h = size
    img = Image.new("RGBA", size)
    px = img.load()
    for y in range(h):
        c = lerp(top, bot, y / max(1, h - 1))
        for x in range(w):
            px[x, y] = c
    return img


def chamfer_poly(w, h, cut, corners=(1, 1, 1, 1), inset=0):
    """四角切角多边形；corners=(tl,tr,br,bl) 控制哪些角被切。"""
    x0, y0, x1, y1 = inset, inset, w - 1 - inset, h - 1 - inset
    c = max(2, cut - inset // 2)
    pts = []
    # top-left
    pts += [(x0, y0 + c), (x0 + c, y0)] if corners[0] else [(x0, y0)]
    # top-right
    pts += [(x1 - c, y0), (x1, y0 + c)] if corners[1] else [(x1, y0)]
    # bottom-right
    pts += [(x1, y1 - c), (x1 - c, y1)] if corners[2] else [(x1, y1)]
    # bottom-left
    pts += [(x0 + c, y1), (x0, y1 - c)] if corners[3] else [(x0, y1)]
    return pts


def mask_from_poly(size, pts):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m


def paste_masked(base, grad_img, mask):
    base.paste(grad_img, (0, 0), mask)


def edge_lines(draw, pts, color, width=3):
    draw.line(pts + [pts[0]], fill=color, width=width, joint="curve")


def metal_plate(path, w, h, cut=14, ridge=6, rivets=True,
                top=(34, 54, 80), bot=(12, 19, 30), border=(4, 8, 14),
                bevel_light=(104, 146, 196), bevel_dark=(4, 8, 14),
                inner_accent=(30, 56, 86), border_w=4):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    outer = chamfer_poly(w, h, cut, corners=(1, 1, 1, 1), inset=1)
    # 外投影（厚）
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(chamfer_poly(w, h, cut, inset=4), fill=(0, 0, 0, 170))
    sh = sh.filter(ImageFilter.GaussianBlur(2))
    img = Image.alpha_composite(img, sh)
    d = ImageDraw.Draw(img)

    mask = mask_from_poly((w, h), outer)
    paste_masked(img, vgrad((w, h), top + (255,), bot + (255,)), mask)
    d = ImageDraw.Draw(img)
    # 拉丝噪点（横向）
    rnd = random.Random(7)
    for y in range(0, h, 2):
        a = rnd.randint(0, 10)
        if a:
            d.line([(0, y), (w, y)], fill=(255, 255, 255, a), width=1)
    # 外框粗边
    edge_lines(d, outer, border + (255,), border_w)
    # 倒角高光（上、左亮；下、右暗）
    hi = chamfer_poly(w, h, cut, inset=border_w + 1)
    edge_lines(d, hi, bevel_light + (255,), ridge)
    lo = chamfer_poly(w, h, cut, inset=border_w + 1 + ridge + 1)
    dark = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dark)
    edge_lines(dd, lo, bevel_dark + (255,), ridge)
    # 只保留下半/右半的暗边
    clip = Image.new("L", (w, h), 0)
    cd = ImageDraw.Draw(clip)
    cd.polygon([(0, h // 2 + 6), (w, h // 2 + 6), (w, h), (0, h)], fill=255)
    cd.polygon([(w // 2 + 8, 0), (w, 0), (w, h), (w // 2 + 8, h)], fill=255)
    dark.putalpha(Image.composite(dark.getchannel("A"), Image.new("L", (w, h), 0), clip))
    img = Image.alpha_composite(img, dark)
    d = ImageDraw.Draw(img)
    # 内侧细装饰线
    if inner_accent is not None:
        inset = border_w + ridge + 6
        if w > inset * 4 and h > inset * 4:
            ii = chamfer_poly(w, h, max(4, cut - inset // 2), inset=inset)
            edge_lines(d, ii, inner_accent + (210,), 2)
    # 铆钉
    if rivets:
        r = 4
        m = cut + 12
        for (cx, cy) in [(m, m), (w - m, m), (m, h - m), (w - m, h - m)]:
            if cx < w and cy < h:
                d.ellipse([cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1], fill=(6, 10, 16, 255))
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(150, 184, 220, 255))
                d.ellipse([cx - r + 2, cy - r + 2, cx + r - 1, cy + r - 1], fill=(58, 88, 122, 255))
                d.ellipse([cx - r + 1, cy - r + 1, cx - 1, cy - 1], fill=(235, 246, 255, 255))
    img.save(path)


def button_tex(path, w, h, accent, state="normal"):
    """厚重金属按钮：顶部亮倒角 + 底部暗倒角 + 深色外框 + 侧边能量条。"""
    r, g, b = accent
    cut = 12
    if state == "normal":
        top = (int(r * 0.20 + 22), int(g * 0.20 + 30), int(b * 0.20 + 44), 255)
        bot = (12, 19, 30, 255)
        edge_hi = lerp((120, 150, 185), accent, 0.35) + (255,)
        glow = None
    elif state == "hover":
        top = (int(r * 0.34 + 26), int(g * 0.34 + 34), int(b * 0.34 + 48), 255)
        bot = (18, 30, 46, 255)
        edge_hi = lerp((190, 225, 255), accent, 0.45) + (255,)
        glow = accent
    else:  # pressed
        top = (int(r * 0.10 + 8), int(g * 0.10 + 12), int(b * 0.10 + 20), 255)
        bot = (int(r * 0.22 + 10), int(g * 0.22 + 14), int(b * 0.22 + 24), 255)
        edge_hi = lerp((70, 100, 135), accent, 0.5) + (255,)
        glow = None

    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if glow is not None:
        gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(gl).polygon(chamfer_poly(w, h, cut, inset=2), fill=glow + (190,))
        gl = gl.filter(ImageFilter.GaussianBlur(4))
        img = Image.alpha_composite(img, gl)
    # 外投影
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(chamfer_poly(w, h, cut, inset=4), fill=(0, 0, 0, 190))
    sh = sh.filter(ImageFilter.GaussianBlur(2))
    img = Image.alpha_composite(img, sh)

    outer = chamfer_poly(w, h, cut, inset=2)
    mask = mask_from_poly((w, h), outer)
    paste_masked(img, vgrad((w, h), top, bot), mask)
    d = ImageDraw.Draw(img)
    # 外粗边
    edge_lines(d, outer, (3, 6, 12, 255), 4)
    # 顶部光泽条（上半部提亮）
    gloss = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gloss)
    inner_top = chamfer_poly(w, h, cut, inset=7)
    gd.polygon([inner_top[0], inner_top[1], inner_top[2] if len(inner_top) > 2 else inner_top[1],
                (w - 10, h * 0.42), (10, h * 0.42)], fill=(255, 255, 255, 42))
    gloss.putalpha(Image.composite(gloss.getchannel("A"), Image.new("L", (w, h), 0), mask))
    img = Image.alpha_composite(img, gloss)
    d = ImageDraw.Draw(img)
    # 亮倒角线（上/左）
    hi_pts = chamfer_poly(w, h, cut, inset=6)
    d.line(hi_pts[:max(3, len(hi_pts) // 2 + 1)], fill=edge_hi, width=3, joint="curve")
    # 底部暗倒角
    lo_pts = chamfer_poly(w, h, cut, inset=9)
    d.line([lo_pts[-2], lo_pts[-1], lo_pts[0]], fill=(2, 5, 10, 255), width=3, joint="curve")
    # 左右能量竖条（短粗）
    bar_col = accent + (230,) if state != "pressed" else accent + (140,)
    d.rectangle([12, 16, 17, h - 16], fill=bar_col)
    d.rectangle([w - 18, 16, w - 13, h - 16], fill=bar_col)
    if state == "hover":
        d.rectangle([12, 16, 17, h - 16], fill=(255, 255, 255, 235))
        d.rectangle([w - 18, 16, w - 13, h - 16], fill=(255, 255, 255, 235))
    img.save(path)


# ---------------------------------------------------------------------------
#  1) 九宫格：面板 / 行 / 卡片
# ---------------------------------------------------------------------------
metal_plate(os.path.join(UI, "panel.png"), 128, 128, cut=16, ridge=5, rivets=True,
            top=(32, 52, 78), bot=(10, 17, 28), inner_accent=(28, 54, 86), border_w=4)
metal_plate(os.path.join(UI, "card.png"), 128, 140, cut=16, ridge=5, rivets=True,
            top=(38, 62, 92), bot=(12, 20, 33), inner_accent=(34, 64, 100), border_w=4)
metal_plate(os.path.join(UI, "row.png"), 128, 104, cut=12, ridge=4, rivets=False,
            top=(24, 40, 62), bot=(10, 16, 27), inner_accent=(20, 40, 64), border_w=3)
metal_plate(os.path.join(UI, "row_hover.png"), 128, 104, cut=12, ridge=4, rivets=False,
            top=(40, 68, 102), bot=(16, 28, 44), inner_accent=(56, 120, 168), border_w=3,
            bevel_light=(150, 205, 250))
metal_plate(os.path.join(UI, "row_off.png"), 128, 104, cut=12, ridge=4, rivets=False,
            top=(16, 24, 36), bot=(8, 12, 19), inner_accent=(20, 28, 38), border_w=3,
            bevel_light=(52, 68, 88), bevel_dark=(2, 4, 8))
metal_plate(os.path.join(UI, "chip.png"), 96, 48, cut=8, ridge=3, rivets=False,
            top=(30, 50, 74), bot=(12, 20, 32), inner_accent=(24, 44, 70), border_w=3)

# ---------------------------------------------------------------------------
#  2) 按钮贴图（每个强调色 3 态）
# ---------------------------------------------------------------------------
for key, acc in ACCENTS.items():
    for st in ("normal", "hover", "pressed"):
        button_tex(os.path.join(UI, "btn_%s_%s.png" % (key, st)), 128, 68, acc, st)


# ---------------------------------------------------------------------------
#  3) 背景：厚重金属科技舱
# ---------------------------------------------------------------------------
def make_backdrop():
    W, H = 1280, 720
    img = vgrad((W, H), (15, 24, 38, 255), (4, 7, 13, 255))
    d = ImageDraw.Draw(img)
    # 斜向大钢板（右侧）
    rnd = random.Random(11)
    plates = [
        [(700, 0), (1280, 0), (1280, 360), (900, 360)],
        [(760, 720), (1280, 460), (1280, 720)],
        [(0, 0), (320, 0), (140, 250), (0, 190)],
    ]
    for i, pts in enumerate(plates):
        c = (22 + i * 4, 36 + i * 5, 54 + i * 7, 220)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon(pts, fill=c)
        img = Image.alpha_composite(img, layer)
        d = ImageDraw.Draw(img)
        d.line(pts + [pts[0]], fill=(80, 118, 158, 190), width=4)
    # 细网格（粗一点、低对比）
    for x in range(0, W, 80):
        d.line([(x, 0), (x, H)], fill=(80, 120, 165, 20), width=1)
    for y in range(0, H, 80):
        d.line([(0, y), (W, y)], fill=(80, 120, 165, 20), width=1)

    # 右侧重型涡轮/唱片盘：粗环（14px）+ 分段 + 金属高光
    cx, cy, R = 985, 372, 250
    disk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(disk)
    # 底盘
    dd.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(9, 14, 23, 255), outline=(4, 7, 12, 255), width=8)
    # 厚金属外环
    for k in range(5):
        rr = R - 14 - k * 6
        col = (36 + k * 5, 56 + k * 7, 84 + k * 9, 255) if k % 2 == 0 else (8, 13, 21, 255)
        dd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col, width=6)
    # 分段粗弧（4 段，其中一段琥珀橙发光）
    for seg in range(4):
        a0 = seg * 90 - 82 + 12
        a1 = seg * 90 - 18 + 12
        col = (255, 150, 36, 255) if seg == 1 else (58, 92, 130, 255)
        rr = R - 58
        dd.arc([cx - rr, cy - rr, cx + rr, cy + rr], a0, a1, fill=col, width=16)
        # 弧端铆钉
        for a in (a0, a1):
            px = cx + math.cos(math.radians(a)) * rr
            py = cy + math.sin(math.radians(a)) * rr
            dd.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(4, 7, 12, 255))
            dd.ellipse([px - 4, py - 4, px + 4, py + 4], fill=(170, 205, 240, 255))
    # 内圈金属盘 + 中心六边形
    rr = R - 92
    dd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(20, 33, 50, 255), outline=(96, 134, 176, 255), width=5)
    rr2 = 96
    dd.ellipse([cx - rr2, cy - rr2, cx + rr2, cy + rr2], fill=(10, 17, 28, 255), outline=(5, 9, 15, 255), width=8)
    hexp = [(cx + math.cos(math.radians(60 * i + 30)) * 62, cy + math.sin(math.radians(60 * i + 30)) * 62) for i in range(6)]
    dd.polygon(hexp, fill=(28, 46, 70, 255), outline=(120, 162, 208, 255))
    # 中心 "4K"
    try:
        f_big = ImageFont.truetype(FONT_BOLD, 64)
        dd.text((cx, cy - 2), "4K", font=f_big, fill=(255, 190, 80, 255), anchor="mm", stroke_width=4, stroke_fill=(8, 12, 20, 255))
    except Exception:
        pass
    # 橙光晕
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([cx - 170, cy - 170, cx + 170, cy + 170], fill=(255, 140, 30, 46))
    glow = glow.filter(ImageFilter.GaussianBlur(48))
    img = Image.alpha_composite(img, glow)
    img = Image.alpha_composite(img, disk)
    d = ImageDraw.Draw(img)

    # 左上角粗科技标识条（青+橙）
    d.polygon([(0, 0), (430, 0), (380, 22), (0, 22)], fill=(56, 198, 255, 220))
    d.polygon([(0, 22), (380, 22), (350, 34), (0, 34)], fill=(255, 160, 40, 220))
    # 电路粗线（左下）
    for i in range(5):
        y0 = 470 + i * 42
        pts = [(0, y0), (70 + i * 20, y0), (100 + i * 20, y0 - 28)]
        d.line(pts, fill=(70, 112, 156, 170), width=4, joint="curve")
        ex, ey = pts[-1]
        d.ellipse([ex - 7, ey - 7, ex + 7, ey + 7], fill=(56, 198, 255, 220), outline=(4, 8, 14, 255), width=2)
    # 底部危险条纹（右下斜切）
    stripe = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripe)
    for i in range(-40, 140):
        x0 = 760 + i * 26
        sd.polygon([(x0, 720), (x0 + 14, 720), (x0 + 64, 680), (x0 + 50, 680)], fill=(255, 160, 40, 130))
    stripe.putalpha(Image.composite(stripe.getchannel("A"), Image.new("L", (W, H), 0),
                                    mask_from_poly((W, H), [(760, 720), (1280, 680), (1280, 720)])))
    img = Image.alpha_composite(img, stripe)

    # 暗角
    vig = Image.new("L", (W, H), 0)
    vp = vig.load()
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            dx = (x - W / 2) / (W / 2)
            dy = (y - H / 2) / (H / 2)
            dd2 = (dx * dx + dy * dy) ** 0.5
            a = int(max(0.0, min(1.0, (dd2 - 0.55) * 1.15)) * 190)
            for yy in (y, y + 1):
                for xx in (x, x + 1):
                    if xx < W and yy < H:
                        vp[xx, yy] = a
    dark = Image.new("RGBA", (W, H), (2, 4, 8, 255))
    dark.putalpha(vig)
    img = Image.alpha_composite(img, dark)
    img.convert("RGB").save(os.path.join(UI, "home_bg.jpg"), quality=92)


make_backdrop()


# ---------------------------------------------------------------------------
#  4) Logo：厚重金属质感字标
# ---------------------------------------------------------------------------
def make_logo():
    W, H = 600, 190
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    f = ImageFont.truetype(FONT_BOLD, 112)
    text = "乐动时代"
    tx, ty = 10, 6
    base = Image.new("L", (W, H), 0)
    ImageDraw.Draw(base).text((tx, ty), text, font=f, fill=255, stroke_width=3, stroke_fill=255)
    # 斜体剪切
    skew = 0.09
    sl = Image.new("L", (W, H), 0)
    spx, bpx = sl.load(), base.load()
    for y in range(H):
        off = int((H - y) * skew)
        for x in range(W):
            sx = x - off
            if 0 <= sx < W and bpx[sx, y]:
                spx[x, y] = 255
    # 1) 深色投影
    shm = Image.new("L", (W, H), 0)
    shm.paste(sl, (7, 9))
    shm = shm.filter(ImageFilter.GaussianBlur(2))
    img.paste((0, 0, 0, 200), (0, 0), shm)
    # 2) 厚外描边
    stroke = sl.filter(ImageFilter.MaxFilter(15))
    img.paste((5, 9, 16, 255), (0, 0), stroke)
    outer = sl.filter(ImageFilter.MaxFilter(9))
    img.paste((28, 62, 104, 255), (0, 0), outer)
    # 3) 立体：底侧暗面偏移，再叠正面金属渐变
    dark_face = Image.new("L", (W, H), 0)
    dark_face.paste(sl, (3, 4))
    img.paste((18, 38, 64, 255), (0, 0), dark_face)
    grad = vgrad((W, H), (250, 253, 255, 255), (96, 156, 220, 255))
    # 中段加入金属高光带
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(band).rectangle([0, ty + 36, W, ty + 58], fill=(255, 255, 255, 110))
    grad = Image.alpha_composite(grad, band)
    img.paste(grad, (0, 0), sl)
    # 4) 底部色条 + 副标题
    d = ImageDraw.Draw(img)
    d.polygon([(12, 154), (318, 154), (308, 167), (12, 167)], fill=(255, 160, 40, 255))
    d.polygon([(324, 154), (566, 154), (556, 167), (324, 167)], fill=(56, 198, 255, 255))
    f2 = ImageFont.truetype(FONT_BOLD, 24)
    d.text((12, 120), "4K RHYTHM  //  RE:BORN", font=f2, fill=(255, 214, 120, 255), stroke_width=4, stroke_fill=(5, 9, 16, 255))
    img.save(os.path.join(UI, "logo.png"))


make_logo()
print("tech UI assets generated to", UI)