#!/usr/bin/env python3
"""乐动时代风格：立体半透明粒子光焰特效贴图（5 帧）。

参考用户实拍图：命中时以判定盘为底的整圆发光底座（圆与判定盘贴图重合），
从圆面向上喷起体积感光柱/火焰，黄绿外焰 + 金黄主体 + 近白热芯，
半透明、带细碎光粒；底部是完整椭圆/圆而非平面的半截火焰。
生成：
  assets/fx/flame_0..4.png   320x460 立体光柱+完整圆形光座
  assets/fx/spark.png        64x64  柔光粒子（动态粒子池使用）
"""
import os

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FX = os.path.join(ROOT, "assets", "fx")
os.makedirs(FX, exist_ok=True)

W, H = 320, 460
CX = 160.0
BY = 326.0       # 光座圆心 y（对应判定盘圆心）
RX = 120.0       # 光座半径（贴图内径 240px -> 游戏里与判定盘等大，完整圆形）
RY = 120.0       # 正圆光座（与判定盘圆形贴图重合）
TOP = 16.0


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def make_frame(fi, seed):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    phase = fi * 1.18

    # ---------- 1) 完整圆形光座（与判定盘重合） ----------
    dx = (xx - CX) / RX
    dy = (yy - BY) / RY
    rr = np.sqrt(dx * dx + dy * dy)
    disc = 1.0 - smoothstep(0.72, 1.06, rr)
    # 中心热、边缘环亮，形成"能量圆盘"立体底座
    center_glow = np.exp(-(rr / 0.55) ** 2)
    rim = np.exp(-((rr - 0.94) / 0.07) ** 2)
    pulse = 0.94 + 0.06 * np.sin(fi * 1.3)
    base_a = np.clip(disc * (0.06 + 0.08 * center_glow + 0.55 * rim) * pulse, 0.0, 0.80)
    base_hot = np.clip(0.35 + 0.55 * center_glow + 0.25 * rim, 0.0, 1.0)

    # ---------- 2) 向上喷发的体积光柱/火焰 ----------
    h = np.clip((BY - yy) / (BY - TOP), 0.0, 1.0)
    active = smoothstep(0.0, 0.045, h)  # 只取 BY 以上
    # 光柱向上略收窄 + 摆动
    cx_shift = 9.0 * np.sin(h * 5.2 + phase) + 4.5 * np.sin(h * 11.0 + phase * 1.7)
    rx_y = RX * (0.58 + 0.42 * np.clip(1.0 - h, 0.0, 1.0) ** 0.55)
    u = (xx - (CX + cx_shift)) / rx_y

    edge = 1.0 - smoothstep(0.46, 1.04, np.abs(u))
    # 多条随高度游走的火舌/流光，制造体积层次
    s1 = np.sin(u * 7.5 + h * 8.5 + phase)
    s2 = np.sin(u * 3.6 - h * 12.0 + phase * 1.4)
    s3 = np.sin(u * 15.0 + h * 19.0 + phase * 0.6)
    streak = 0.60 + 0.22 * s1 * s2 + 0.11 * s3
    # 几股独立上升的火舌（不同宽度/高度）
    tongues = 0.0
    for k, (ox, hw, top_h, wig) in enumerate([
        (-0.46, 0.24, 0.78, 0.10), (0.44, 0.26, 0.86, 0.12),
        (-0.14, 0.30, 0.98, 0.08), (0.20, 0.26, 0.92, 0.09),
    ]):
        u0 = ox + wig * np.sin(h * (7.5 + k * 1.4) + phase + k * 1.6)
        w = np.exp(-((u - u0) / hw) ** 2)
        fade = np.clip((top_h - h) / (top_h * 0.42), 0.0, 1.0)
        tongues = np.maximum(tongues, w * fade)
    vertical_fade = (0.46 + 0.54 * np.clip(1.0 - h, 0.0, 1.0) ** 0.55)
    top_soft = 1.0 - smoothstep(0.90, 1.0, h)
    plume_a = edge * (0.30 * streak + 0.80 * np.clip(tongues, 0.0, 1.0)) * vertical_fade * top_soft * active * 1.4
    # 底部与圆座衔接处加强（从整个圆面起燃的感觉）
    join = np.exp(-(h / 0.16) ** 2) * (1.0 - smoothstep(0.55, 1.0, np.abs(u)))
    plume_a = np.clip(plume_a + join * 0.36, 0.0, 0.96)

    plume_hot = np.clip(
        np.exp(-(u / 0.58) ** 2) * (1.0 - h) ** 1.0 * 1.45 + join * 0.45, 0.0, 1.0)
    plume_green = np.clip(smoothstep(0.45, 1.0, np.abs(u)) * 0.55, 0.0, 1.0)

    # ---------- 3) 合成：叠加圆座 + 光柱 ----------
    a = 1.0 - (1.0 - base_a) * (1.0 - plume_a)
    w_base = base_a / np.maximum(base_a + plume_a, 1e-5)
    # 颜色（黄绿外焰 -> 金黄 -> 近白热芯）
    pr = 246.0 - 12.0 * plume_green
    pg = 220.0 + 28.0 * plume_hot + 14.0 * plume_green
    pb = 26.0 + 172.0 * plume_hot + 30.0 * plume_green
    br = 255.0
    bgc = 228.0 + 18.0 * base_hot
    bb = 66.0 + 108.0 * base_hot
    r = pr * (1.0 - w_base) + br * w_base
    g = pg * (1.0 - w_base) + bgc * w_base
    b = pb * (1.0 - w_base) + bb * w_base

    rgba = np.zeros((H, W, 4), dtype=np.float32)
    rgba[..., 0] = r
    rgba[..., 1] = g
    rgba[..., 2] = b
    rgba[..., 3] = np.clip(a * 255.0, 0, 255)

    # ---------- 4) 烘焙细碎光粒（让光柱内部有粒子层次） ----------
    rng = np.random.default_rng(seed)
    dots = np.zeros((H, W), dtype=np.float32)
    for _ in range(240):
        hh = rng.random() ** 1.25 * 0.95
        yy_c = BY - hh * (BY - TOP)
        rx_c = RX * (0.58 + 0.42 * (1.0 - hh) ** 0.55) * 0.82
        cx_c = CX + 9.0 * np.sin(hh * 5.2 + phase) + 4.5 * np.sin(hh * 11.0 + phase * 1.7)
        xx_c = cx_c + rng.uniform(-1.0, 1.0) * rx_c
        rad = rng.uniform(1.0, 3.0)
        x0, x1 = int(max(0, xx_c - rad * 3)), int(min(W, xx_c + rad * 3 + 1))
        y0, y1 = int(max(0, yy_c - rad * 3)), int(min(H, yy_c + rad * 3 + 1))
        if x1 <= x0 or y1 <= y0:
            continue
        gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d2 = ((gx - xx_c) ** 2 + (gy - yy_c) ** 2) / (rad * rad)
        glow = np.exp(-d2 * 3.2) * rng.uniform(0.35, 0.85)
        dots[y0:y1, x0:x1] = np.maximum(dots[y0:y1, x0:x1], glow)
    # 圆座上也撒少量白色光点
    for _ in range(36):
        ang = rng.uniform(0, 2 * np.pi)
        rad0 = np.sqrt(rng.random()) * 0.9
        xx_c = CX + np.cos(ang) * rad0 * RX
        yy_c = BY + np.sin(ang) * rad0 * RY
        rad = rng.uniform(0.8, 2.2)
        x0, x1 = int(max(0, xx_c - rad * 3)), int(min(W, xx_c + rad * 3 + 1))
        y0, y1 = int(max(0, yy_c - rad * 3)), int(min(H, yy_c + rad * 3 + 1))
        if x1 <= x0 or y1 <= y0:
            continue
        gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d2 = ((gx - xx_c) ** 2 + (gy - yy_c) ** 2) / (rad * rad)
        glow = np.exp(-d2 * 3.0) * rng.uniform(0.4, 0.9)
        dots[y0:y1, x0:x1] = np.maximum(dots[y0:y1, x0:x1], glow)

    rgba[..., 0] = np.clip(rgba[..., 0] + 80.0 * dots, 0, 255)
    rgba[..., 1] = np.clip(rgba[..., 1] + 75.0 * dots, 0, 255)
    rgba[..., 2] = np.clip(rgba[..., 2] + 95.0 * dots, 0, 255)
    rgba[..., 3] = np.clip(np.maximum(rgba[..., 3], dots * 230.0), 0, 255)
    return Image.fromarray(rgba.astype(np.uint8), "RGBA")


for fi in range(5):
    make_frame(fi, 20261220 + fi * 17).save(os.path.join(FX, "flame_%d.png" % fi))

# 柔光粒子贴图（动态粒子池）
S = 64
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
r = np.sqrt((xx - (S - 1) / 2.0) ** 2 + (yy - (S - 1) / 2.0) ** 2) / (S * 0.5)
core = np.exp(-(r * 3.2) ** 2)
halo = np.exp(-(r * 1.7) ** 2) * 0.5
fall = np.clip(1.0 - r, 0.0, 1.0) ** 1.5
a = np.clip((core + halo) * fall, 0.0, 1.0)
rgba = np.zeros((S, S, 4), dtype=np.uint8)
rgba[..., 0] = 255
rgba[..., 1] = np.clip(232 + 23 * core, 0, 255).astype(np.uint8)
rgba[..., 2] = np.clip(128 + 127 * core, 0, 255).astype(np.uint8)
rgba[..., 3] = (a * 255).astype(np.uint8)
Image.fromarray(rgba, "RGBA").save(os.path.join(FX, "spark.png"))
print("3D volumetric particle flame (5 frames) + spark generated ->", FX)
