# Iglesia del Sagrado Corazón (Jesuitas)

Recreación exterior en San José, Santander. Incluye las tres naves, ábside, torre de 43 m con aguja, reloj y pináculos, pórtico de arquivoltas, vanos apuntados y alas adosadas. La entrada queda cerrada: las naves y las pinturas interiores se reservan para otro pase. La figura y el pavimento de la escalinata son representativos, con colisión continua para poder subir a pie. Se mantienen los edificios colindantes del colegio Kostka y el entorno catastral.

- [Jesuitas Cantabria](https://jesuitascantabria.org/iglesia/): forma de tres naves, ábside, dimensiones y altura de la torre.
- [Turismo de Cantabria](https://turismodecantabria.com/lugar-interes/iglesia-del-sagrado-corazon-jesuitas/): descripción histórica.
- [PNOA Máxima Actualidad, IGN / SCNE](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=434822,4812530,434912,4812620&WIDTH=900&HEIGHT=900), CC BY 4.0. Encuadre de 90 × 90 m, norte arriba. Fecha de vuelo sin comprobar.
- Google Maps y Street View, agosto de 2026: 15 San José (`uh18L37px6DlZWtBN4QAmw`) y 23 Rualasal (`Cr85e4p1txAITYkR0wg4iw`). Consultados como referencia, no redistribuidos.

Generación: `python pipeline/landmarks/sagrado_corazon.py` (NumPy, Pillow y Shapely 2.1), más `python pipeline/sync_game_assets.py --mode link`. `--trim-native` se aplica solo a la malla original; retira 391 triángulos de la iglesia y del pequeño volumen genérico que interfería con la escalinata. `SagradoCorazonSmokeTest.gd`: accesos con el controlador peatonal, comprobación de puerta cerrada y carga y descarga manteniendo las dos capas del Arrabal. `SagradoCorazonCapture.gd`: comparación PNOA y vistas a pie de calle.

La revisión de geometría corrigió caras interiores en cajas de la malla visual (naves, torre y remates) y fijó las normales del ábside según el sentido real de su contorno. Se conserva el GLB de colisión sin cambios. Las ocho comprobaciones de acceso, carga y recarga siguen pasando. Las capas ajenas de calzada y fachada del entorno se revisan por separado.
