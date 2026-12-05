"""把项目内 .ico 图标转换为 macOS .icns。

用法：python tools/make_icns.py [输出路径]
默认输出：build/app_icon.icns
"""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    src = root / 'gui' / 'icons' / 'app_icon.ico'
    dst = Path(sys.argv[1]) if len(sys.argv) > 1 else root / 'build' / 'app_icon.icns'
    dst.parent.mkdir(parents=True, exist_ok=True)

    try:
        from PIL import Image
    except ImportError:
        print('Pillow 未安装，跳过 icns 转换。', file=sys.stderr)
        return 1

    image = Image.open(src)
    sizes = [16, 32, 64, 128, 256, 512]
    available = set(getattr(image, 'ico', None).sizes() if hasattr(image, 'ico') else [])
    if available:
        base = max(available, key=lambda item: item[0])
        image = image.ico.getimage(base)
    else:
        image = image.convert('RGBA')

    max_size = min(max(image.size), 1024)
    image = image.resize((max_size, max_size), Image.Resampling.LANCZOS).convert('RGBA')
    image.save(dst, format='ICNS', sizes=[s for s in sizes if s <= max_size])
    print(f'已生成: {dst}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
