"""在图上画坐标网格（每 100 px 细线、每 500 px 粗线并标数字），缩小保存，用来读裁切框、钢尺、基板等坐标。

用法：python -I 00_网格预览.py <图> <输出.jpg> [--crop x0 y0 x1 y1] [--step 100] [--width 1200]
读坐标时先看整图，再对需要精确的位置（各道交界、圆角、钢尺边）用 --crop 放大看（step 改 20/50）。
"""
import sys

import cv2
import numpy as np


def arg(name, n, default):
    if name in sys.argv:
        i = sys.argv.index(name)
        v = sys.argv[i + 1:i + 1 + n]
        return [int(x) for x in v] if n > 1 else int(v[0])
    return default


def main():
    img = cv2.imdecode(np.fromfile(sys.argv[1], np.uint8), 1)
    x0, y0, x1, y1 = arg('--crop', 4, [0, 0, img.shape[1], img.shape[0]])
    step = arg('--step', 1, 100)
    major = step * 5
    v = img[y0:y1, x0:x1].copy()
    h, w = v.shape[:2]
    th = max(1, w // 1500)
    for x in range((x0 // step + 1) * step, x1, step):
        cv2.line(v, (x - x0, 0), (x - x0, h), (255, 0, 255) if x % major == 0 else (255, 170, 0), 2 * th if x % major == 0 else th)
        if x % major == 0:
            cv2.putText(v, str(x), (x - x0 + 4, 20 * th + 20), 0, 0.7 * th + 0.3, (0, 0, 255), 2 * th)
    for y in range((y0 // step + 1) * step, y1, step):
        cv2.line(v, (0, y - y0), (w, y - y0), (255, 0, 255) if y % major == 0 else (255, 170, 0), 2 * th if y % major == 0 else th)
        if y % major == 0:
            cv2.putText(v, str(y), (4, y - y0 - 6), 0, 0.7 * th + 0.3, (0, 0, 255), 2 * th)
    W = arg('--width', 1, 1200)
    v = cv2.resize(v, (W, round(h * W / w)), interpolation=cv2.INTER_AREA)
    cv2.imencode('.jpg', v)[1].tofile(sys.argv[2])


if __name__ == '__main__':
    main()
