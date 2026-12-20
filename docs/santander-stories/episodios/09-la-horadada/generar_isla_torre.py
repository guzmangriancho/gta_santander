from PIL import Image
import argparse,json,numpy as np
from pathlib import Path
p=argparse.ArgumentParser(description='Recorta el perfil de la isla a partir del TIFF de referencia del rodaje, exactamente la misma ventana EPSG:25830.')
p.add_argument('mdt_tiff',type=Path)
a=p.parse_args()
dem=np.asarray(Image.open(a.mdt_tiff)); comps={
 'peña':[[85,318],[111,311],[155,300],[188,273],[212,244],[244,226],[263,204],[290,187],[331,174],[364,164],[377,165],[402,188],[389,213],[373,230],[354,251],[334,272],[313,283],[288,313],[257,340],[231,367],[211,384],[165,383],[152,354],[140,350],[95,351]],
 'muelle':[[92,319],[163,302],[190,293],[205,275],[232,294],[210,328],[169,344],[98,349]],
 'pabellón':[[205,268],[226,258],[244,275],[251,294],[224,331],[207,346],[197,329],[176,324]],
 'casa':[[184,351],[207,346],[216,322],[230,324],[244,341],[220,361],[206,365],[192,372],[172,371],[168,356]]
}
fn=lambda a:[2308+a[0]*.5,-485+a[1]*.5]
q={ni:[fn(x) for x in pts] for ni,pts in comps.items()};q['cotas']=dem.tolist();(Path(__file__).resolve().parent/'native/isla-torre.json').write_text(json.dumps(q,separators=(',',':')))
