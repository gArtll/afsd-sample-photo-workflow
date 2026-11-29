"""斜视图分组排版：每个转速一张竖排图 (a)–(d)（行进速度 100→400），再把三组左右拼成一张。

版式：
- 每格背景统一是底板：沉积体周围 BAND px 内保留真实底板（含飞边），更外面和画框内其他道
  都用周围底板颜色平滑铺满（归一化高斯卷积外推），不出现白色背景、底板大小不一；
- 12 格同一尺寸：宽统一缩放到 W（只缩小），高不足的在上方用铺底色补齐，底边对齐
  （后排各道底部被前一道挡住，下沿即遮挡线）；
- 每格上方一条标签条：分组图左写 (a)–(d)，右放 20 mm 比例尺；合成图只放比例尺，
  文字在顶端一行（转速）和左侧一列（行进速度）。
取图、裁切和比例尺换算同 07_斜视单道与拼图.py。
用法：python -I 08_斜视分组排版.py
"""
import importlib.util
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('s07', HERE / '07_斜视单道与拼图.py')
s07 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s07)
top, imread, imwrite, text = s07.top, s07.imread, s07.imwrite, s07.text
FS = ['F100', 'F200', 'F300', 'F400']
SIDE, TOPM, BAND = 110, 70, 30       # 左右边距、顶边上方边距、保留真实底板的宽度（原图 px）
BAR = 130                            # 标签条高
LBL = 100                            # 字号


def panel(rpm, G, k, f, full, lab, plate):
    h, w = lab.shape
    ys, xs = np.nonzero(lab == k + 1)
    x0, x1 = max(0, xs.min() - SIDE), min(w, xs.max() + SIDE)
    y0 = max(0, G['tops'][k] - TOPM)
    y1 = G['tops'][k + 1] if k < len(G['order']) - 1 else G['base']
    crop = full[y0:y1, x0:x1].astype(np.float32)
    trk = (lab[y0:y1, x0:x1] == k + 1).astype(np.uint8)
    pm = plate[y0:y1, x0:x1].astype(np.float32) * (1 - (lab[y0:y1, x0:x1] > 0))   # 真实底板（扣掉所有道）
    src = pm.copy()
    src[:max(0, G['tops'][k] - y0), :] = 0     # 取色只用本道顶边以下（两侧）的底板，避免把后排道底部当底板
    med = np.median(crop[src > 0], axis=0)
    fillc = np.broadcast_to(med, crop.shape).astype(np.float32).copy()
    for sg in (500, 150, 40):                  # 由粗到细逐级外推，远处平滑过渡到整体底色
        d = cv2.GaussianBlur(src, (0, 0), sg)
        f_ = cv2.GaussianBlur(crop * src[..., None], (0, 0), sg) / np.maximum(d, 1e-4)[..., None]
        wgt = np.clip(d / 0.3, 0, 1)[..., None]
        fillc = f_ * wgt + fillc * (1 - wgt)
    near = cv2.dilate(trk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * BAND + 1, 2 * BAND + 1)))
    keep = np.clip(trk + near * pm, 0, 1)                 # 本道 + 周围 BAND 内的真实底板
    a = cv2.GaussianBlur(keep, (0, 0), 6)[..., None]      # 真实底板与铺底色之间软过渡
    a = np.maximum(a, trk[..., None].astype(np.float32))  # 沉积体本身不羽化
    out = np.clip(crop * a + fillc * (1 - a), 0, 255).astype(np.uint8)
    return out, fillc


def main():
    import json
    dims = json.loads((HERE / '俯视尺寸.json').read_text(encoding='utf-8'))
    raw, ppm, fills = {}, {}, {}
    for rpm, G in s07.GROUPS.items():
        full = imread(G['img'])
        lab = imread(G['lab'], cv2.IMREAD_GRAYSCALE)
        plate = imread(G['plate'], cv2.IMREAD_GRAYSCALE) > 127
        _, pp = s07.panels_of(rpm, G, dims)                 # 只用它算各道 px/mm
        for k, f in enumerate(G['order']):
            raw[(rpm, f)], fills[(rpm, f)] = panel(rpm, G, k, f, full, lab, plate)
            ppm[(rpm, f)] = pp[f]

    W = min(p.shape[1] for p in raw.values())
    cells, cppm = {}, {}
    for key, p in raw.items():
        s = W / p.shape[1]
        cells[key] = cv2.resize(p, (W, round(p.shape[0] * s)), interpolation=cv2.INTER_AREA)
        cppm[key] = ppm[key] * s
    H = max(c.shape[0] for c in cells.values())
    for key, c in cells.items():                          # 上方用顶行铺底色补到同一高度（顶行全是铺底色）
        if c.shape[0] < H:
            topfill = cv2.GaussianBlur(c[:8].astype(np.float32), (0, 0), 3).mean(0, keepdims=True)
            pad = np.repeat(topfill, H - c.shape[0], axis=0).astype(np.uint8)
            cells[key] = np.vstack([pad, c])

    def with_bar(key, letter=None):
        bar = np.full((BAR, W, 3), top.BG, np.uint8)
        bar = top.scale_bar(bar, cppm[key], W - 40, BAR - 28)
        if letter:
            bar = text(bar, (30, BAR // 2), letter, LBL, 'C:/Windows/Fonts/timesbd.ttf', 'lm')
        return np.vstack([bar, cells[key]])

    GAP = 30
    (HERE / '斜视分组').mkdir(exist_ok=True)
    cols = {}
    for rpm in s07.GROUPS:
        stack = []
        for j, f in enumerate(FS):
            stack += [with_bar((rpm, f), f'({"abcd"[j]})'), np.full((GAP, W, 3), 255, np.uint8)]
        imwrite(HERE / '斜视分组' / f'图_斜视_转速{rpm}_abcd.png', np.vstack(stack[:-1]))
        cols[rpm] = [with_bar((rpm, f)) for f in FS]

    # 合成：三组左右并排；顶端一行写转速，左侧一列写行进速度
    CH = BAR + H
    LEFT, TOPH, CG = 720, 190, 30
    fig = np.full((TOPH + 4 * CH + 3 * GAP, LEFT + 3 * W + 2 * CG, 3), 255, np.uint8)
    for i, rpm in enumerate(s07.GROUPS):
        X = LEFT + i * (W + CG)
        for j in range(4):
            Y = TOPH + j * (CH + GAP)
            fig[Y:Y + CH, X:X + W] = cols[rpm][j]
        fig = text(fig, (X + W // 2, TOPH // 2), top.ROW_LABEL.format(rpm), top.LABEL_SIZE, top.FONT_CN, 'mm')
    for j, f in enumerate(FS):
        cy = TOPH + j * (CH + GAP) + CH // 2
        fig = text(fig, (LEFT // 2, cy - top.LABEL_SIZE * 0.6), '行进速度', top.LABEL_SIZE, top.FONT_CN, 'mm')
        fig = text(fig, (LEFT // 2, cy + top.LABEL_SIZE * 0.6), f'{f[1:]} mm/min', top.LABEL_SIZE, top.FONT_EN, 'mm')
    imwrite(HERE / '图_斜视_三组合并.png', fig)
    print('单格', W, '×', H, '合并图', fig.shape[1], '×', fig.shape[0])


if __name__ == '__main__':
    main()
