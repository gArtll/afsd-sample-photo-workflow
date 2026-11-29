"""第 2 步：为 Photoshop 分层 PSD 准备蒙版、选区和修补层（全部按手机原图 3072×4096 坐标）。

输入：../6003四道沉积_手机原图_3072x4096.jpg、ps_选择主体蒙版.png（第 1 步 PS“选择主体”导出）
输出（本目录）：
  蒙版_沉积体.png   PS 选择主体 ∩ 各道外接框，去掉钢尺、手写字误选
  蒙版_基板.png     基板多边形 ∪ 钢尺，去掉沉积体
  蒙版_各道编号.png 0=非沉积体，1–4=第几道（单张图裁切用）
  选区_手写字.png   基板上的红色记号笔字（PS 里用“内容识别填充”去掉）
  选区_油污点.png   沉积体顶面上的深色点状污迹（PS 内容识别填充）
  层_去油膜.png     原图 + 大片灰暗油膜的低频提亮（复用 去油污提亮_四道沉积.py 的 lift_smudges，
                    在半分辨率上算、只把平滑的亮度修正量放大回原尺寸，纹理保持原图）
  蒙版_去油膜.png   去油膜层实际改动的位置
用法：python -I 02_生成蒙版与修补层.py
"""
import importlib.util
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
_spec = importlib.util.spec_from_file_location('base', ROOT / '去油污提亮_四道沉积.py')
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

# ---- 手机原图坐标（逐行/逐列亮度跳变和 0.6 倍网格放大图读取）----
PLATE = np.array([[458, 868], [2604, 868], [3072, 3244], [3072, 3542], [0, 3542], [0, 2700]], np.int32)
RULER_TOP = 3243                      # 钢尺上缘；其下的“选择主体”区域都算钢尺/基板前缘
# 各道：外接框 x0, x1；顶边 y（后一道顶边即前一道的遮挡线）；底边 y
TRACK_X = [(530, 2460), (425, 2560), (290, 2670), (130, 2815)]
# 顶边按逐列亮度剖面定：前一道底部阴影暗线之后、本道顶面亮边起点（x=700/1500/2300 三处一致）
TRACK_TOP = [625, 1106, 1702, 2430]
TRACK_BASE = [1106, 1700, 2428, 3243]
# 去油污用的区域（全分辨率）：顶面/侧壁 (y0, y1, x0, x1)，起始搅拌孔 (cx, cy, r)
# 顶面上沿取到各道真实顶边（TRACK_TOP）以上十几 px，后缘亮带上的油污也要覆盖
TRACKS_FULL = [
    dict(top=(630, 800, 560, 2420), side=(800, 1110, 560, 2400), hole=(697, 718, 145)),
    dict(top=(1092, 1340, 440, 2530), side=(1340, 1690, 450, 2520), hole=(617, 1283, 185)),
    dict(top=(1688, 1920, 320, 2640), side=(1920, 2430, 330, 2630), hole=(483, 1858, 180)),
    dict(top=(2414, 2780, 150, 2790), side=(2780, 3225, 170, 2780), hole=(333, 2633, 210)),
]


# 人工逐个标出的较大、较淡的油污/记号笔痕（全分辨率坐标，椭圆：cx, cy, 半轴 ax, ay）。
# 自动检测只抓得到深色小点；这些淡灰污渍和顶面自然的暗反光带亮度接近，自动区分不可靠。
# 各道右端的白色刮痕、起始搅拌孔边缘属于表面形貌，不列入。
MANUAL_STAINS = [
    # 第 1 道顶面后缘两处记号笔痕
    (1283, 664, 26, 18), (1667, 676, 22, 14),
    # 第 2 道顶面黑色记号笔痕
    (1290, 1158, 32, 42),
    # 第 4 道顶面：后缘两处灰色油渍（第一处带一条向下的拖痕）、右侧黑点及灰晕、几处小污点
    (1200, 2448, 52, 30), (1235, 2500, 16, 38), (1722, 2437, 30, 20), (1785, 2490, 26, 15), (1083, 2440, 16, 10),
    (2335, 2475, 72, 38), (2240, 2566, 18, 16), (1270, 2727, 22, 10), (1003, 2680, 9, 9),
]


def imread(p, flag=cv2.IMREAD_COLOR):
    return cv2.imdecode(np.fromfile(str(p), np.uint8), flag)


def imwrite(p, img):
    cv2.imencode('.png', img)[1].tofile(str(p))


