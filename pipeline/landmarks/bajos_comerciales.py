"""Export the 4 original storefront families in all 6 Hernán Cortés trims."""
from pathlib import Path
from arrabal_medio import ROOT, TRIMS, read, write, shopfront_bay
from mortera_iglesia import Mesh, glb

FOLDER = Path('assets/biblioteca/comun/modelos/bajos_comerciales')
FAMILIES = {'entrada': (True, False, False), 'rotulo': (False, False, False),
            'rotulo_iluminado': (False, True, False), 'toldo': (False, False, True)}


def main():
    index = ROOT/'assets/biblioteca/catalogo/indice.json'
    catalog = read(index)
    (ROOT/FOLDER).mkdir(parents=True, exist_ok=True)
    for family, (portal, lit, awning) in FAMILIES.items():
        for trim_id in range(len(TRIMS)):
            name = f'bajo_comercial_{family}_{trim_id+1:02}'
            mesh = Mesh()
            def face(mat, x0, y0, x1, y1, z):
                mesh.face(mat, [(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)], normal=(0,0,1))
            def frame(mat, x, y, z, w, h, d):
                mesh.box_outward(mat, (x,y,z), (w,h,d))
            shopfront_bay(mesh, lambda x,y,z:(x,y,z), face, frame,
                          f'am_trim_{trim_id}', 0., 0., 2.26, 1.80, 2.53,
                          portal=portal, lit=lit, awning=awning)
            relative = FOLDER/f'{name}.glb'
            glb(ROOT/relative, mesh, {}, name)
            catalog['recursos']['modelos'][name] = relative.as_posix()
    write(index, catalog)


if __name__ == '__main__':
    main()
