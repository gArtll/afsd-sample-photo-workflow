"""俯视 3×4 参数矩阵（行：转速 200/300/400；列：F100–F400）。

做法：
- 每一道用 PS“选择主体”（逐道裁出后单独选，02_逐道选择主体.jsx）得到的蒙版抠出，去掉误选的红色手写字，
  放到浅灰背景 245 上（只换背景，不补画基板）。
- 每道单独做一次整体增益：沉积体亮度中值统一到 200，高光软压缩，降饱和；不做局部修饰。
- 比例：三张俯视各自用钢尺毫米刻度的频谱测 px/mm，统一缩放到最小的那个（只缩小不放大），
  所以矩阵里 12 道是同一比例，每格右下角 20 mm 比例尺。
  注意：钢尺平放在基板上，沉积体顶面比钢尺高几十毫米、离镜头更近，顶面在图上会略大于比例尺所示。
用法：python -I 03_俯视矩阵.py
"""
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
BG = 245
TARGET = 200                 # 沉积体亮度中值
KNEE = 225
RULER_BOX = {'200_俯视': (512, 300, 2420, 470), '300_俯视': (690, 2630, 2580, 2830), '400_俯视': (660, 2730, 2580, 2950)}
ROWS = ['200', '300', '400']
COLS = ['F100', 'F200', 'F300', 'F400']
ROW_LABEL = '转速 {} rpm'      # 单位按学长团队论文（Zhang 2026 等：rpm、mm/min）
COL_LABEL = '行进速度 {} mm/min'  # 列：行进速度（样品上写作 F100…F400）
LABEL_SIZE = 120
MARGIN = 40                  # 每格四周留白（px，统一比例后）
# 个别道“选择主体”连带选进了紧贴的钢尺上沿或基板上的笔迹：按 2 倍放大图读出的沉积体下边界截掉（源图 y 坐标）
CLIP_BELOW = {'300_F300': 2652, '400_F300': 2708, '200_F400': 3712}
SCALE_MM = 20
FONT_CN = 'C:/Windows/Fonts/simsun.ttc'
FONT_EN = 'C:/Windows/Fonts/times.ttf'


def imread(p, flag=cv2.IMREAD_COLOR):
    return cv2.imdecode(np.fromfile(str(p), np.uint8), flag)


def imwrite(p, img):
    cv2.imencode(Path(p).suffix, img)[1].tofile(str(p))


def px_per_mm(gray, box):
    """钢尺毫米刻度的空间频率（加窗 FFT + 抛物线插值）。"""
    x0, y0, x1, y1 = box
    g = gray[y0:y1, x0:x1].astype(np.float32)
    gx = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3))
    band = np.argsort(gx.mean(1))[-40:]
    prof = gx[band].mean(0)
    prof = prof - np.convolve(prof, np.ones(31) / 31, 'same')
    N = 1 << 16
    F = np.abs(np.fft.rfft(prof * np.hanning(len(prof)), N))
    fr = np.fft.rfftfreq(N)
    i = np.argmax(F * ((fr > 1 / 16) & (fr < 1 / 5)))
    a, b, c = F[i - 1], F[i], F[i + 1]
    f0 = fr[i] + 0.5 * (a - c) / (a - 2 * b + c) * (fr[1] - fr[0])
    return 1 / f0


def clean_mask(crop, m):
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    red = (((hsv[..., 0] < 14) | (hsv[..., 0] > 155)) & (hsv[..., 1] > 45)).astype(np.uint8)
    m = (m > 127).astype(np.uint8)
    m[cv2.dilate(red, np.ones((15, 15), np.uint8)) > 0] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    m = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    # 补洞：外围先补一圈 0 再从角上漫水，避免蒙版碰到图角时把整个背景当成“洞”
    ff = np.pad(m, 1) * 255
    cv2.floodFill(ff, np.zeros((ff.shape[0] + 2, ff.shape[1] + 2), np.uint8), (0, 0), 128)
    m[ff[1:-1, 1:-1] == 0] = 1
    # 蒙版贴着裁切框边的部分（框外还连着基板/钢尺）去掉
    m[:3, :] = 0; m[-3:, :] = 0; m[:, :3] = 0; m[:, -3:] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    m = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    return m


def tone(crop, m):
    f = crop.astype(np.float32)
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    f *= TARGET / np.median(g[m > 0])
    f = np.where(f > KNEE, KNEE + (255 - KNEE) * (1 - np.exp(-(f - KNEE) / (255 - KNEE))), f)
    hsv = cv2.cvtColor(np.clip(f, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] *= 0.5
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)