def red_ink(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return (((hsv[..., 0] < 14) | (hsv[..., 0] > 155)) & (hsv[..., 1] > 45) & (hsv[..., 2] > 60)).astype(np.uint8)


def main():
    img = imread(ROOT / '6003四道沉积_手机原图_3072x4096.jpg')
    h, w = img.shape[:2]
    subj = (imread(HERE / 'ps_选择主体蒙版.png', cv2.IMREAD_GRAYSCALE) > 127).astype(np.uint8)

    # ---- 沉积体蒙版 ----
    boxes = np.zeros((h, w), np.uint8)
    for (x0, x1), y0, y1 in zip(TRACK_X, TRACK_TOP, TRACK_BASE):
        boxes[max(0, y0 - 40):y1 + 40, max(0, x0 - 25):x1 + 25] = 1   # 上下各外扩 40，相邻道之间不留缝
    boxes[RULER_TOP:, :] = 0
    dep = subj & boxes
    ink = cv2.dilate(red_ink(img), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    dep[ink > 0] = 0
    dep = cv2.morphologyEx(dep, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(dep, 8)
    dep = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 200000]).astype(np.uint8)
    # 补洞（顶面高光、搅拌孔里可能被漏选）
    ff = dep.copy() * 255
    cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 128)
    dep[ff == 0] = 1

    # 第一道顶边和背景纸颜色接近，“选择主体”在上沿留了几处缺口：沿水平方向闭运算补齐
    band = dep[TRACK_TOP[0] - 40:TRACK_TOP[0] + 90]
    dep[TRACK_TOP[0] - 40:TRACK_TOP[0] + 90] = cv2.morphologyEx(band, cv2.MORPH_CLOSE, np.ones((1, 201), np.uint8))

    # 各道编号：顶边以下、下一道顶边以上
    label = np.zeros((h, w), np.uint8)
    ys = np.arange(h)[:, None]
    for k, y0 in enumerate(TRACK_TOP):
        label[(ys >= y0).repeat(w, 1) & (dep > 0)] = k + 1

    plate = np.zeros((h, w), np.uint8)
    cv2.fillPoly(plate, [PLATE], 1)
    ruler = subj.copy()
    ruler[:RULER_TOP, :] = 0
    plate = ((plate | ruler) & (1 - dep)).astype(np.uint8)

    # ---- 手写字选区（基板上）----
    hand = (red_ink(img) & plate & (1 - ruler)).astype(np.uint8)   # 钢尺上的红色刻字不动
    hand = cv2.morphologyEx(hand, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    hand = cv2.dilate(hand, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))

    # ---- 油污：半分辨率上复用原脚本的检测与低频修正 ----
    half = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    base.TRACKS = [dict(top=tuple(v // 2 for v in t['top']), side=tuple(v // 2 for v in t['side']),
                        hole=tuple(v // 2 for v in t['hole'])) for t in TRACKS_FULL]
    protect = base.keep_out(h // 2, w // 2)
    spots_h = base.dark_spots(half, protect)
    clean_h = cv2.inpaint(half, spots_h * 255, 9, cv2.INPAINT_TELEA)
    lifted_h = base.lift_smudges(clean_h, protect)
    corr_h = lifted_h.astype(np.float32) - clean_h.astype(np.float32)     # 只含平滑的亮度修正
    corr = cv2.resize(corr_h, (w, h), interpolation=cv2.INTER_CUBIC)
    corr = cv2.GaussianBlur(corr, (0, 0), 2)
    depsoft = cv2.GaussianBlur(cv2.erode(dep, np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 3)
    corr *= depsoft[..., None]
    film = np.clip(img.astype(np.float32) + corr, 0, 255).astype(np.uint8)
    film_mask = (cv2.GaussianBlur((np.abs(corr).max(axis=2) > 1.5).astype(np.float32), (0, 0), 4) * 255).astype(np.uint8)

    spots = cv2.resize(spots_h, (w, h), interpolation=cv2.INTER_NEAREST)
    spots = cv2.dilate(spots, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) & dep
    for y0 in TRACK_TOP[1:]:                   # 相邻两道交界的阴影线是真实台阶，自动检测不动它
        spots[y0 - 12:y0 + 45, :] = 0
    for cx, cy, ax, ay in MANUAL_STAINS:      # 人工标出的污渍（可覆盖交界带）
        cv2.ellipse(spots, (cx, cy), (ax, ay), 0, 0, 360, 1, -1)
    spots &= dep

    imwrite(HERE / '蒙版_沉积体.png', dep * 255)
    imwrite(HERE / '蒙版_基板.png', plate * 255)
    imwrite(HERE / '蒙版_各道编号.png', label)
    for k in range(1, 5):                      # 各道单独补光用（PS 曲线调整图层的蒙版）
        imwrite(HERE / f'蒙版_第{k}道.png', ((label == k) * 255).astype(np.uint8))
    imwrite(HERE / '选区_手写字.png', hand * 255)
    imwrite(HERE / '选区_油污点.png', spots * 255)
    imwrite(HERE / '层_去油膜.png', film)
    imwrite(HERE / '蒙版_去油膜.png', film_mask)
    print('沉积体像素', int(dep.sum()), '基板', int(plate.sum()), '手写字', int(hand.sum()),
          '油污点', int(spots.sum()), '油膜改动', int((film_mask > 127).sum()),
          '修正量最大', float(np.abs(corr).max()))


if __name__ == '__main__':
    main()
