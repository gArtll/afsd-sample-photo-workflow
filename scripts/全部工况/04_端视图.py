"""端视（尾端正视）图：三行分别为转速 200/300/400，每行四道从左到右 F400、F300、F200、F100（实拍排列，
三组拍摄方向一致，均从收尾端看）。

- 200 组用视频第 117 帧（照片里 F100 被画框截掉一部分）；视频帧没有尺子，比例这样定：
  在 200 组端视照片里用竖放钢尺测出 F200 的宽和高（mm），再量视频帧里同一道的像素宽高，二者之比即视频帧 px/mm。
- 300/400 组用照片，保留竖放钢尺；px/mm 由钢尺毫米刻度频谱测得。
- 三行统一缩放到同一 px/mm（取最小值，只缩小），每行右下 20 mm 比例尺。
- 抠图：各道用 PS“选择主体”（逐道裁出后单独选）；保留基板一条和钢尺，其余换成背景 245。
用法：python -I 04_端视图.py
"""
import re
from pathlib import Path

import cv2
import numpy as np

import importlib.util
HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('top', HERE / '03_俯视矩阵.py')
top = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(top)
imread, imwrite, text, clean_mask, tone = top.imread, top.imwrite, top.text, top.clean_mask, top.tone
BG = top.BG

ROWS = [('200', '200_端视_视频帧117'), ('300', '300_端视'), ('400', '400_端视')]
ORDER = ['F400', 'F300', 'F200', 'F100']                  # 画面从左到右
# 竖放钢尺刻度区（测 px/mm 用）与钢尺整体范围（保留进图里），x0, y0, x1, y1
RULER_TICKS = {'200_端视': (2930, 1050, 3120, 1750), '300_端视': (2935, 1100, 3140, 1800), '400_端视': (3110, 1080, 3200, 1700)}
RULER_KEEP = {'300_端视': (2885, 0, 3180, 2000), '400_端视': (2955, 0, 3205, 2000)}
# 基板可见范围：y 从后缘到前端面下沿、x 左右端（按 0.42/0.39 倍网格读）；其内按“低饱和、不太暗”取基板像素，
# 后方立着的黑盒、红盒等自动排除。端视图带上整块底板
PLATE_ROWS = {'200_端视_视频帧117': (1145, 1405, 110, 3595), '300_端视': (1700, 2008, 140, 4096),
              '400_端视': (1583, 1893, 140, 4096)}


def px_per_mm_vertical(gray, box):
    x0, y0, x1, y1 = box
    g = gray[y0:y1, x0:x1].astype(np.float32)
    gy = np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
    band = np.argsort(gy.mean(0))[-25:]
    prof = gy[:, band].mean(1)
    prof = prof - np.convolve(prof, np.ones(31) / 31, 'same')
    N = 1 << 16
    F = np.abs(np.fft.rfft(prof * np.hanning(len(prof)), N))
    fr = np.fft.rfftfreq(N)
    i = np.argmax(F * ((fr > 1 / 25) & (fr < 1 / 5)))
    a, b, c = F[i - 1], F[i], F[i + 1]
    return 1 / (fr[i] + 0.5 * (a - c) / (a - 2 * b + c) * (fr[1] - fr[0]))


def load_masks(boxes, src):
    """该源图上各道的全图坐标蒙版，dict 名→(m, box)。"""
    img = imread(HERE / '源图' / f'{src}.png')
    out = {}
    for s, name, x0, y0, x1, y1 in boxes:
        if s != src:
            continue
        x0, y0, x1, y1 = map(int, (x0, y0, x1, y1))
        crop = img[y0:y1, x0:x1]
        m = clean_mask(crop, imread(HERE / '蒙版' / '逐道' / f'{name}.png', cv2.IMREAD_GRAYSCALE))
        full = np.zeros(img.shape[:2], np.uint8)
        full[y0:y1, x0:x1] = m
        out[name] = full
    return img, out


CAL_BOXES = [('200_端视', '200端照片_F400', '40', '950', '1180', '1900'),
             ('200_端视', '200端照片_F300', '1200', '950', '1950', '1900'),
             ('200_端视', '200端照片_F200', '2200', '950', '2900', '1900')]   # 02d_端视照片标定.jsx 的框


def mid_center(m):
    """端面在 25%–60% 高度处各行左右边中点的平均 x。"""
    ys = np.nonzero(m)[0]
    t, b = ys.min(), ys.max()
    cs = []
    for f in np.linspace(0.25, 0.6, 8):
        xs = np.where(m[int(t + f * (b - t))])[0]
        cs.append((xs.min() + xs.max()) / 2)
    return float(np.mean(cs))


