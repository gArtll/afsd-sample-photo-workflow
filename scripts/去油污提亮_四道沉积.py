"""6003 四道沉积实物照片：去顶面油污/划痕暗斑 + 整体提亮。

用法（在本目录运行）：
    python -I 去油污提亮_四道沉积.py [原图] [输出] [--mask 掩膜预览.png]
默认原图 6003四道沉积_原图_2026-11-29.jpg，输出 6003四道沉积_去油污提亮.png。
只修复沉积体/基板上的深色局部斑块；红色手写标记、钢尺、背景不动。
"""
import sys
import cv2
import numpy as np


def imread(p):
    return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)


def imwrite(p, img):
    ext = '.' + p.rsplit('.', 1)[-1]
    cv2.imencode(ext, img)[1].tofile(p)


# 各沉积体在原图(1500×2000)中的区域：顶面/侧壁 (y0, y1, x0, x1)，起始搅拌孔 (cx, cy, r)
TRACKS = [
    dict(top=(304, 402, 285, 1190), side=(402, 542, 295, 1175), hole=(340, 345, 70)),
    dict(top=(543, 662, 215, 1235), side=(662, 830, 235, 1220), hole=(292, 595, 80)),
    dict(top=(840, 982, 155, 1290), side=(982, 1180, 175, 1270), hole=(245, 888, 95)),
    dict(top=(1183, 1378, 70, 1365), side=(1378, 1585, 95, 1350), hole=(175, 1275, 118)),
]


def keep_out(h, w):
    """不做修饰的区域：起始搅拌孔（形貌本身，不是油污）。"""
    m = np.zeros((h, w), np.uint8)
    for t in TRACKS:
        cx, cy, r = t['hole']
        cv2.circle(m, (cx, cy), r, 1, -1)
    return m


