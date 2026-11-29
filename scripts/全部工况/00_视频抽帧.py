"""从视频里在给定时刻附近挑最清晰的一帧（拉普拉斯方差最大），存成无损 PNG。

用法：python -I 00_视频抽帧.py <视频> <秒> <新名字> [--win 0.5] [--rot cw|ccw]
- 在 [秒-win, 秒+win] 内逐帧比较清晰度；--rot 把竖拍视频转正。
- 视频帧通常比照片糊（4K 视频单帧也只有 2160 宽，且有运动模糊），能用照片尽量用照片。
"""
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent


def main():
    vid, t, name = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    win = float(sys.argv[sys.argv.index('--win') + 1]) if '--win' in sys.argv else 0.5
    rot = sys.argv[sys.argv.index('--rot') + 1] if '--rot' in sys.argv else None
    cap = cv2.VideoCapture(vid)
    fps = cap.get(cv2.CAP_PROP_FPS)
    best = None
    for i in range(int((t - win) * fps), int((t + win) * fps)):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = cap.read()
        if not ok:
            continue
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        h, w = g.shape
        v = cv2.Laplacian(g[h // 5:4 * h // 5, w // 5:4 * w // 5], cv2.CV_64F).var()
        if best is None or v > best[0]:
            best = (v, i, f)
    v, i, f = best
    if rot == 'cw':
        f = cv2.rotate(f, cv2.ROTATE_90_CLOCKWISE)
    elif rot == 'ccw':
        f = cv2.rotate(f, cv2.ROTATE_90_COUNTERCLOCKWISE)
    (HERE / '源图').mkdir(exist_ok=True)
    cv2.imencode('.png', f)[1].tofile(str(HERE / '源图' / f'{name}.png'))
    with open(HERE / '源图' / '来源.tsv', 'a', encoding='utf-8') as fh:
        fh.write(f'{name}\t{vid} 第{i}帧({i / fps:.2f} s)\t\t{f.shape[1::-1]}\trot={rot}\n')
    print(name, '第', i, '帧', round(i / fps, 2), 's 清晰度', round(v, 1))


if __name__ == '__main__':
    main()
