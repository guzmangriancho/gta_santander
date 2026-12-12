"""Generate a low-contrast seamless asphalt albedo (repeat: 4 m)."""
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[2]
out = root / 'assets/biblioteca/comun/texturas/suelos/tex_asfalto/tex_asfalto_albedo.png'
rng = np.random.default_rng(42407)
grain = np.clip(rng.normal(0, 3.0, (1024, 1024)), -11, 11)
# Toroidal neighbor average gives millimetre-scale aggregate without large stains.
fine = sum(np.roll(grain, n, axis=a) for a in (0, 1) for n in (-1, 1)) * 0.15
rgb = np.array([70, 72, 75]) + (grain + fine)[..., None]
Image.fromarray(np.rint(rgb).clip(0, 255).astype(np.uint8)).save(out, optimize=True)
