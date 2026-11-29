"""三组斜视图的单道裁图、比例尺与 3×4 拼图（列按 F100→F400）。

来源：
- 200：斜视PS/200/（照片 161903，从 F100 一侧拍，搅拌孔在右；自后往前 F400→F100，按 F 值重排。
  与 300/400 看到的是相对的两条长侧面，不镜像，图注需说明）
- 300：../单张PS分层/（照片 161620，从 F400 一侧拍）
- 400：斜视PS/400/（照片 161723，从 F400 一侧拍）

每道：按顶边水平裁切（不旋转），上沿到本道顶边以上 25 px，下沿到前一道顶边（最前一道到底边），
画框内其他道换背景 245。只裁不放大。

比例尺（斜视有透视，每格单独标，只表示该道长度方向、该道所在深度处的近似尺度）：
  照片里钢尺紧贴最前一道，钢尺毫米刻度测得 ppm_尺；最前一道取 ppm_尺；
  其余各道 ppm_k = ppm_尺 × (该道图上长 px / 最前道图上长 px) × (最前道实长 / 该道实长)，
  实长用俯视测得的长度（俯视尺寸.json；只用比值，俯视的透视放大互相抵消）。
用法：python -I 07_斜视单道与拼图.py
"""
import importlib.util
import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
_spec = importlib.util.spec_from_file_location('top', HERE / '03_俯视矩阵.py')
top = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(top)
_spec2 = importlib.util.spec_from_file_location('obl', HERE / '05_斜视准备.py')
obl = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(obl)
imread, imwrite, text, BG = top.imread, top.imwrite, top.text, top.BG
FS = ['F100', 'F200', 'F300', 'F400']
SIDE, TOP = 90, 25
PS300 = ROOT / '单张PS分层'

GROUPS = {
    '200': dict(img=HERE / '斜视PS' / '200' / '6003_转速200_斜视_PS导出.png', lab=HERE / '斜视PS' / '200' / '蒙版_各道编号.png',
                plate=HERE / '斜视PS' / '200' / '蒙版_基板.png',
                order=obl.GROUPS['200']['order'], ruler=obl.GROUPS['200']['ruler'],
                tops=obl.GROUPS['200']['tops'], base=obl.GROUPS['200']['base']),
    '300': dict(img=PS300 / '6003四道沉积_PS导出_整板.png', lab=PS300 / '蒙版_各道编号.png', plate=PS300 / '蒙版_基板.png',
                order=['F100', 'F200', 'F300', 'F400'], ruler=(430, 3260, 2600, 3450),
                tops=[625, 1106, 1702, 2430], base=3243),
    '400': dict(img=HERE / '斜视PS' / '400' / '6003_转速400_斜视_PS导出.png', lab=HERE / '斜视PS' / '400' / '蒙版_各道编号.png',
                plate=HERE / '斜视PS' / '400' / '蒙版_基板.png',
                order=obl.GROUPS['400']['order'], ruler=obl.GROUPS['400']['ruler'],
                tops=obl.GROUPS['400']['tops'], base=obl.GROUPS['400']['base']),
}


def track_angle(m):
    """该道（全图坐标蒙版）顶边倾角，度。"""
    ys, xs = np.nonzero(m)
    x0, y0 = xs.min(), ys.min()
    _, a, _ = obl.fit_top_edge(m[y0:ys.max() + 1, x0:xs.max() + 1].astype(np.uint8))
    return float(np.degrees(np.arctan(a)))