def bbox(m):
    ys, xs = np.nonzero(m)
    return xs.min(), ys.min(), xs.max(), ys.max()


def plate_front(gray, x0, x1, y_from):
    """沉积体底部以下第一处明显变暗（基板前缘→深色台面）的行。"""
    prof = np.median(gray[y_from:, x0:x1], axis=1)
    idx = np.where(prof < 95)[0]
    return y_from + (idx[0] if len(idx) else 120)


def main():
    boxes = re.findall(r'\["(\S+?)", "(\S+?)", (\d+), (\d+), (\d+), (\d+)\]',
                       (HERE / '端视框.jsx').read_text(encoding='utf-8'))
    ppm = {}
    for src in ('300_端视', '400_端视', '200_端视'):
        g = cv2.cvtColor(imread(HERE / '源图' / f'{src}.png'), cv2.COLOR_BGR2GRAY)
        ppm[src] = px_per_mm_vertical(g, RULER_TICKS[src])
    # 视频帧比例：同一组（200）照片与视频帧里，F400→F200、F300→F200 两道端面中心距之比
    # （端面在同一深度，比用宽、高稳：宽高受拍摄角度和底部飞边影响，宽度比 0.67–0.74 不一致）
    _, mp = load_masks(CAL_BOXES, '200_端视')
    _, mv = load_masks(boxes, '200_端视_视频帧117')
    cp = {n[-4:]: mid_center(m) for n, m in mp.items()}
    cv_ = {f: mid_center(mv[f'200端_{f}']) for f in ('F400', 'F300', 'F200')}
    ratios = [(cv_['F200'] - cv_[a]) / (cp['F200'] - cp[a]) for a in ('F400', 'F300')]
    ppm['200_端视_视频帧117'] = ppm['200_端视'] * float(np.mean(ratios))
    print('视频帧/照片 中心距比', [round(r, 4) for r in ratios], '→ 视频帧 px/mm %.3f' % ppm['200_端视_视频帧117'])
    S = min(ppm[s] for _, s in ROWS)
    print('px/mm:', {k: round(v, 3) for k, v in ppm.items()}, '→ 统一到', round(S, 3))

    cells = {}
    (HERE / '端视单道').mkdir(exist_ok=True)
    for rpm, src in ROWS:
        img, ms = load_masks(boxes, src)
        names = [f'{rpm}端_{f}' for f in ORDER]
        dep = np.zeros(img.shape[:2], np.uint8)
        toned = img.astype(np.float32).copy()
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] *= 0.5
        toned = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)   # 基板、钢尺：只降饱和
        for n in names:
            m = ms[n] & (1 - dep)
            x0, y0, x1, y1 = bbox(m)
            sub = (slice(y0, y1 + 1), slice(x0, x1 + 1))
            t = tone(img[sub], m[sub])
            toned[sub] = np.where(m[sub][..., None] > 0, t, toned[sub])
            dep |= m
        xs0, ys0, xs1, ys1 = bbox(dep)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        py0, py1, px0, px1 = PLATE_ROWS[src]
        hsv0 = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        plate = np.zeros(gray.shape, np.uint8)
        plate[py0:py1, px0:px1] = 1
        plate &= ((hsv0[..., 1] < 60) & (gray > 100)).astype(np.uint8)
        plate = cv2.morphologyEx(plate, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
        plate = cv2.morphologyEx(plate, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))
        n_, l_, st_, _ = cv2.connectedComponentsWithStats(plate, 8)
        plate = (l_ == 1 + np.argmax(st_[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
        # 颜色判据只用来定每一行基板的左右端；行内整段填满（前端面较暗，按颜色会被抠成锯齿），
        # 沉积体底部以下若某行几乎没取到（前端面），沿用上一行的左右端
        base_y = int(np.percentile(np.nonzero(dep)[0], 99.5))
        span = None
        rows_ = []
        for y in range(py0, py1):
            xs_ = np.nonzero(plate[y] | dep[y])[0]
            ok = len(xs_) > 0 and (span is None or xs_.max() - xs_.min() > 0.6 * (span[1] - span[0]))
            if ok:
                span = (xs_.min(), xs_.max())
            elif span is None or y < base_y:
                continue
            rows_.append((y, span[0], span[1]))
        ys_ = np.array([r[0] for r in rows_])
        Ls = np.array([r[1] for r in rows_], np.float32)
        Rs = np.array([r[2] for r in rows_], np.float32)
        Ls = cv2.medianBlur(Ls.reshape(-1, 1), 5).ravel() if len(Ls) < 5 else             np.array([np.median(Ls[max(0, i - 20):i + 21]) for i in range(len(Ls))])      # 左右端沿行方向中值平滑
        Rs = np.array([np.median(Rs[max(0, i - 20):i + 21]) for i in range(len(Rs))])
        low = ys_ >= base_y                                    # 沉积体底部以下到前端面：矩形，左右端取一致
        if low.any():
            Ls[low], Rs[low] = Ls[low].min(), Rs[low].max()
        full = np.zeros_like(plate)
        for y, l, r in zip(ys_, Ls.astype(int), Rs.astype(int)):
            full[y, l:r + 1] = 1
        plate = full
        yf = py1
        y0c, y1c = max(0, ys0 - 70), yf + 10
        k = S / ppm[src]
        # 整板一张（无文字，备用）：沉积体 + 整块底板 + 钢尺
        keep = dep | plate
        if src in RULER_KEEP:
            rx0, _, rx1, _ = RULER_KEEP[src]
            keep[ys0 - 60:yf, rx0:rx1] = 1
        a = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 0.8)[..., None]
        comp = np.clip(toned * a + BG * (1 - a), 0, 255).astype(np.uint8)
        x0c, x1c = max(px0, xs0 - 250), min(px1, xs1 + 250)
        if src in RULER_KEEP:
            x1c = max(x1c, RULER_KEEP[src][2] + 40)
        whole = cv2.resize(comp[y0c:y1c, x0c:x1c], None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        imwrite(HERE / f'端视_{rpm}_整板.png', top.scale_bar(whole, S, whole.shape[1] - 40, whole.shape[0] - 25))
        # 3×4 网格用：每道一格 = 该道 + 它下方那段底板（其他道、钢尺换背景）
        for n, f in zip(names, ORDER):
            m = ms[n]
            bx0, _, bx1, _ = bbox(m)
            keep = m | (plate & (1 - dep))                 # 其他道扣掉（底板蒙版在沉积体那几行是整行填满的）
            if src in RULER_KEEP:                          # 格内保留竖放钢尺（挡住的底板无法补，保留实物更真实）
                rx0, _, rx1, _ = RULER_KEEP[src]
                keep[ys0 - 60:yf, rx0:rx1] = 1
                keep[:, rx0:rx1] &= (1 - (dep & (1 - m)))[:, rx0:rx1]
            cx0, cx1 = max(px0, bx0 - 180), min(px1, bx1 + 180)
            a = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 0.8)[..., None]
            comp = np.clip(toned * a + BG * (1 - a), 0, 255).astype(np.uint8)
            cells[(rpm, f)] = cv2.resize(comp[y0c:y1c, cx0:cx1], None, fx=k, fy=k, interpolation=cv2.INTER_AREA)

    # 3×4：行=转速，列=行进速度 100→400（与俯视、斜视矩阵同一排法与标注）；同一比例 S，每格右下 20 mm 比例尺
    FS = ['F100', 'F200', 'F300', 'F400']
    CW = max(c.shape[1] for c in cells.values()) + 60
    CH = max(c.shape[0] for c in cells.values()) + 110
    LEFT, TOPM, GAP = 500, 190, 16
    fig = np.full((TOPM + 3 * CH + 2 * GAP, LEFT + 4 * CW + 3 * GAP, 3), 255, np.uint8)
    for i, (rpm, _) in enumerate(ROWS):
        for j, f in enumerate(FS):
            c = cells[(rpm, f)]
            cell = np.full((CH, CW, 3), BG, np.uint8)
            oy, ox = CH - 110 - c.shape[0], (CW - c.shape[1]) // 2           # 底板对齐到同一高度
            cell[oy:oy + c.shape[0], ox:ox + c.shape[1]] = c
            cell = top.scale_bar(cell, S, CW - 40, CH - 30)
            Y, X = TOPM + i * (CH + GAP), LEFT + j * (CW + GAP)
            fig[Y:Y + CH, X:X + CW] = cell
            imwrite(HERE / '端视单道' / f'转速{rpm}_{f}.png', cell)
    fig = top.grid_labels(fig, [r for r, _ in ROWS], FS, LEFT, TOPM, CW, CH, GAP)
    imwrite(HERE / '图_端视矩阵_3x4.png', fig)
    print('端视矩阵', fig.shape[1], '×', fig.shape[0])


if __name__ == '__main__':
    main()
