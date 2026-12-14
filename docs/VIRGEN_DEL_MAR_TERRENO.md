# Virgen del Mar: isla y arenal

La isla no estaba representada en los cuatro sectores que la contienen. La huella costera cerrada se contrastó con la ortofoto PNOA y el relieve se recuperó del MDT05 (5 m). Se añadieron dos sectores activos al norte. La malla y la colisión comparten cotas y el nivel base del mar no cambia. La zona de arena al este se modela como un tramo emergente conservador, no como toda la superficie intermareal de una foto en bajamar.

Fuentes: [PNOA / IGN-SCNE](https://www.ign.es/wms-inspire/pnoa-ma), [Turismo de Santander](https://turismo.santander.es/playa-de-la-virgen-del-mar) y [vistas aéreas y desde la costa](https://tufotodesantanderengrande.es/cantabria/fotos-playa-virgen-mar-santander/). La capilla y el tablero del puente no forman parte de este cambio.

Regeneración: `python pipeline/pilots/virgen_del_mar_terreno.py`. Pruebas: `godot --headless --path game --script res://scripts/tests/VirgenDelMarTerrenoSmokeTest.gd`.