def dark_spots(img, protect):
    """顶面上小而深的点状污迹（记号笔点、黑渍），用修补填掉。"""
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    bg = cv2.medianBlur(gray, 31).astype(np.float32)
    dark = bg - gray.astype(np.float32)
    region = np.zeros((h, w), np.uint8)
    for t in TRACKS:
        y0, y1, x0, x1 = t['top']
        region[y0 + 8:y1 - 6, x0 + 30:x1 - 110] = 1   # 右端收尾处的刮痕属于形貌，不动
    cand = ((dark > 26) & (region > 0) & (protect == 0)).astype(np.uint8)
    cand = cv2.morphologyEx(cand, cv2.MORPH_OPEN,
                            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    # 细笔划（记号笔）：只收很深的，刀纹对比度达不到
    thin = ((dark > 45) & (region > 0) & (protect == 0)).astype(np.uint8)
    thin = cv2.morphologyEx(thin, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    cand = cand | thin
    n, lab, st, _ = cv2.connectedComponentsWithStats(cand, 8)
    keep = np.zeros_like(cand)
    for i in range(1, n):
        x, y, bw, bh, a = st[i]
        if a >= 8 and max(bw, bh) / max(1, min(bw, bh)) < 8:
            keep[lab == i] = 1
    return cv2.dilate(keep, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))


def lift_smudges(img, protect, sigma=5, width=161, strength=1.0):
    """大片灰暗油膜：频率分离。低频亮度与同一行（层线/刀纹走向）偏亮的参照比较，
    明显偏暗处只抬低频，刀纹、层间台阶等高频纹理原样保留。"""
    out = img.astype(np.float32)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    B = cv2.GaussianBlur(gray, (0, 0), sigma)
    corr = np.zeros_like(gray)
    wmask = np.zeros_like(gray)
    for t in TRACKS:
        for key in ('top', 'side'):
            y0, y1, x0, x1 = t[key]
            b = B[y0:y1, x0:x1]
            ref = b.copy()
            for _ in range(3):          # 迭代取上包络，参照不被污迹拉低
                ref = np.maximum(ref, cv2.blur(ref, (width, 1), borderType=cv2.BORDER_REFLECT))
            ref = cv2.blur(ref, (width, 1), borderType=cv2.BORDER_REFLECT)
            d = ref - b
            wgt = np.clip((d - 5) / 10, 0, 1)
            corr[y0:y1, x0:x1] = np.clip(d, 0, 45) * wgt * strength
            wmask[y0:y1, x0:x1] = 1
    # 区域边缘与搅拌孔处平滑过渡为 0
    wmask[protect > 0] = 0
    wmask = cv2.GaussianBlur(wmask, (0, 0), 3)
    corr = cv2.GaussianBlur(corr, (0, 0), 2) * wmask
    return np.clip(out + corr[..., None], 0, 255).astype(np.uint8)


def brighten(img, gamma=0.82, black=8, white=242):
    """全图统一色阶 + gamma 提亮，略压饱和度让铝面更干净；不做局部对比度增强。"""
    f = img.astype(np.float32)
    f = np.clip((f - black) / (white - black), 0, 1) ** gamma
    hsv = cv2.cvtColor((f * 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    sat = hsv[..., 1]
    hue = hsv[..., 0]
    redish = ((hue < 12) | (hue > 160)) & (sat > 50)     # 红色手写字保持原饱和度
    hsv[..., 1] = np.where(redish, sat, sat * 0.75)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


# ---------- 白底版（参照学长 Zhang 2026 Addit. Manuf. 图4：白底、整体均匀明亮） ----------

# 基板上表面+前端面的轮廓（原图坐标，按逐行亮度跳变手工标定；右缘在 y≈1562 处出画），以及伸出基板上缘的第一道沉积体
PLATE = np.array([[205, 425], [1268, 425], [1500, 1585], [1500, 1726],
                  [0, 1726], [0, 1290]], np.int32)
TRACK1_BOX = (258, 302, 1199, 560)   # x0, y0, x1, y1，圆角矩形
TRACK1_R = 45


def foreground_mask(img):
    """基板 + 四道沉积 + 钢尺 的前景掩膜：先用手工多边形，再用 GrabCut 只在边界带内细化。"""
    h, w = img.shape[:2]
    prior = np.zeros((h, w), np.uint8)
    cv2.fillPoly(prior, [PLATE], 1)
    x0, y0, x1, y1 = TRACK1_BOX
    r = TRACK1_R
    cv2.rectangle(prior, (x0 + r, y0), (x1 - r, y1), 1, -1)
    cv2.rectangle(prior, (x0, y0 + r), (x1, y1), 1, -1)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r)):
        cv2.circle(prior, (cx, cy), r, 1, -1)

    band = 10
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * band + 1, 2 * band + 1))
    inner = cv2.erode(prior, k)
    outer = cv2.dilate(prior, k)
    gc = np.full((h, w), cv2.GC_BGD, np.uint8)
    gc[outer > 0] = cv2.GC_PR_BGD
    gc[prior > 0] = cv2.GC_PR_FGD
    gc[inner > 0] = cv2.GC_FGD
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(img, gc, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
    fg = np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    # 基板边是直线，GrabCut 在这里不可靠：基板上缘以下直接用多边形，只在第一道伸出部分用细化结果
    below = np.zeros((h, w), np.uint8)
    below[PLATE[:, 1].min() + band:, :] = 1
    fg = np.where(below > 0, prior, fg).astype(np.uint8)
    # 只保留与主体连通的最大块，补洞
    n, lab, st, _ = cv2.connectedComponentsWithStats(fg, 8)
    fg = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    return fg


def even_light(img, fg, sigma=70, strength=0.75, gamma=0.72, lo=10, hi=232):
    """整体均匀提亮：前景内用大尺度亮度估计照度并部分拉平（保留一部分立体明暗），
    再用 gamma 提暗部、色阶压到 hi 以下避免高光溢出。"""
    f = img.astype(np.float32)
    L = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    m = fg.astype(np.float32)
    num = cv2.GaussianBlur(L * m, (0, 0), sigma)
    den = cv2.GaussianBlur(m, (0, 0), sigma)
    illum = num / np.maximum(den, 1e-3)
    target = np.percentile(L[fg > 0], 65)
    gain = np.clip((target / np.maximum(illum, 1)) ** strength, 0.85, 1.9)
    f = f * gain[..., None]
    f = np.clip((f - lo) / (255 - lo), 0, 1) ** gamma * hi
    hsv = cv2.cvtColor(np.clip(f, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    redish = ((hsv[..., 0] < 12) | (hsv[..., 0] > 160)) & (hsv[..., 1] > 50)
    hsv[..., 1] = np.where(redish, hsv[..., 1], hsv[..., 1] * 0.6)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def on_white(img, fg, margin=30, bg=255):
    alpha = cv2.GaussianBlur(fg.astype(np.float32), (0, 0), 1.2)[..., None]
    out = img.astype(np.float32) * alpha + bg * (1 - alpha)
    ys, xs = np.nonzero(fg)
    h, w = fg.shape
    y0, y1 = max(0, ys.min() - margin), min(h, ys.max() + margin)
    x0, x1 = max(0, xs.min() - margin), min(w, xs.max() + margin)
    return np.clip(out, 0, 255).astype(np.uint8)[y0:y1, x0:x1]


def main():
    args = [x for x in sys.argv[1:]]
    white_out = '6003四道沉积_白底均匀提亮.png'
    if '--white' in args:
        i = args.index('--white'); white_out = args[i + 1]; del args[i:i + 2]
    mask_out = None
    if '--mask' in args:
        i = args.index('--mask'); mask_out = args[i + 1]; del args[i:i + 2]
    src = args[0] if len(args) > 0 else '6003四道沉积_原图_2026-11-29.jpg'
    dst = args[1] if len(args) > 1 else '6003四道沉积_去油污提亮.png'

    img = imread(src)
    protect = keep_out(*img.shape[:2])
    m = dark_spots(img, protect)
    clean = cv2.inpaint(img, m * 255, 9, cv2.INPAINT_TELEA)
    clean = lift_smudges(clean, protect)
    out = brighten(clean)
    imwrite(dst, out)
    fg = foreground_mask(img)
    imwrite(white_out, on_white(even_light(clean, fg), fg))
    print('saved', white_out)
    if mask_out:
        vis = img.copy()
        vis[m > 0] = (0, 0, 255)
        for t in TRACKS:
            for k in ('top', 'side'):
                y0, y1, x0, x1 = t[k]
                cv2.rectangle(vis, (x0, y0), (x1, y1), (255, 0, 0), 1)
            cx, cy, r = t['hole']
            cv2.circle(vis, (cx, cy), r, (0, 255, 0), 1)
        imwrite(mask_out, vis)
    print('stain pixels:', int(m.sum()), 'saved', dst)


if __name__ == '__main__':
    main()
