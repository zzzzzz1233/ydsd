#!/usr/bin/env python3
"""像素风火焰 4 帧（参考《乐动时代》命中时从判定盘中心向上升起的黄色火焰）。

低分辨率 64x96 逐像素绘制后用 NEAREST 放大到 128x192，保持硬边像素块：
  - 深色像素描边
  - 橙红外焰 / 亮黄主体 / 浅黄焰心
  - 4 帧火舌高度与摆动逐帧变化，形成向上跃升的循环
输出 assets/fx/flame_0..3.png
"""
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FX = os.path.join(ROOT, "assets", "fx")
os.makedirs(FX, exist_ok=True)

LW, LH = 64, 96
BASE_Y = LH - 1  # 火焰底部画到贴图最底边，由判定盘盖住，避免出现截断平边


def silhouette_top(tongues, base_half=25, base_dome=15):
    top = np.full(LW, BASE_Y, dtype=np.float32)
    xs = np.arange(LW, dtype=np.float32)
    # 底部圆润火座
    for x in range(LW):
        d = abs(x - 32.0) / base_half
        if d < 1.0:
            top[x] = BASE_Y - base_dome * (1.0 - d * d) ** 0.5
    # 火舌
    for cx, hw, h in tongues:
        for x in range(LW):
            d = abs(x - cx) / hw
            if d < 1.0:
                t = BASE_Y - h * (1.0 - d ** 1.6) ** 0.85
                if t < top[x]:
                    top[x] = t
    return top


def build_mask(top, scale_h=1.0, scale_w=1.0, center=32.0, max_y=BASE_Y):
    mask = np.zeros((LH, LW), dtype=bool)
    for x in range(LW):
        # 宽度收窄：按离中心距离缩放对应高度
        cx = center + (x - center) / max(0.01, scale_w)
        xi = int(round(cx))
        if xi < 0 or xi >= LW:
            continue
        t = BASE_Y - (BASE_Y - top[xi]) * scale_h
        y0 = max(0, int(np.floor(t)))
        # 火焰底部做成圆弧收口，避免露出平直的截断边
        d = abs(x - 32.0) / 25.0
        y1 = BASE_Y - int(round(10.0 * min(1.0, d) ** 4))
        y1 = min(LH - 1, min(max_y, y1))
        if y1 >= y0:
            mask[y0:y1 + 1, x] = True
    return mask


def dilate(mask, r=1):
    out = mask.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx == 0 and dy == 0:
                continue
            sh = np.zeros_like(mask)
            ys = slice(max(0, dy), LH + min(0, dy))
            xs = slice(max(0, dx), LW + min(0, dx))
            srcy = slice(max(0, -dy), LH + min(0, -dy))
            srcx = slice(max(0, -dx), LW + min(0, -dx))
            sh[ys, xs] = mask[srcy, srcx]
            out |= sh
    return out


# 每帧火舌参数：(中心x, 半宽, 高度)
FRAMES = [
    [(32, 12, 72), (19, 8, 44), (45, 8, 50), (10, 6, 26), (54, 6, 30)],
    [(33, 12, 80), (20, 8, 52), (44, 8, 40), (9, 6, 32), (55, 6, 22)],
    [(31, 12, 66), (18, 8, 54), (46, 8, 46), (11, 6, 34), (53, 6, 28)],
    [(32, 12, 78), (21, 8, 40), (45, 8, 56), (10, 6, 24), (54, 6, 34)],
]

OUTLINE = (24, 14, 6, 255)
OUTER = (255, 104, 12, 255)
MAIN = (255, 214, 0, 255)
CORE = (255, 249, 172, 255)

for fi, tongues in enumerate(FRAMES):
    top = silhouette_top(tongues)
    outer = build_mask(top, 1.0, 1.0)
    main = build_mask(top, 0.80, 0.86) & outer
    core = build_mask(top, 0.55, 0.62) & main
    outline = dilate(outer, 2) & (~outer)

    # 像素画布
    arr = np.zeros((LH, LW, 4), dtype=np.uint8)
    arr[outline] = OUTLINE
    arr[outer] = OUTER
    arr[main] = MAIN
    arr[core] = CORE

    # 零散火星像素（向上飘）
    sparks = {
        0: [(26, 14, 2), (40, 8, 2)],
        1: [(24, 6, 2), (41, 16, 2), (34, 4, 1)],
        2: [(22, 10, 2), (43, 6, 2), (30, 2, 1)],
        3: [(27, 4, 2), (39, 10, 2), (46, 18, 1)],
    }[fi]
    for sx, sy, ss in sparks:
        arr[sy:sy + ss, sx:sx + ss] = MAIN if ss > 1 else OUTER

    img = Image.fromarray(arr, "RGBA").resize((128, 192), Image.NEAREST)
    img.save(os.path.join(FX, "flame_%d.png" % fi))
print("pixel flames generated ->", FX)