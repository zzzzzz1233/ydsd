#!/usr/bin/env python3
"""乐动时代风格高分辨率像素火焰 5 帧。

参考《乐动时代》命中判定盘时在盘面正上方升起的金黄色卡通火焰：
  - 逻辑像素 96x144，2x NEAREST 输出 192x288（比旧版 64x96 细腻，但保留清晰像素块）
  - 5 帧火舌摇摆/跃升循环
  - 深色像素描边 + 橙红外焰 + 金黄主体 + 浅黄焰心
  - 底部为圆弧收口，不出现被截断的平底横线
输出 assets/fx/flame_0..4.png
"""
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FX = os.path.join(ROOT, "assets", "fx")
os.makedirs(FX, exist_ok=True)

LW, LH = 96, 144
CX = 48.0
BASE_Y = 138
BASE_HALF = 25.0

OUTLINE = (24, 12, 4, 255)
OUTER = (255, 108, 6, 255)
MAIN = (255, 207, 0, 255)
CORE = (255, 246, 150, 255)
HOT = (255, 255, 228, 255)

# 每帧 7 条火舌：(中心x偏移, 半宽, 高度)
FRAMES = [
    [(0, 12, 92), (-10, 8, 68), (10, 8, 74), (-19, 7, 46), (19, 7, 52), (-27, 5, 28), (27, 5, 32)],
    [(1, 12, 100), (-11, 8, 78), (9, 8, 62), (-20, 7, 54), (18, 7, 44), (-28, 5, 34), (26, 5, 26)],
    [(-1, 12, 86), (-9, 8, 80), (11, 8, 70), (-18, 7, 60), (20, 7, 54), (-26, 5, 40), (28, 5, 30)],
    [(0, 12, 98), (-12, 8, 62), (8, 8, 84), (-20, 7, 44), (17, 7, 58), (-27, 5, 26), (27, 5, 38)],
    [(1, 12, 90), (-9, 8, 72), (12, 8, 78), (-18, 7, 52), (21, 7, 48), (-25, 5, 36), (29, 5, 34)],
]

SPARKS = [
    [(-18, 20, 2), (17, 14, 2), (-4, 4, 1)],
    [(-22, 12, 2), (20, 20, 2), (5, 2, 1), (-10, 30, 1)],
    [(-16, 8, 2), (22, 10, 2), (-24, 28, 1), (8, 3, 1)],
    [(-20, 16, 2), (16, 6, 2), (24, 26, 1)],
    [(-14, 6, 2), (21, 14, 2), (-3, 2, 1), (12, 26, 1)],
]


def top_profile(tongues, height_scale=1.0, width_scale=1.0):
    """按火舌返回每一列的最高点 y。"""
    top = np.full(LW, BASE_Y, dtype=np.float32)
    # 底部圆润火座
    for x in range(LW):
        dx = abs(x - CX)
        if dx < BASE_HALF:
            top[x] = BASE_Y - 20.0 * (1.0 - (dx / BASE_HALF) ** 2) ** 0.5
    # 火舌
    for ox, hw0, h0 in tongues:
        cx = CX + ox
        hw = hw0 * width_scale
        h = h0 * height_scale
        for x in range(LW):
            d = abs(x - cx) / hw
            if d < 1.0:
                t = BASE_Y - h * (1.0 - d ** 1.45) ** 0.9
                if t < top[x]:
                    top[x] = t
    return top


def build_mask(top, height_scale=1.0, width_scale=1.0):
    mask = np.zeros((LH, LW), dtype=bool)
    for x in range(LW):
        dx = abs(x - CX)
        if dx > BASE_HALF * width_scale:
            continue
        t = BASE_Y - (BASE_Y - top[x]) * height_scale
        y0 = max(0, int(np.floor(t)))
        # 圆弧底部：越靠两侧底边越高，避免平直截断线
        d = min(1.0, abs(x - CX) / (BASE_HALF * width_scale))
        y1 = BASE_Y - int(round(16.0 * d ** 4))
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


for fi, tongues in enumerate(FRAMES):
    top_outer = top_profile(tongues, 1.0, 1.0)
    top_main = top_profile(tongues, 0.84, 0.86)
    top_core = top_profile(tongues, 0.60, 0.64)
    top_hot = top_profile(tongues, 0.38, 0.42)

    outer = build_mask(top_outer, 1.0, 1.0)
    main = build_mask(top_main, 1.0, 1.0) & outer
    core = build_mask(top_core, 1.0, 1.0) & outer
    hot = build_mask(top_hot, 1.0, 1.0) & outer
    outline = dilate(outer, 1) & (~outer)

    arr = np.zeros((LH, LW, 4), dtype=np.uint8)
    arr[outline] = OUTLINE
    arr[outer] = OUTER
    arr[main] = MAIN
    arr[core] = CORE
    arr[hot] = HOT

    # 像素火星
    for sx, sy, ss in SPARKS[fi]:
        px = int(CX + sx)
        if 0 <= px < LW and 0 <= sy < LH:
            arr[sy:sy + ss, px:px + ss] = MAIN if ss > 1 else OUTER

    img = Image.fromarray(arr, "RGBA").resize((LW * 2, LH * 2), Image.NEAREST)
    img.save(os.path.join(FX, "flame_%d.png" % fi))

# 清理旧的第 5 帧以后残留（如有）
for old in range(len(FRAMES), 8):
    p = os.path.join(FX, "flame_%d.png" % old)
    if os.path.exists(p):
        os.remove(p)

print("hi-res pixel flames generated (5 frames) ->", FX)