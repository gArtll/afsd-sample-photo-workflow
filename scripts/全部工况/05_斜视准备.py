"""200、400 组斜视图：为 PS 分层组装（06_斜视组装PSD.jsx，与 300 组 PS分层/03 同一做法）准备蒙版和参数。

输出到 斜视PS/<转速>/：蒙版_沉积体、蒙版_基板、蒙版_各道编号（1–4 = 画面自后往前）、蒙版_第k道、
选区_手写字、选区_油污点（空，污渍待人工标）、层_去油膜（= 原图）、蒙版_去油膜（空）、参数.jsx、各道.txt
用法：python -I 05_斜视准备.py
"""
import re
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent

# 画面自后（上）往前（下）的各道、各道顶边 y（按 0.29/0.24 倍网格读、在放大剖面上核对：后一道层纹侧壁与前一道顶面的交界）
# 斜视用照片。300 组用 ../单张PS分层/
# 已处理好的那张（161620），这里只准备 200、400 两组。200 照片从 F100 一侧拍（搅拌孔在右），400 从 F400 一侧拍。
# 各道顶边由该道蒙版顶边拟合（fit_top_edge），tops 只作记录。
GROUPS = {
    '200': dict(src='200_斜视', order=['F400', 'F300', 'F200', 'F100'], tops=[870, 1341, 1918, 2628],
                plate=[(505, 1095), (2665, 1095), (3010, 3900), (3010, 3925), (0, 3925), (0, 3610)],
                ruler=(444, 3584, 2918, 3840), base=3575),
    '400': dict(src='400_斜视', order=['F100', 'F200', 'F300', 'F400'], tops=[615, 1118, 1720, 2491],
                plate=[(164, 835), (2690, 835), (3072, 3470), (3072, 3535), (30, 3535)],
                ruler=(483, 3277, 2826, 3462), base=3277,
                # F300“选择主体”顶边混进后一道底部，拟合到 1680；放大剖面读出实际顶边约 1720
                fixed={'F300': (0.0, 1720.0)}),
}
BOXFILES = ['斜视框.jsx', '斜视视频框.jsx']


def fit_top_edge(m, fixed=None):
    """单道蒙版（局部坐标）顶边拟合直线 y = a x + b：取长度 15%–85% 段各列最上一个像素，
    三轮剔除离线 >8 px 的点。再用这条线修蒙版：线以上 3 px 外的误选去掉；中段（8%–92%）
    （15%–85%）线以下到该列蒙版最低点之间补满（“选择主体”漏选的顶面缺口）。"""
    xs = np.nonzero(m.any(0))[0]
    x0, x1 = xs.min(), xs.max()
    L = x1 - x0
    cols = np.arange(x0 + int(0.15 * L), x0 + int(0.85 * L))
    tops = np.array([np.argmax(m[:, c] > 0) for c in cols], float)
    keep = np.ones(len(cols), bool)
    for _ in range(3):
        a, b = np.polyfit(cols[keep], tops[keep], 1)
        keep = np.abs(tops - (a * cols + b)) < 8
    if fixed is not None:
        a, b = fixed
    h, w = m.shape
    yy = np.arange(h)[:, None]
    line = a * np.arange(w)[None, :] + b
    m = m.copy()
    m[yy < line - 3] = 0
    for c in range(x0 + int(0.15 * L), x0 + int(0.85 * L)):
        ys = np.nonzero(m[:, c])[0]
        if len(ys):
            m[max(0, int(round(a * c + b))):ys.max() + 1, c] = 1
    return m, a, b


def top_line(t, w):
    """各列的顶边 y（数组，长 w）。"""
    if isinstance(t, (tuple, list)):
        y600, y1400 = t
        return y600 + (np.arange(w) - 600) * (y1400 - y600) / 800.0
    return np.full(w, float(t))


def imread(p, flag=cv2.IMREAD_COLOR):
    return cv2.imdecode(np.fromfile(str(p), np.uint8), flag)


def imwrite(p, img):
    cv2.imencode(Path(p).suffix, img)[1].tofile(str(p))


