# Somocuevas, dos calas y una unión de roca

La occidental es la pequeña bolsa de arena al oeste del istmo. Mantiene un pie de cantos y las peñas del flanco occidental. No se iguala su perfil al de la cala opuesta. Se recupera el pequeño islote occidental desde sus cotas de MDT05 dentro del contorno observado, sin elevar el canal.

Referencias: ortofoto [IGN-SCNE PNOA](https://www.ign.es/wms-inspire/pnoa-ma), MDT05, [inventario de Turismo de Cantabria](https://turismodecantabria.com/playas/playa-de-somocuevas-occidental/) y [fotos y panel del Centro de Interpretación del Litoral](https://centrolitoralmaruca.wordpress.com/2016/07/21/playa-de-somocuevas-liencres-pielagos/). La denominación de las dos bolsas usa su posición junto al istmo en PNOA y la descripción del Centro. No se alteran caminos, construcciones ni nivel de agua.

En la oriental el arenal sigue el arco largo al este, al pie del acantilado, con lomos bajos y color de arena seca donde el terreno se eleva suavemente. El istmo y las alturas de las peñas se conservan. Se recupera también el islote oriental con su silueta y cotas de MDT05; permanece separado de la punta. [Ficha de la cala oriental de Turismo de Cantabria](https://turismodecantabria.com/playas/playa-de-somocuevas-oriental/).

Reconstrucción: ejecutar `pipeline/pilots/somocuevas.py` para cada lado con `--base` igual al padre del commit de ese terreno. Pruebas: `SomocuevasSmokeTest.gd`; añadir `-- oriental` para verificar también el segundo islote y material.
