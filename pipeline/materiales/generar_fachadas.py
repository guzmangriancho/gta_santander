"""Original seamless materials; observational references are documented in docs."""
from pathlib import Path
import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parents[2] / 'assets/biblioteca/comun/texturas'
S = 512
Y, X = np.mgrid[:S, :S]
X = X / S
Y = Y / S
TAU = 2 * np.pi


def grain(seed: int, amount: float):
    return np.random.default_rng(seed).normal(0, amount, X.shape)


def save(group, name, rgb, light, height, normal_gain=0.8):
    p = BASE / group / name
    p.mkdir(parents=True, exist_ok=True)
    image = np.array(rgb) * light[..., None]
    Image.fromarray(np.rint(image).clip(0, 255).astype(np.uint8)).save(p / f'{name}_albedo.png')
    x = (np.roll(height, 1, 1) - np.roll(height, -1, 1)) * normal_gain
    y = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * normal_gain
    nrm = np.stack((x, y, np.ones_like(x)), axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    Image.fromarray(np.rint((nrm * 0.5 + 0.5) * 255).astype(np.uint8)).save(p / f'{name}_normal.png')


# Unpolished cream ashlar with horizontal courses and staggered narrow joints.
band = np.floor(Y * 6)
stone_x = (X * 3 + (band % 2) * 0.5) % 1.0
stone_y = (Y * 6) % 1.0
joints = np.minimum(np.minimum(stone_x, 1 - stone_x), np.minimum(stone_y, 1 - stone_y))
h = np.clip(joints * 50, 0, 1)
stone_piece = 0.014 * np.cos(5.0 * np.floor(X * 3 + (band % 2) * 0.5) + 3.9 * band)
save('fachadas', 'tex_silleria_crema', (220, 211, 192), 0.89 + 0.10*h + stone_piece + grain(21, 0.018), h + grain(21, 0.028))

# Warm muted brick with fine mortar, distinct from the original orange brick.
row = np.floor(Y * 24)
bx = X * 7 + (row % 2) * 0.5
fx, fy = bx % 1, (Y * 24) % 1
h = np.clip(np.minimum(np.minimum(fx, 1 - fx) * 40, np.minimum(fy, 1 - fy) * 21), 0, 1)
rgb = np.array([147., 98., 83.])[None, None, :] * (1 + (grain(522, .028) + .04 * np.cos(np.floor(bx) * 17.3 + row * 2.2))[..., None])
rgb = rgb * h[..., None] + np.array([159, 151, 142]) * (1 - h[..., None])
save('fachadas', 'tex_ladrillo_apagado', rgb, np.ones_like(X), h + grain(522, .033))

# Matte sand finish: color comes from the preset, not painted shadows in the tile.
h = grain(38, 0.028) + .017*np.sin(TAU*(7*X+4*Y))*np.sin(TAU*(5*X-8*Y))
save('fachadas', 'tex_revoco_arena', (234, 229, 218), 0.97 + h * 0.6, h)

# Fired clay base; the world shader adds the channel and lap profile at true scale.
h = grain(90, 0.023) + .056*np.cos(TAU*(3*X+2*Y))*np.sin(TAU*(2*X-5*Y))
save('cubiertas', 'tex_teja_atlantica', (187, 123, 95), 0.94 + h, h, 0.6)

# Slate mineral sheen is deliberately subtle; laps are modeled in the shader.
h = grain(62, .033) + .028*np.cos(TAU*(5*X+2*Y)) + .017*np.sin(TAU*(9*X-4*Y))
save('cubiertas', 'tex_pizarra_grafito', (121, 125, 132), 0.88 + h, h, 0.55)