def red_ink(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return (((hsv[..., 0] < 14) | (hsv[..., 0] > 155)) & (hsv[..., 1] > 45) & (hsv[..., 2] > 60)).astype(np.uint8)


def main():
    boxes = []
    for bf in BOXFILES:
        boxes += re.findall(r'\["(\S+?)", "(\S+?)", (\d+), (\d+), (\d+), (\d+)\]',
                            (HERE / bf).read_text(encoding='utf-8'))
    for rpm, G in GROUPS.items():
        out = HERE / '斜视PS' / rpm
        out.mkdir(parents=True, exist_ok=True)
        img = imread(HERE / '源图' / f"{G['src']}.png")
        h, w = img.shape[:2]
        ink = cv2.dilate(red_ink(img), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
        union = np.zeros((h, w), np.uint8)
        lines = {}
        for s, name, x0, y0, x1, y1 in boxes:
            if s != G['src']:
                continue
            x0, y0, x1, y1 = map(int, (x0, y0, x1, y1))
            m = (imread(HERE / '蒙版' / '逐道' / f'{name}.png', cv2.IMREAD_GRAYSCALE) > 127).astype(np.uint8)
            m[:3, :] = 0; m[-3:, :] = 0; m[:, :3] = 0; m[:, -3:] = 0
            n_, l_, st_, _ = cv2.connectedComponentsWithStats(m, 8)
            m = (l_ == 1 + np.argmax(st_[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
            f_ = name.split('_')[-1]
            fx = G.get('fixed', {}).get(f_)
            m, a, b = fit_top_edge(m, None if fx is None else (fx[0], fx[1] - y0 + fx[0] * x0))
            lines[name.split('_')[-1]] = (float(a), float(b + y0 - a * x0))      # 换成全图坐标
            union[y0:y1, x0:x1] |= m
        union[ink > 0] = 0
        rx0, ry0, rx1, ry1 = G['ruler']
        union[ry0:, :] = 0 if G['base'] <= ry0 else union[ry0:, :]
        union[G['base']:, :] = 0
        union = cv2.morphologyEx(union, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
        n, lab, st, _ = cv2.connectedComponentsWithStats(union, 8)
        dep = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 200000]).astype(np.uint8)
        ff = np.pad(dep, 1) * 255
        cv2.floodFill(ff, np.zeros((h + 4, w + 4), np.uint8), (0, 0), 128)
        dep[ff[1:-1, 1:-1] == 0] = 1

        label = np.zeros((h, w), np.uint8)
        yy = np.arange(h)[:, None]
        xx = np.arange(w)[None, :]
        for k, f in enumerate(G['order']):          # 各道顶边 = 该道自己拟合的顶边直线（前一道到此为止）
            a, b = lines[f]
            label[(yy >= a * xx + b - 3) & (dep > 0)] = k + 1
        import json
        (out / '各道顶边.json').write_text(json.dumps({f: dict(a=lines[f][0], b=lines[f][1],
            倾角_度=round(float(np.degrees(np.arctan(lines[f][0]))), 2)) for f in G['order']},
            ensure_ascii=False, indent=1), encoding='utf-8')

        poly = np.zeros((h, w), np.uint8)
        cv2.fillPoly(poly, [np.array(G['plate'], np.int32)], 1)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        platelike = ((hsv[..., 1] < 60) & (gray > 100)).astype(np.uint8) | ink   # 手写字处也算基板
        plate = (poly & platelike & (1 - dep)).astype(np.uint8)
        ruler = np.zeros((h, w), np.uint8)
        ruler[ry0:ry1, rx0:rx1] = 1
        plate |= (ruler & (1 - dep))
        plate = cv2.morphologyEx(plate, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        plate = cv2.morphologyEx(plate, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        plate = (plate & poly & (1 - dep)).astype(np.uint8)

        hand = (red_ink(img) & plate & (1 - ruler)).astype(np.uint8)
        hand = cv2.morphologyEx(hand, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        hand = cv2.dilate(hand, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))

        imwrite(out / '蒙版_沉积体.png', dep * 255)
        imwrite(out / '蒙版_基板.png', plate * 255)
        imwrite(out / '蒙版_各道编号.png', label)
        for k in range(1, 5):
            imwrite(out / f'蒙版_第{k}道.png', ((label == k) * 255).astype(np.uint8))
        imwrite(out / '选区_手写字.png', hand * 255)
        imwrite(out / '选区_油污点.png', np.zeros((h, w), np.uint8))
        imwrite(out / '层_去油膜.png', img)
        imwrite(out / '蒙版_去油膜.png', np.zeros((h, w), np.uint8))

        med = [float(np.median(gray[label == k])) for k in range(1, 5)]
        pmed = float(np.median(gray[plate > 0]))
        target = 172
        (out / '各道.txt').write_text('画面自后往前：' + ' '.join(G['order']) + '\n顶边 y：' +
                                     ' '.join(map(str, G['tops'])) + '\n原图各道中值：' +
                                     ' '.join(f'{m:.0f}' for m in med) + f'\n基板中值：{pmed:.0f}\n',
                                     encoding='utf-8')
        trk = ', '.join(f'[{m:.0f}, {target}]' for m in med)
        if not (out / '参数.jsx').exists():      # 已有（可能手调过）就不覆盖
          (out / '参数.jsx').write_text(f'''// 06_斜视组装PSD.jsx 读取的参数（与 300 组 PS分层/参数.jsx 同一套，各道补光按本图各道中值设）
var P = {{
    bg: 245,
    shadowAmount: 30, shadowTone: 45, shadowRadius: 90, highlightAmount: 8,
    track: [{trk}],
    depositCurve: [[0, 0], [64, 70], [172, 205], [230, 240], [255, 252]],
    depositSat: -45,
    plateCurve: [[0, 0], [{pmed:.0f}, 145], [255, 255]],
    plateSat: -40
}};
''', encoding='utf-8')
        print(rpm, '沉积体', int(dep.sum()), '基板', int(plate.sum()), '手写字', int(hand.sum()),
              '各道中值', [round(m) for m in med], '基板中值', round(pmed))


if __name__ == '__main__':
    main()
