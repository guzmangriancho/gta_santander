# Bolera Municipal Marcelino Ortiz Tercilla (Cueto)

## Referencias y alcance

- [Ayuntamiento de Santander](https://www.santander.es/content/santander-recupera-liga-invierno-desde-15-enero-bolera-ortiz-tercilla), [Club Bansander](https://clubbansander.com/deportes/bolos/instalaciones/) y [Censo de instalaciones deportivas de Cantabria](https://instalacionesdeportivasdecantabria.es/instalaciones/bolera-cubierta-municipal-marcelino-ortiz-tercilla/), complejo Uco Lastra, C/ José María González Trevilla.
- [Madera de Ser](https://maderadeser.com/informacion/boleras/bolera/marcelino-ortiz-tercilla/): gradas azules de lateral y de fondo, balcón acristalado y vigas de madera bajo chapa. Google Maps: satélite, dos ángulos de la fachada en Street View de octubre de 2022, y fotos interiores de febrero de 2025. La ortofoto de la comparativa es PNOA / IGN-SCNE, CC BY 4.0, EPSG:25830, extensión `435467,4814763,435627,4814923`.
- El [reglamento de bolo palma](https://maderadeser.com/content/uploads/2023/bolo-palma-reglamento-de-juego-2022.pdf), artículos 7 a 11, fija el corro de 34 × 8 m, birle de 12 m, caja de 1,351 m y nueve estacas separadas 0,65 m. El kit de Mateo Grijuela aporta corro, tablones, escalones, gradas y vigas. Aquí se ajustaron a cubierta casi plana de chapa, arena más oscura, tribuna lateral, grada de fondo, galería trasera, franja azul y rótulo en el acceso. El interior se puede recorrer pero no es un minijuego. Vidrios y marcador son estáticos. La rampa interior adapta la diferencia de cota del terreno nativo; no reproduce el desnivel exacto del recinto real.

## Causas y solución

- Catastro `5751019VP3155B` agrupa la bolera y el pabellón Uco Lastra. Solo se sustituyó la pieza `part2`: 46 triángulos retirados del GTAB `c_30_16`, incluidos los muros bajos que tapaban el acceso aun después de retirar los muros superiores. La obra no modifica la geometría ni las reglas automáticas de fachada de las piezas 1 y 3. El rótulo de la primera compilación miraba al revés; se corrigió el UV y se adelantó su plano para no quedar detrás de las jambas.
- Una primera losa trasera era maciza por debajo de la tribuna y obstruía la subida; se sustituyó por un apoyo perimetral y un suelo a la cota del balcón. El borde norte se retranqueó 0,20 m tras medir el marco exterior contra la malla nativa. Holguras finales de 0,193 m para el modelo y 0,269 m para la colisión. No se colocaron pavimentos exteriores ni fachadas sueltas.

## Comprobación y regeneración

- Godot 4.6.1 a 120 FPS fijos: González Trevilla 31/31 puntos, acceso norte 26/26, acceso sur 28/28, en ambos sentidos. Las seis pasadas coinciden en fotogramas y saltos con el control. GTAR, GTAP, terreno y grafos byte a byte. Puerta abierta, suelo a cota 67,18, identificador de colisión `bolera_cueto_recinto` y colisión nativa del pabellón.
- Entrada al corro, grada norte y palco lateral desde el corro, ida y vuelta sin saltos. F1 oculta y repone el conjunto. Aérea, exterior, puerta e interior en F1 idénticos píxel a píxel ante el control. F5 y descarga/recarga mantienen una sola instancia y su colisión.
- Regenerar con `PYTHONPATH=pipeline/landmarks python pipeline/landmarks/bolera_cueto.py`, añadir `--trim-native` solo sobre GTAB original. `python pipeline/sync_game_assets.py --mode link` enlaza los recursos. Pruebas: `BoleraCuetoSmokeTest.gd` y `BoleraCuetoCapture.gd`.
