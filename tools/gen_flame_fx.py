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

S = 3
W, H = 360, 520
OUT_SCALE = 1.5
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
    rx_y = RX * (0.64 + 0.34 * np.clip(1.0 - h, 0.0, 1.0) ** 0.55)
    u = (xx - CX) / rx_y - sway * (1.0 - h * 0.4)

    body_edge = 1.0 - smoothstep(0.50, 1.02, np.abs(u))
    # 内部烟雾状不均匀（随帧摆动）
    wisps = (0.62 + 0.20 * np.sin(u * 6.5 + h * 7.5 + phase * 1.2)
             + 0.11 * np.sin(u * 12.0 - h * 11.0 + phase * 1.7))
    vfade = (0.28 + 0.72 * np.clip(1.0 - h, 0.0, 1.0) ** 0.72) * (1.0 - smoothstep(0.86, 1.0, h))
    col_a = body_edge * wisps * vfade * above * 0.82
    # 中下部更亮一些
    lower = np.exp(-((h - 0.10) / 0.26) ** 2) * (1.0 - smoothstep(0.55, 1.02, np.abs(u)))
    col_a = np.clip(col_a + lower * 0.18 * above, 0.0, 0.82)

    # 颜色：外缘偏浅黄绿，内部暖金黄
    green_edge = smoothstep(0.30, 0.95, np.abs(u)) * above
    col_hot = np.clip(np.exp(-(np.abs(u) / 0.62) ** 2) * (1.0 - h) ** 1.15 * 1.25, 0.0, 1.0)
    col_r = 250.0 + 5.0 * col_hot
    col_g = 222.0 + 28.0 * col_hot - 6.0 * green_edge
    col_b = 78.0 + 108.0 * col_hot - 10.0 * green_edge

    # ============ 2) 贴合整个判定盘圆环的细亮环 + 极淡根部光（无绿色、无大范围光晕） ============
    # 细亮环正好压在判定盘外圈上：上下左右整圈都有特效
    ring = np.exp(-((rr - 0.98) / 0.034) ** 2)
    ring_glow = np.exp(-((rr - 0.96) / 0.095) ** 2) * 0.16
    # 环上 5 帧缓慢流动的亮段，让圆环有动态呼吸感
    ang = np.arctan2((yy - BY) / RY, (xx - CX) / RX)
    flow = 0.80 + 0.20 * np.sin(ang * 3.0 + fi * 1.26)
    disc = 1.0 - smoothstep(0.55, 0.90, rr)
    inner_glow = np.exp(-(rr / 0.58) ** 2)
    base_a = np.clip(disc * inner_glow * 0.10 + ring * 0.92 * flow + ring_glow, 0.0, 0.92)
    base_green = np.zeros_like(base_a)
    green_band = base_green
    hot = np.clip(ring * 0.55 + inner_glow * 0.35, 0.0, 1.0)
    base_r = np.full_like(base_a, 255.0)
    base_g = 226.0 + 16.0 * hot
    base_b = 124.0 + 88.0 * hot

    # ============ 3) 合成底层光柱 + 光座 ============
    # 光座优先，光柱叠在圆面及上方
    a = np.clip(base_a + base_green + col_a * (1.0 - 0.55 * disc), 0.0, 0.96)
    wa = np.where(a > 1e-4, (base_a + base_green) / np.maximum(a, 1e-4), 0.0)
    r = col_r * (1.0 - wa) + base_r * wa
    g = col_g * (1.0 - wa) + base_g * wa
    b = col_b * (1.0 - wa) + base_b * wa

    rgba = np.zeros((H2, W2, 4), dtype=np.uint8)
    rgba[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(g, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(a * 255.0, 0, 255).astype(np.uint8)
    img = Image.fromarray(rgba, "RGBA")

    # ============ 4) 中央 S 形烟雾火带 ============
    smoke = line_layer()
    for k, (amp, kf, w, alpha, col) in enumerate([
        (26, 1.0, 38, 0.82, (255, 224, 108)),
        (15, 1.45, 22, 0.68, (255, 244, 178)),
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
        col = (255, 230, 118) if i % 3 else (255, 246, 196)
        alpha = 0.42 + 0.48 * ((i * 13) % 4) / 3.0
        draw_glow_line(swirl, pts, wob, col, alpha, blur=2.8, glow_scale=4.2, glow_alpha=0.72)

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
                       (255, 238, 126) if i % 2 else (255, 248, 200), alpha,
                       blur=1.6, glow_scale=2.6, glow_alpha=0.4)
    img.alpha_composite(rays)

    # ============ 7) 烘焙细碎光粒与亮点 ============
    dots = line_layer()
    dd = ImageDraw.Draw(dots)
    # 光柱内的细碎光粒
    for _ in range(170):
        hh = rng.random() ** 1.25 * 0.96
        y_c = BY - hh * (BY - TOP)
        rx_c = RX * (0.64 + 0.34 * (1.0 - hh) ** 0.55) * 0.78
        cx_c = CX + math.sin(hh * 5.0 + phase) * RX * 0.04
        x_c = cx_c + rng.uniform(-1, 1) * rx_c
        rad = rng.uniform(0.8, 1.9) * S
        alpha = int(255 * rng.uniform(0.22, 0.68))
        col = (255, 255, 224, alpha) if rng.random() < 0.6 else (255, 236, 132, alpha)
        dd.ellipse((x_c - rad, y_c - rad, x_c + rad, y_c + rad), fill=col)
    # 圆座上的亮点
    for _ in range(80):
        ang0 = rng.uniform(0, 2 * math.pi)
        rr0 = math.sqrt(rng.random()) * 0.985
        x_c = CX + math.cos(ang0) * rr0 * RX
        y_c = BY + math.sin(ang0) * rr0 * RY
        rad = rng.uniform(0.8, 2.1) * S
        alpha = int(255 * rng.uniform(0.3, 0.78))
        dd.ellipse((x_c - rad, y_c - rad, x_c + rad, y_c + rad), fill=(255, 255, 230, alpha))
    # 贴合圆环整圈的细小光粒（下半圈同样有闪光）
    for _ in range(120):
        ang0 = rng.uniform(0, 2 * math.pi)
        rr0 = rng.uniform(0.955, 1.02)
        x_c = CX + math.cos(ang0) * rr0 * RX
        y_c = BY + math.sin(ang0) * rr0 * RY
        rad = rng.uniform(1.0, 2.4) * S
        alpha = int(255 * rng.uniform(0.55, 1.0))
        col2 = (255, 255, 236, alpha) if rng.random() < 0.65 else (255, 238, 150, alpha)
        dd.ellipse((x_c - rad, y_c - rad, x_c + rad, y_c + rad), fill=col2)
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

    return img.resize((int(W * OUT_SCALE), int(H * OUT_SCALE)), Image.LANCZOS)


for fi in range(5):
    make_frame(fi).save(os.path.join(FX, "flame_%d.png" % fi))

# 柔光粒子贴图（动态粒子池）
PS = 128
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

# 命中柔光（512 高清径向渐变，无硬边）
GS = 512
gy, gx = np.mgrid[0:GS, 0:GS].astype(np.float32)
gr = np.sqrt((gx - (GS - 1) / 2.0) ** 2 + (gy - (GS - 1) / 2.0) ** 2) / (GS * 0.5)
ga = np.clip(1.0 - gr, 0.0, 1.0) ** 2.2
garr = np.zeros((GS, GS, 4), dtype=np.uint8)
garr[..., 0] = 255
garr[..., 1] = 255
garr[..., 2] = 255
garr[..., 3] = (ga * 255).astype(np.uint8)
Image.fromarray(garr, "RGBA").save(os.path.join(FX, "glow.png"))

print("original-style energy vortex flame (5 frames, 360x520) + spark generated ->", FX)
