#!/usr/bin/env python3
"""乐动时代原版命中特效复刻：圆形光座 + 半透明光柱 + 旋绕光带 + 竖向光束 + 光粒。

依据用户提供的 4 张原版特写图重画（非像素、非硬边火苗）：
  - 判定盘位置为完整圆形能量座：白黄亮环 + 外圈黄绿光环 + 核心白热发光
  - 从圆面向上喷起半透明光柱（黄绿/浅金渐变、透出背景）
  - 多条细长的旋绕光丝/风带在光柱内外斜向回旋
  - 若干细直金色光柱（竖向光矢）从底座直冲上方
  - 中央一条 S 形上升的烟雾状半透明火带
  - 内部散布细碎亮点/光粒
5 帧循环动画。
输出：assets/fx/flame_0..4.png (360x520) + assets/fx/spark.png
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FX = os.path.join(ROOT, "assets", "fx")
os.makedirs(FX, exist_ok=True)

S = 2
W, H = 360, 520
W2, H2 = W * S, H * S
CX = 180.0 * S
BY = 372.0 * S      # 光座圆心（对应判定盘圆心）
RX = 130.0 * S      # 光座半径
RY = 130.0 * S
TOP = 18.0 * S


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def line_layer():
    return Image.new("RGBA", (W2, H2), (0, 0, 0, 0))


def draw_glow_line(layer, pts, width, color, alpha, blur=2.0, glow_scale=3.2, glow_alpha=0.55):
    """画一条带柔光的曲线：先柔光层再核心层。"""
    pts = [(int(round(x)), int(round(y))) for x, y in pts]
    if len(pts) < 2:
        return
    glow = line_layer()
    dg = ImageDraw.Draw(glow)
    dg.line(pts, fill=(color[0], color[1], color[2], int(255 * alpha * glow_alpha)),
            width=max(1, int(round(width * glow_scale))), joint="curve")
    glow = glow.filter(ImageFilter.GaussianBlur(blur * S * 1.8))
    core = line_layer()
    dc = ImageDraw.Draw(core)
    dc.line(pts, fill=(color[0], color[1], color[2], int(255 * alpha)),
            width=max(1, int(round(width * S))), joint="curve")
    core = core.filter(ImageFilter.GaussianBlur(0.8 * S))
    layer.alpha_composite(glow)
    layer.alpha_composite(core)


def make_frame(fi):
    rng = np.random.default_rng(7131 + fi * 53)
    phase = fi * (2.0 * math.pi / 5.0)
    yy, xx = np.mgrid[0:H2, 0:W2].astype(np.float32)

    # ============ 1) 半透明体积光柱（黄绿/浅金） ============
    dx = (xx - CX) / RX
    dy = (yy - BY) / RY
    rr = np.sqrt(dx * dx + dy * dy)

    h = np.clip((BY - yy) / (BY - TOP), 0.0, 1.0)
    above = (yy <= BY + RY * 0.05).astype(np.float32)
    sway = 0.06 * np.sin(h * 5.0 + phase) + 0.03 * np.sin(h * 10.5 - phase * 1.3)
    rx_y = RX * (0.70 + 0.32 * np.clip(1.0 - h, 0.0, 1.0) ** 0.55)
    u = (xx - CX) / rx_y - sway * (1.0 - h * 0.4)

    body_edge = 1.0 - smoothstep(0.50, 1.02, np.abs(u))
    # 内部烟雾状不均匀（随帧摆动）
    wisps = (0.62 + 0.20 * np.sin(u * 6.5 + h * 7.5 + phase * 1.2)
             + 0.11 * np.sin(u * 12.0 - h * 11.0 + phase * 1.7))
    vfade = (0.28 + 0.72 * np.clip(1.0 - h, 0.0, 1.0) ** 0.72) * (1.0 - smoothstep(0.86, 1.0, h))
    col_a = body_edge * wisps * vfade * above * 0.82
    # 中下部更亮一些
    lower = np.exp(-(h / 0.34) ** 2) * (1.0 - smoothstep(0.55, 1.02, np.abs(u)))
    col_a = np.clip(col_a + lower * 0.40 * above, 0.0, 0.88)

    # 颜色：外缘偏浅黄绿，内部暖金黄
    green_edge = smoothstep(0.30, 0.95, np.abs(u)) * above
    col_hot = np.clip(np.exp(-(np.abs(u) / 0.62) ** 2) * (1.0 - h) ** 1.15 * 1.25, 0.0, 1.0)
    col_r = 232.0 + 20.0 * col_hot - 10.0 * green_edge
    col_g = 226.0 + 24.0 * col_hot + 12.0 * green_edge
    col_b = 46.0 + 112.0 * col_hot + 36.0 * green_edge

    # ============ 2) 圆形光座（完整正圆，与判定盘重合） ============
    disc = 1.0 - smoothstep(0.86, 1.04, rr)
    # 内圈柔光 + 外缘亮环
    inner_glow = np.exp(-(rr / 0.78) ** 2)
    rim = np.exp(-((rr - 0.955) / 0.045) ** 2)
    rim_wide = np.exp(-((rr - 0.94) / 0.11) ** 2)
    base_a = np.clip(
        disc * (0.16 + 0.26 * inner_glow) * (0.92 + 0.08 * math.sin(fi * 1.3))
        + rim * 0.96 + rim_wide * 0.36, 0.0, 0.98)
    # 底部外圈黄绿色光环（参考图里圆座外缘的荧光绿圈）
    ang = np.arctan2((yy - BY) / RY, (xx - CX) / RX)
    green_band = (np.exp(-((rr - 0.90) / 0.070) ** 2)
                  * (0.45 + 0.55 * np.clip(np.sin(ang + 0.55 + fi * 0.25), 0.0, 1.0)))
    base_green = np.clip(green_band * 0.74, 0.0, 0.80)

    hot = np.clip(np.exp(-(rr / 0.52) ** 2) * 0.9 + rim * 0.55, 0.0, 1.0)
    base_r = 255.0 - 12.0 * base_green
    base_g = 232.0 + 10.0 * hot + 12.0 * base_green
    base_b = 108.0 + 96.0 * hot - 18.0 * base_green

    # ============ 3) 合成底层光柱 + 光座 ============
    # 光座优先，光柱叠在圆面及上方
    a = np.clip(base_a + base_green + col_a * (1.0 - 0.55 * disc), 0.0, 0.96)
    wa = np.where(a > 1e-4, (base_a + base_green) / np.maximum(a, 1e-4), 0.0)
    r = col_r * (1.0 - wa) + base_r * wa
    g = col_g * (1.0 - wa) + base_g * wa
    b = col_b * (1.0 - wa) + base_b * wa
    # 圆座外圈明显的荧光黄绿环
    gr = np.clip(base_green * 1.1, 0.0, 0.85)
    r = r * (1.0 - gr) + 150.0 * gr
    g = g * (1.0 - gr) + 255.0 * gr
    b = b * (1.0 - gr) + 72.0 * gr

    rgba = np.zeros((H2, W2, 4), dtype=np.uint8)
    rgba[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(g, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(a * 255.0, 0, 255).astype(np.uint8)
    img = Image.fromarray(rgba, "RGBA")

    # ============ 4) 中央 S 形烟雾火带 ============
    smoke = line_layer()
    for k, (amp, kf, w, alpha, col) in enumerate([
        (26, 1.0, 38, 0.86, (255, 222, 100)),
        (15, 1.45, 22, 0.72, (255, 242, 164)),
    ]):
        pts = []
        for i in range(90):
            t = i / 89.0
            y = BY - RY * 0.15 - t * (BY - TOP - RY * 0.15) * (0.94 if k == 0 else 0.8)
            hh = (BY - y) / (BY - TOP)
            x = CX + (amp * S * 0.85) * math.sin(hh * kf * 5.2 + phase * 1.2 + k * 1.7) \
                + 0.35 * amp * S * 0.4 * math.sin(hh * 11.0 - phase)
            pts.append((x, y))
        draw_glow_line(smoke, pts, w, col, alpha, blur=3.2, glow_scale=4.0, glow_alpha=0.45)
    smoke = smoke.filter(ImageFilter.GaussianBlur(4.0))
    img.alpha_composite(smoke)

    # ============ 5) 旋绕光丝（斜向回旋风带） ============
    swirl = line_layer()
    # 内圈螺旋光带：沿光柱高度绕行的正弦丝带
    for i in range(7):
        base_ph = i * 0.72 + phase * 1.0
        height = 0.55 + (i % 3) * 0.14 + 0.08 * math.sin(i * 2.1)
        amp = RX * (0.45 + 0.42 * ((i * 37) % 5) / 4.0)
        wob = 2.8 + (i % 4) * 0.95
        pts = []
        for k in range(70):
            t = k / 69.0
            hh = t * height
            y = BY - RY * 0.08 - hh * (BY - TOP)
            env = math.sin(min(1.0, t * 1.15) * math.pi * 0.92) ** 0.55
            x = CX + amp * env * math.sin(hh * 8.2 + base_ph) \
                + amp * 0.28 * math.sin(hh * 15.0 + base_ph * 0.7)
            pts.append((x, y))
        col = (255, 228, 104) if i % 3 else (204, 238, 88)
        alpha = 0.42 + 0.48 * ((i * 13) % 4) / 3.0
        draw_glow_line(swirl, pts, wob, col, alpha, blur=2.8, glow_scale=4.2, glow_alpha=0.72)

    # 底座外圈的大弧线（从圆环两侧甩出的光带）
    for i, (a0, a1, lift, w, alpha) in enumerate([
        (150, 395, 1.02, 9.0, 0.82),
        (20, 190, 0.94, 7.5, 0.68),
        (205, 330, 0.78, 5.0, 0.48),
    ]):
        pts = []
        for k in range(60):
            t = k / 59.0
            ang = math.radians(a0 + (a1 - a0) * t + fi * 5.0)
            rad = RX * (0.90 + 0.10 * math.sin(t * math.pi))
            x = CX + math.cos(ang) * rad
            y = BY - RY * 0.06 + math.sin(ang) * rad * 0.46 - lift * RY * 0.35 * math.sin(t * math.pi)
            pts.append((x, y))
        draw_glow_line(swirl, pts, w, (255, 230, 108), alpha, blur=3.8, glow_scale=4.6, glow_alpha=0.78)
    img.alpha_composite(swirl)

    # ============ 6) 竖向金色光束 ============
    rays = line_layer()
    for i in range(8):
        ox = (-0.62 + 1.24 * ((i * 0.37 + 0.11) % 1.0)) * RX
        top_h = 0.42 + 0.52 * ((i * 0.53 + 0.23) % 1.0)
        top_h *= 0.92 + 0.08 * math.sin(fi * 1.1 + i * 1.7)
        x0 = CX + ox
        y0 = BY - RY * 0.30
        y1 = BY - top_h * (BY - TOP)
        w = 1.8 + (i % 3) * 0.9
        alpha = 0.46 + 0.42 * ((i * 0.71) % 1.0)
        draw_glow_line(rays, [(x0, y0), (x0 + math.sin(i) * 3.0, y1)], w,
                       (255, 238, 120) if i % 2 else (214, 244, 96), alpha,
                       blur=1.6, glow_scale=2.6, glow_alpha=0.4)
    img.alpha_composite(rays)

    # ============ 7) 烘焙细碎光粒与亮点 ============
    dots = line_layer()
    dd = ImageDraw.Draw(dots)
    # 光柱内的细碎光粒
    for _ in range(170):
        hh = rng.random() ** 1.25 * 0.96
        y_c = BY - hh * (BY - TOP)
        rx_c = RX * (0.60 + 0.42 * (1.0 - hh) ** 0.55) * 0.86
        cx_c = CX + math.sin(hh * 5.0 + phase) * RX * 0.04
        x_c = cx_c + rng.uniform(-1, 1) * rx_c
        rad = rng.uniform(0.8, 1.9) * S
        alpha = int(255 * rng.uniform(0.22, 0.68))
        col = (255, 255, 224, alpha) if rng.random() < 0.5 else (255, 238, 140, alpha)
        dd.ellipse((x_c - rad, y_c - rad, x_c + rad, y_c + rad), fill=col)
    # 圆座上的亮点
    for _ in range(60):
        ang0 = rng.uniform(0, 2 * math.pi)
        rr0 = math.sqrt(rng.random()) * 0.98
        x_c = CX + math.cos(ang0) * rr0 * RX
        y_c = BY + math.sin(ang0) * rr0 * RY
        rad = rng.uniform(0.8, 2.1) * S
        alpha = int(255 * rng.uniform(0.3, 0.78))
        dd.ellipse((x_c - rad, y_c - rad, x_c + rad, y_c + rad), fill=(255, 255, 230, alpha))
    # 少量星芒
    for _ in range(8):
        hh = rng.random() * 0.9
        y_c = BY - hh * (BY - TOP)
        x_c = CX + rng.uniform(-0.8, 0.8) * RX * (0.7 - hh * 0.3)
        r1 = rng.uniform(4, 9) * S
        r2 = rng.uniform(1.2, 2.0) * S
        col = (255, 255, 238, int(255 * rng.uniform(0.45, 0.85)))
        dd.ellipse((x_c - r2, y_c - r2, x_c + r2, y_c + r2), fill=col)
        dd.line((x_c - r1, y_c, x_c + r1, y_c), fill=col, width=max(1, int(r2 * 0.55)))
        dd.line((x_c, y_c - r1, x_c, y_c + r1), fill=col, width=max(1, int(r2 * 0.55)))
    dots_glow = dots.filter(ImageFilter.GaussianBlur(2.4 * S))
    img.alpha_composite(dots_glow)
    img.alpha_composite(dots)

    return img.resize((W, H), Image.LANCZOS)


for fi in range(5):
    make_frame(fi).save(os.path.join(FX, "flame_%d.png" % fi))

# 柔光粒子贴图（动态粒子池）
PS = 64
yy, xx = np.mgrid[0:PS, 0:PS].astype(np.float32)
r = np.sqrt((xx - (PS - 1) / 2.0) ** 2 + (yy - (PS - 1) / 2.0) ** 2) / (PS * 0.5)
core = np.exp(-(r * 3.2) ** 2)
halo = np.exp(-(r * 1.7) ** 2) * 0.5
fall = np.clip(1.0 - r, 0.0, 1.0) ** 1.5
a = np.clip((core + halo) * fall, 0.0, 1.0)
rgba = np.zeros((PS, PS, 4), dtype=np.uint8)
rgba[..., 0] = 255
rgba[..., 1] = np.clip(234 + 21 * core, 0, 255).astype(np.uint8)
rgba[..., 2] = np.clip(132 + 123 * core, 0, 255).astype(np.uint8)
rgba[..., 3] = (a * 255).astype(np.uint8)
Image.fromarray(rgba, "RGBA").save(os.path.join(FX, "spark.png"))
print("original-style energy vortex flame (5 frames, 360x520) + spark generated ->", FX)
