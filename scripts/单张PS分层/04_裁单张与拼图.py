"""第 4 步：从 PS 导出的整板图裁出 (a)–(d) 单道图和竖排拼图。

- 只裁切，不放大；画框内其他道的像素换成背景灰（按 蒙版_各道编号.png，1.5 px 羽化），
  基板和本道保持 PS 导出的样子。
- 拼图把四张统一缩小到最窄那张的宽度（只缩不放），各道离镜头远近不同，拼图里尺寸不可互比。
用法：python -I 04_裁单张与拼图.py
"""
import importlib.util
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('prep', HERE / '02_生成蒙版与修补层.py')
prep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(prep)

BG = 245
FONT = 'C:/Windows/Fonts/timesbd.ttf'
SIDE, TOP, BOTTOM = 90, 25, 30          # 单张图在本道外接框外留的边（px，原图尺度）
BAR = 150                               # 标签条高度
FONT_SIZE = 110


def label_bar(img, text):
    bar = np.full((BAR, img.shape[1], 3), BG, np.uint8)
    out = np.vstack([bar, img])
    pil = Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB))
    ImageDraw.Draw(pil).text((35, 18), text, fill=(0, 0, 0), font=ImageFont.truetype(FONT, FONT_SIZE))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def main():
    full = prep.imread(HERE / '6003四道沉积_PS导出_整板.png')
    lab = prep.imread(HERE / '蒙版_各道编号.png', cv2.IMREAD_GRAYSCALE)
    h, w = lab.shape
    panels = []
    for k in range(4):
        x0, x1 = prep.TRACK_X[k]
        y0 = prep.TRACK_TOP[k] - TOP
        if k == 3:
            y1 = prep.TRACK_BASE[k]                               # 第四道下方是钢尺，不入画
        else:                                                     # 下边到下一道顶边为止，不把下一道圈进来
            y1 = prep.TRACK_TOP[k + 1]
        x0, x1, y0, y1 = max(0, x0 - SIDE), min(w, x1 + SIDE), max(0, y0), min(h, y1)
        crop = full[y0:y1, x0:x1].astype(np.float32)
        other = ((lab[y0:y1, x0:x1] > 0) & (lab[y0:y1, x0:x1] != k + 1)).astype(np.float32)
        a = cv2.GaussianBlur(other, (0, 0), 1.5)[..., None]
        crop = crop * (1 - a) + BG * a
        p = label_bar(np.clip(crop, 0, 255).astype(np.uint8), f'({"abcd"[k]})')
        prep.imwrite(HERE / f'6003四道沉积_PS导出_({"abcd"[k]})第{k + 1}道.png', p)
        panels.append(p)
        print(f'({"abcd"[k]}) {p.shape[1]}×{p.shape[0]}')
    W = min(p.shape[1] for p in panels)
    rows = []
    for p in panels:
        rows.append(cv2.resize(p, (W, round(p.shape[0] * W / p.shape[1])), interpolation=cv2.INTER_AREA))
        rows.append(np.full((40, W, 3), 255, np.uint8))
    prep.imwrite(HERE / '6003四道沉积_PS导出_abcd拼图.png', np.vstack(rows[:-1]))
    print('拼图宽', W)


if __name__ == '__main__':
    main()
