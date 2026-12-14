# Caminos y aceras: superficie peatonal común

El compilador distingue los caminos OSM a nivel de calle con acabado duro
confirmado. Sus cubiertas pasan a la misma malla de aceras, con la misma cota
base y la misma baldosa en coordenadas de mundo. Las rampas, pasos elevados,
puentes, escaleras, vías y jardines no se convierten en acera. Los acabados
curados de Cañadío y El Camello conservan sus reglas de malla peatonal. Los
caminos cuya superficie real no está comprobada conservan el acabado anterior.

Para el mapa jugable ya editado se usa una migración, no una reconstrucción
completa del terreno: divide caras existentes GTAP en su plano 3D y traslada a
GTAR solo la parte con fuente OSM. Los grupos de calzada y marcas se copian
byte por byte. En el puerto y en el túnel se usan las caras supervivientes, no
se recrean superficies bajo los recortes GTCT ni se añaden nuevas en esas
celdas. Los enlaces fuera de esos recortes se prueban a partir de extremos de
caminos y bordes físicos: como máximo 2,5 m, pendiente limitada y solo con
suelo ya reconocido como pavimentado en la máscara. La máscara no suma una
segunda colisión; es el acabado de base/LOD. No se borran aquí revestimientos
visuales históricos fuera del recorte portuario ni se cambia el ancho de su
solado. Esa eliminación, cuando haya sustituto físico a la misma cota,
requiere verificar cobertura y empalme antes de quitar el revestimiento.

Sobre un árbol limpio de la cadena portuaria (89d3523):

```sh
OPENBLAS_NUM_THREADS=1 python -m pipeline.pavement_migrate --connect
OPENBLAS_NUM_THREADS=1 python -m pipeline.pavement_migrate --connect --write
python -m unittest discover -s pipeline/tests
```

Esta pasada procesó 429 celdas jugables y trasladó superficies en 117;
17 celdas recibieron enlaces cortos. El análisis no supone que cada celda
necesite pavimento ni que la cartografía cubra todos los pasos. El algoritmo
no conecta a ciegas donde el borde, material o nivel no esté confirmado.
