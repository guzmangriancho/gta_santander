"""Load authoritative PNGs for landmark export, not from other GLBs."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2] / 'assets/biblioteca'


def texture(rel: str) -> Image.Image:
    with Image.open(ROOT / rel) as source:
        return source.convert('RGB')


SLATE = 'comun/texturas/cubiertas/pizarra_centro/pizarra_centro_albedo.png'
STONE = 'comun/texturas/fachadas/piedra_clara_hitos/piedra_clara_hitos_albedo.png'
TILE = 'comun/texturas/cubiertas/teja_mortera/teja_mortera_albedo.png'
DRESSED_STONE = 'comun/texturas/fachadas/sillar_claro_mortera/sillar_claro_mortera_albedo.png'
DECK = 'local/llamas/parque/texturas/suelos/tarima_llamas/tarima_llamas_albedo.png'
