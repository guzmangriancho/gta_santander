"""Bake soft brackish-water and intertidal material weights, not water depth."""
from pathlib import Path
import json
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter
from shapely.geometry import shape
from shapely import contains_xy

ROOT=Path(__file__).resolve().parents[2]
BP=ROOT/'datos_reales/island_blueprint.json'
E0,N0,E1,N1=(437850.,4808530.,441490.,4811370.)
W,H=910,710

def build() -> None:
    info=json.loads(BP.read_text())['somo_island']['estuary']
    x,z=np.meshgrid(E0+(np.arange(W)+.5)*(E1-E0)/W,N1-(np.arange(H)+.5)*(N1-N0)/H)
    wet=contains_xy(shape(info['outer']),x,z)
    flat=contains_xy(shape(info['intertidal']),x,z)
    # Soft blend to clean seas past the bridge and at the far cut. Broad
    # unvegetated flats remain distinct from the subtidal central channel.
    w=gaussian_filter(np.maximum(0.,1.-distance_transform_edt(~(wet|flat))/30.),2.3)
    d=distance_transform_edt(~flat)
    f=gaussian_filter(np.clip(1.-d/13.,0.,1.),1.6)
    shore=gaussian_filter(np.clip(1.-distance_transform_edt(wet)/11.,0.,1.)*wet,2.3)
    # Land-side mixing band shares the same atlas and stays off the open beaches.
    bank=gaussian_filter(np.clip(1.-distance_transform_edt(~wet)/13.,0.,1.)*~wet,1.5)
    w=np.maximum(w,bank)
    rgb=np.stack([w,f,np.maximum(f,np.maximum(shore*.63,bank))],-1)
    out=ROOT/'game/pilot_coastal_materials/atlas-ria-cubas.png'
    Image.fromarray(np.round(rgb*255.).astype(np.uint8),'RGB').save(out,optimize=True)
    print(out)
if __name__=='__main__':build()
