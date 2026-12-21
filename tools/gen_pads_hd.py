#!/usr/bin/env python3
"""生成高清平滑判定盘贴图（参考乐动时代原版圆环比例）。

外观（由外到内）：厚的纯黑外圆环 -> 白色圆环 -> 黑色内圆 -> 白色圆点。
使用高分辨率 SDF 抗锯齿 + LANCZOS 降采样，边缘光滑无锯齿。
输出：assets/orig/pads/pad_idle.png、pad_press.png（1024x1024 RGBA）
"""
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAD_DIR = os.path.join(ROOT, "assets", "orig", "pads")
os.makedirs(PAD_DIR, exist_ok=True)

OUT = 1024
SS = 2
N = OUT * SS
R = N * 0.4975  # 圆盘外半径（留极窄边距）
BLACK = (4, 4, 4)
WHITE = (255, 255, 255)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def make_pad(dot_r, black_inner_r, white_outer_r):
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    cx = (N - 1) / 2.0
    rr = np.sqrt((xx - cx) ** 2 + (yy - cx) ** 2) / R
    aa = 1.35 / R  # ~1.35px 抗锯齿过渡

    def ring(r0, r1):
        return smoothstep(r0 - aa, r0 + aa, rr) * (1.0 - smoothstep(r1 - aa, r1 + aa, rr))

    a_outer_black = ring(white_outer_r, 1.0)
    a_white_ring = ring(black_inner_r, white_outer_r)
    a_inner_black = ring(dot_r, black_inner_r)
    a_white_dot = 1.0 - smoothstep(dot_r - aa, dot_r + aa, rr)

    rgb = np.zeros((N, N, 3), dtype=np.float32)
    alpha = np.zeros((N, N), dtype=np.float32)
    # 从外到内逐层覆盖
    for mask, col in [
        (a_outer_black, BLACK),
        (a_white_ring, WHITE),
        (a_inner_black, BLACK),
        (a_white_dot, WHITE),
    ]:
        m = np.clip(mask, 0.0, 1.0)
        for c in range(3):
            rgb[..., c] = rgb[..., c] * (1.0 - m) + col[c] * m
        alpha = np.maximum(alpha, m)

    rgba = np.zeros((N, N, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA").resize((OUT, OUT), Image.LANCZOS)


# 待机：厚黑外环(0.70~1.0) / 白环(0.45~0.70) / 黑内圆(0.125~0.45) / 白点(0~0.125)
make_pad(dot_r=0.125, black_inner_r=0.45, white_outer_r=0.70).save(
    os.path.join(PAD_DIR, "pad_idle.png"))
# 按下：白环略微加粗提亮，仍是纯黑白
make_pad(dot_r=0.150, black_inner_r=0.435, white_outer_r=0.725).save(
    os.path.join(PAD_DIR, "pad_press.png"))
print("HD pads generated ->", PAD_DIR)
