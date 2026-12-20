#!/usr/bin/env python3
"""乐动时代风格：半透明光粒火焰特效贴图。

参考原版命中反馈：按压判定盘中心升起半透明黄白色光焰（没有硬描边、不是像素块），
外圈柔和发光，中心高亮，边缘自然透明淡出；配合游戏内的光粒粒子一起呈现。
生成：
  assets/fx/flame_0..4.png  320x480 5 帧柔光火焰
  assets/fx/spark.png       64x64 柔光粒子
"""
import os

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FX = os.path.join(ROOT, "assets", "fx")
os.makedirs(FX, exist_ok=True)

W, H = 320, 480
CX = W / 2.0
BASE_Y = 430.0
BASE_HALF = 108.0

# 每帧火舌：(x偏移, 半宽, 高度)
FRAMES = [
    [(0, 44, 372), (-30, 26, 268), (34, 28, 292), (-62, 20, 186), (66, 20, 204), (-86, 15, 116), (88, 15, 130)],
    [(3, 44, 396), (-33, 26, 300), (30, 28, 250), (-64, 20, 212), (62, 20, 176), (-88, 15, 134), (84, 15, 108)],
    [(-2, 44, 352), (-28, 26, 312), (36, 28, 276), (-60, 20, 232), (68, 20, 214), (-84, 15, 154), (90, 15, 122)],
    [(0, 44, 388), (-36, 26, 246), (28, 28, 328), (-64, 20, 176), (60, 20, 228), (-88, 15, 108), (86, 15, 150)],
    [(2, 44, 366), (-30, 26, 284), (38, 28, 308), (-62, 20, 206), (66, 20, 192), (-82, 15, 140), (92, 15, 132)],
]


def make_flame(tongues):
    top = np.full(W, BASE_Y, dtype=np.float32)
    for x in range(W):
        dx = abs(x - CX)
        if dx < BASE_HALF:
            # 底部圆弧光座
            top[x] = BASE_Y - 92.0 * (1.0 - (dx / BASE_HALF) ** 2) ** 0.55
    for ox, hw, h in tongues:
        hw = hw * 1.22
        c = CX + ox * 1.12
        for x in range(W):
            d = abs(x - c) / float(hw)
            if d < 1.0:
                t = BASE_Y - h * (1.0 - d ** 1.5) ** 0.95
                if t < top[x]:
                    top[x] = t
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # 圆弧底部边界：两侧抬起
    dd = np.clip(np.abs(xx - CX) / BASE_HALF, 0.0, 1.0)
    bottom = BASE_Y - 56.0 * dd ** 3.0
    mask = ((yy >= top[None, :]) & (yy <= bottom) & (np.abs(xx - CX) <= BASE_HALF)).astype(np.float32)

    alpha_img = Image.fromarray((mask * 255).astype(np.uint8), "L")
    core = np.asarray(alpha_img.filter(ImageFilter.GaussianBlur(3.6)), dtype=np.float32) / 255.0
    mid = np.asarray(alpha_img.filter(ImageFilter.GaussianBlur(9.0)), dtype=np.float32) / 255.0
    halo = np.asarray(alpha_img.filter(ImageFilter.GaussianBlur(24.0)), dtype=np.float32) / 255.0

    # 纵向淡出：火舌尖端柔化；底部边缘淡出，不出现实心圆盘感
    v = np.clip((BASE_Y - yy) / 420.0, 0.0, 1.0)
    tip_fade = np.clip((BASE_Y - yy) / 55.0, 0.0, 1.0)
    ddx = np.clip(np.abs(xx - CX) / BASE_HALF, 0.0, 1.0)
    soft_bottom = np.clip((bottom - yy) / 30.0, 0.0, 1.0)
    # 中心热区：只在盘心上方一小块，不要整片发白
    nx = (xx - CX) / 46.0
    ny = (yy - (BASE_Y - 70.0)) / 140.0
    hot = np.exp(-(nx * nx + ny * ny)) * 0.9
    # 火舌内部亮条
    streak = np.exp(-((xx - CX) / 30.0) ** 2) * np.clip((BASE_Y - yy) / 360.0, 0.0, 1.0)

    a = core * 0.46 + mid * 0.26 + halo * 0.34
    a *= np.clip(0.25 + 0.75 * tip_fade, 0.0, 1.0)
    a *= np.clip(0.15 + 0.85 * soft_bottom, 0.0, 1.0)
    a *= np.clip(1.0 - 0.18 * ddx, 0.0, 1.0)
    a = np.clip(a, 0.0, 0.74)

    r = 255.0 * np.ones_like(a)
    g = 180.0 + 58.0 * np.clip(streak * 0.7 + hot, 0.0, 1.0) + 10.0 * v
    b = 22.0 + 135.0 * np.clip(hot * 1.2 + streak * 0.25 - 0.05, 0.0, 1.0)
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(g, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(a * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


for fi, tongues in enumerate(FRAMES):
    make_flame(tongues).save(os.path.join(FX, "flame_%d.png" % fi))

# 柔光粒子：白色亮芯 + 暖黄外晕
S = 64
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
r = np.sqrt((xx - (S - 1) / 2.0) ** 2 + (yy - (S - 1) / 2.0) ** 2) / (S * 0.5)
core = np.exp(-(r * 3.2) ** 2)
halo = np.exp(-(r * 1.5) ** 2) * 0.55
fall = np.clip(1.0 - r, 0.0, 1.0) ** 1.6
a = np.clip((core + halo) * fall, 0.0, 1.0)
rgba = np.zeros((S, S, 4), dtype=np.uint8)
rgba[..., 0] = 255
rgba[..., 1] = np.clip(226 + 29 * core, 0, 255).astype(np.uint8)
rgba[..., 2] = np.clip(120 + 135 * core, 0, 255).astype(np.uint8)
rgba[..., 3] = (a * 255).astype(np.uint8)
Image.fromarray(rgba, "RGBA").save(os.path.join(FX, "spark.png"))

print("soft translucent flame (5 frames) + spark generated ->", FX)