def text(img, xy, s, size, font=FONT_CN, anchor='la'):
    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    ImageDraw.Draw(pil).text(xy, s, fill=(0, 0, 0), font=ImageFont.truetype(font, size), anchor=anchor)
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def grid_labels(fig, rows, cols, LEFT, TOP, CW, CH, GAP):
    """矩阵图统一标注：上方一行行进速度、左侧一列转速，同字体同字号，分别对齐到各列/各行中心。"""
    for j, col in enumerate(cols):
        fig = text(fig, (LEFT + j * (CW + GAP) + CW // 2, TOP // 2), COL_LABEL.format(col.lstrip('F')),
                   LABEL_SIZE, FONT_CN, 'mm')
    for i, rpm in enumerate(rows):                      # 转速分两行写（“转速” / “200 rpm”），左列不必太宽
        cy = TOP + i * (CH + GAP) + CH // 2
        fig = text(fig, (LEFT // 2, cy - LABEL_SIZE * 0.6), '转速', LABEL_SIZE, FONT_CN, 'mm')
        fig = text(fig, (LEFT // 2, cy + LABEL_SIZE * 0.6), f'{rpm} rpm', LABEL_SIZE, FONT_EN, 'mm')
    return fig


def scale_bar(img, ppm, x_right, y_bottom):
    L = int(round(SCALE_MM * ppm))
    cv2.rectangle(img, (x_right - L, y_bottom - 18), (x_right, y_bottom), (0, 0, 0), -1)
    return text(img, (x_right - L // 2, y_bottom - 26), f'{SCALE_MM} mm', 80, FONT_EN, 'ms')


def main():
    boxes = re.findall(r'\["(\S+?)", "(\S+?)", (\d+), (\d+), (\d+), (\d+)\]',
                       (HERE / '俯视框.jsx').read_text(encoding='utf-8'))
    ppm = {}
    for src, box in RULER_BOX.items():
        ppm[src] = px_per_mm(cv2.cvtColor(imread(HERE / '源图' / f'{src}.png'), cv2.COLOR_BGR2GRAY), box)
    S = min(ppm.values())
    print('px/mm:', {k: round(v, 3) for k, v in ppm.items()}, '→ 统一到', round(S, 3))

    cells = {}
    cache = {}
    dims = {}
    for src, name, x0, y0, x1, y1 in boxes:
        x0, y0, x1, y1 = map(int, (x0, y0, x1, y1))
        if src not in cache:
            cache[src] = imread(HERE / '源图' / f'{src}.png')
        crop = cache[src][y0:y1, x0:x1]
        raw = imread(HERE / '蒙版' / '逐道' / f'{name}.png', cv2.IMREAD_GRAYSCALE)
        if name in CLIP_BELOW:
            raw[CLIP_BELOW[name] - y0:, :] = 0
        m = clean_mask(crop, raw)
        t = tone(crop, m)
        a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.8)[..., None]
        cut = np.clip(t * a + BG * (1 - a), 0, 255).astype(np.uint8)
        k = S / ppm[src]
        cut = cv2.resize(cut, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        mk = cv2.resize(m, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST)
        ys, xs = np.nonzero(mk)
        cells[name] = cut[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        dims[name] = dict(长_mm=round((xs.max() - xs.min()) / S, 1), 宽_mm=round((ys.max() - ys.min()) / S, 1))
        imwrite(HERE / '俯视单道' / f'{name}_俯视.png', cut) if (HERE / '俯视单道').exists() else None

    CW = max(c.shape[1] for c in cells.values()) + 2 * MARGIN
    CH = max(c.shape[0] for c in cells.values()) + 2 * MARGIN + 110         # 下方留出比例尺位置
    LEFT, TOP, GAP = 500, 190, 16
    W = LEFT + 4 * CW + 3 * GAP
    H = TOP + 3 * CH + 2 * GAP
    fig = np.full((H, W, 3), 255, np.uint8)
    for i, rpm in enumerate(ROWS):
        for j, col in enumerate(COLS):
            c = cells[f'{rpm}_{col}']
            cell = np.full((CH, CW, 3), BG, np.uint8)
            oy = (CH - 110 - c.shape[0]) // 2
            ox = (CW - c.shape[1]) // 2
            cell[oy:oy + c.shape[0], ox:ox + c.shape[1]] = c
            cell = scale_bar(cell, S, CW - 40, CH - 30)
            single = cell.copy()
            imwrite(HERE / '俯视单道' / f'{rpm}_{col}_俯视_格.png', single)
            Y, X = TOP + i * (CH + GAP), LEFT + j * (CW + GAP)
            fig[Y:Y + CH, X:X + CW] = cell
    fig = grid_labels(fig, ROWS, COLS, LEFT, TOP, CW, CH, GAP)
    imwrite(HERE / '图_俯视矩阵_3x4.png', fig)
    import json
    (HERE / '俯视尺寸.json').write_text(json.dumps(dims, ensure_ascii=False, indent=1), encoding='utf-8')
    print('矩阵', fig.shape[1], '×', fig.shape[0], '格', CW, '×', CH)


if __name__ == '__main__':
    (HERE / '俯视单道').mkdir(exist_ok=True)
    main()
