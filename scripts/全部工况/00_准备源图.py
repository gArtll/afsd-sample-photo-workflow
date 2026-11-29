"""把手机原图转成无损 PNG 放进 源图/，并记录来源和 SHA-256（之后所有步骤只读 源图/）。

用法：python -I 00_准备源图.py <原图路径> <新名字> [--rot 90|-90|180]
例：  python -I 00_准备源图.py D:/photos/IMG_xxx.jpeg 200_俯视 --rot 90
- 按 EXIF 方向转正；--rot 为额外旋转（逆时针为正），用于让同类照片方向一致（如搅拌孔都在左）。
- 输入用手机原图（聊天软件转发的图会被压缩、去掉 EXIF）。
"""
import hashlib
import sys
from pathlib import Path

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent


def main():
    src, name = sys.argv[1], sys.argv[2]
    rot = int(sys.argv[sys.argv.index('--rot') + 1]) if '--rot' in sys.argv else 0
    im = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    if rot:
        im = im.rotate(rot, expand=True)
    (HERE / '源图').mkdir(exist_ok=True)
    im.save(HERE / '源图' / f'{name}.png')
    h = hashlib.sha256(Path(src).read_bytes()).hexdigest()
    with open(HERE / '源图' / '来源.tsv', 'a', encoding='utf-8') as f:
        f.write(f'{name}\t{src}\t{h}\t{im.size}\trot={rot}\n')
    print(name, im.size, h[:12])


if __name__ == '__main__':
    main()
