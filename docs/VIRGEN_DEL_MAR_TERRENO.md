# Virgen del Mar: isla y arenal

La isla no estaba representada en los cuatro sectores que la contienen. La huella costera cerrada se contrastó con la ortofoto PNOA y el relieve se recuperó del MDT05 (5 m). Se añadieron dos sectores activos al norte. La malla y la colisión comparten cotas y el nivel base del mar no cambia. La zona de arena al este se modela como un tramo emergente conservador, no como toda la superficie intermareal de una foto en bajamar.

Fuentes: [PNOA / IGN-SCNE](https://www.ign.es/wms-inspire/pnoa-ma), [Turismo de Santander](https://turismo.santander.es/playa-de-la-virgen-del-mar) y [vistas aéreas y desde la costa](https://tufotodesantanderengrande.es/cantabria/fotos-playa-virgen-mar-santander/). La capilla y el tablero del puente no forman parte de este cambio.

Regeneración: `python pipeline/pilots/virgen_del_mar_terreno.py`. Pruebas: `godot --headless --path game --script res://scripts/tests/VirgenDelMarTerrenoSmokeTest.gd`.

## Cala sin nombre al este de la playa principal

La [cala OSM 730118979](https://www.openstreetmap.org/way/730118979) se distingue en la ortofoto PNOA por el depósito claro y liso entre dos bordes de roca. El juego conserva la colisión original; solo cambia el canal de arena del atlas, dentro de la huella cartografiada. La cota y el trazado del agua, la plataforma rocosa y el arenal principal quedan intactos. No se extiende la arena hasta la boca mojada. La [segunda cala OSM 730118980](https://www.openstreetmap.org/way/730118980) muestra roca y bloques visibles en la ortofoto, por lo que no se incluye en el cambio.

Para regenerar solo el atlas, sin tocar mallas: `python -c 'from pipeline.pilots.virgen_del_mar_terreno import material; material()'`.
