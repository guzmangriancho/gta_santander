"""Prepare the regional PNOA albedo and a seamless, deterministic water-slope tile.

Use an IGN PNOA maximum-current WMS image in EPSG:25830 over
427550,4798600,448450,4809600 (north at image top), the GTAT backdrop extent.
"""
from argparse import ArgumentParser
from pathlib import Path
import numpy as np
from PIL import Image


def bake_albedo(source: Path, target: Path) -> None:
    im = Image.open(source).convert('RGB')
    if abs(im.width / im.height - 20900 / 11000) > .01:
        raise ValueError('PNOA image does not match the backdrop aspect')
    im = im.resize((1536, 808), Image.Resampling.LANCZOS)
    rgb = np.asarray(im, dtype=np.float32) / 255.
    luma = rgb @ [0.2126, 0.7152, 0.0722]
    # Preserve the photographed land pattern, but lift its baked shadows before scene lighting.
    level = np.interp(luma, [0., .15, .30, .45, .60, .80, 1.], [.14, .25, .37, .48, .58, .70, .79])
    rgb = level[:, :, None] + (rgb - luma[:, :, None]) * .82
    output = Image.fromarray((np.clip(rgb, 0., 1.) * 255. + .5).astype(np.uint8))
    output.save(target, quality=92, subsampling=0, optimize=True, progressive=True)


def bake_slopes(target: Path) -> None:
    size = 256
    rng = np.random.default_rng(21018)
    zz, xx = np.mgrid[:size, :size] * (2. * np.pi / size)
    sx, sz = np.zeros_like(xx), np.zeros_like(zz)
    directions = []
    for i in range(-19, 20):
        for j in range(-19, 20):
            if not (i > 0 or (i == 0 and j > 0)) or not 2.7 < np.hypot(i, j) < 19.5:
                continue
            directions.append((i, j))
    for i, j in rng.permutation(directions)[:130]:
        freq = np.hypot(i, j)
        wind = (.36 + .64 * abs((.76 * i + .65 * j) / freq) ** 2)
        power = wind * np.exp(-((freq - 5.) / 8.) ** 2) / (freq ** 1.86)
        grad = np.cos(xx * i + zz * j + rng.uniform(0., 2. * np.pi)) * power
        sx += i * grad
        sz += j * grad
    values = np.stack((sx, sz), axis=-1)
    values = .5 + values / (5.6 * values.std())
    pixels = np.empty((size, size, 3), dtype=np.uint8)
    pixels[:, :, :2] = (np.clip(values, 0., 1.) * 255. + .5).astype(np.uint8)
    pixels[:, :, 2] = 128
    Image.fromarray(pixels).save(target, optimize=True)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('pnoa_source', type=Path)
    parser.add_argument('output_dir', type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    bake_albedo(args.pnoa_source, args.output_dir / 'pena-cabarga-pnoa.jpg')
    bake_slopes(args.output_dir / 'santander-water-slopes.png')