def panels_of(rpm, G, dims):
    full = imread(G['img'])
    lab = imread(G['lab'], cv2.IMREAD_GRAYSCALE)
    plate = (imread(G['plate'], cv2.IMREAD_GRAYSCALE) > 127).astype(np.float32)
    h, w = lab.shape
    ppm_ruler = top.px_per_mm(cv2.cvtColor(full, cv2.COLOR_BGR2GRAY), G['ruler'])
    out, Lpx = {}, {}
    for k, f in enumerate(G['order']):
        # 不旋转；上沿 = 本道顶边以上 TOP，下沿 = 前一道顶边（最前一道到底边），
        # 左右 = 本道外接框 ± SIDE；画框内其他道换背景 245，基板保留
        ys, xs = np.nonzero(lab == k + 1)
        Lpx[f] = xs.max() - xs.min()
        x0, x1 = max(0, xs.min() - SIDE), min(w, xs.max() + SIDE)
        y0 = max(0, G['tops'][k] - TOP)
        y1 = G['tops'][k + 1] if k < len(G['order']) - 1 else G['base']
        crop = full[y0:y1, x0:x1].astype(np.float32)
        other = ((lab[y0:y1, x0:x1] > 0) & (lab[y0:y1, x0:x1] != k + 1)).astype(np.float32)
        a = cv2.GaussianBlur(other, (0, 0), 1.5)[..., None]
        cell = crop * (1 - a) + BG * a
        # 本道顶边以下、沉积体两侧露出背景的地方（透视下底板边缘斜着靠近道端、底板上碎屑被排出蒙版留下的洞），
        # 用周围底板颜色平滑补齐；顶边以上保持原样
        pm = plate[y0:y1, x0:x1]
        trk = (lab[y0:y1, x0:x1] == k + 1).astype(np.float32)
        den = cv2.GaussianBlur(pm, (0, 0), 40)
        fillc = cv2.GaussianBlur(crop * pm[..., None], (0, 0), 40) / np.maximum(den, 1e-3)[..., None]
        fillc = np.where((den > 0.02)[..., None], fillc, np.median(crop[pm > 0], axis=0) if pm.any() else BG)
        need = np.zeros(pm.shape, np.float32)
        need[max(0, G['tops'][k] - y0):, :] = 1
        need *= (1 - np.clip(pm + trk + other, 0, 1))
        need = cv2.GaussianBlur(need, (0, 0), 1.5)[..., None]
        out[f] = np.clip(cell * (1 - need) + fillc * need, 0, 255).astype(np.uint8)
    front = G['order'][-1]
    ppm = {f: ppm_ruler * (Lpx[f] / Lpx[front]) * (dims[f'{rpm}_{front}']['长_mm'] / dims[f'{rpm}_{f}']['长_mm'])
           for f in G['order']}
    print(rpm, '钢尺 %.3f px/mm；各道' % ppm_ruler, {f: round(v, 3) for f, v in ppm.items()})
    return out, ppm


def main():
    dims = json.loads((HERE / '俯视尺寸.json').read_text(encoding='utf-8'))
    (HERE / '斜视单道').mkdir(exist_ok=True)
    allp, allppm = {}, {}
    for rpm, G in GROUPS.items():
        P, ppm = panels_of(rpm, G, dims)
        allp[rpm], allppm[rpm] = P, ppm
        for f in FS:
            pad = np.vstack([P[f], np.full((110, P[f].shape[1], 3), BG, np.uint8)])     # 比例尺放在图下方空白处
            imwrite(HERE / '斜视单道' / f'转速{rpm}_{f}.png', top.scale_bar(pad, ppm[f], pad.shape[1] - 40, pad.shape[0] - 30))

    # 3×4：每格统一缩到同一宽度（只缩小），比例尺按缩放后的 px/mm 画在格内右下角
    CW = min(p.shape[1] for P in allp.values() for p in P.values())
    cells, cppm = {}, {}
    for r, P in allp.items():
        for f, p in P.items():
            k = CW / p.shape[1]
            cells[(r, f)] = cv2.resize(p, (CW, round(p.shape[0] * k)), interpolation=cv2.INTER_AREA)
            cppm[(r, f)] = allppm[r][f] * k
    CH = max(c.shape[0] for c in cells.values()) + 110
    LEFT, TOPM, GAP = 500, 190, 16
    fig = np.full((TOPM + 3 * CH + 2 * GAP, LEFT + 4 * CW + 3 * GAP, 3), 255, np.uint8)
    for i, rpm in enumerate(GROUPS):
        for j, f in enumerate(FS):
            c = cells[(rpm, f)]
            Y, X = TOPM + i * (CH + GAP), LEFT + j * (CW + GAP)
            cell = np.full((CH, CW, 3), BG, np.uint8)
            oy = (CH - 110 - c.shape[0]) // 2
            cell[oy:oy + c.shape[0]] = c
            cell = top.scale_bar(cell, cppm[(rpm, f)], CW - 40, CH - 30)
            fig[Y:Y + CH, X:X + CW] = cell
    fig = top.grid_labels(fig, list(GROUPS), FS, LEFT, TOPM, CW, CH, GAP)
    imwrite(HERE / '图_斜视矩阵_3x4.png', fig)
    print('斜视矩阵', fig.shape[1], '×', fig.shape[0])


if __name__ == '__main__':
    main()
