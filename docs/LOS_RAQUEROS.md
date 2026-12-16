# Los Raqueros · Paseo Pereda

Recreación estilizada en bronce del [monumento de José Cobo Calderón](https://turismo.santander.es/que-hacer/paseos-por-santander/ruta-raquera). De oeste a este: figura de pie, saltador sobre el agua, sentado en el borde y sentado sobre un noray. Las tres figuras del lado del paseo tienen colisiones; el saltador no crea una plataforma sobre el agua. El punto OSM 2422676938 sitúa el conjunto, no cada figura.

## Frente del rodaje

Retoque local de 75 m de longitud (X de juego 197–272): losas de granito rectangulares a matajunta, remate junto al agua y banda longitudinal en el lado oeste. El triángulo original determina siempre la altura. No se cambia la geometría física del cantil, el terreno, la carretera ni el carril bici. Las dos uniones parten del pavimento existente fuera del tramo.

La [ortofoto PNOA](https://www.ign.es/wms-inspire/pnoa-ma), EPSG:25830 (BBOX `435395,4812390,435467,4812462`, 960 px), fija la planta. Transformación: `X = Este - 435192`, `Z = 4812440 - Norte`. Los cuatro bancos quedan agrupados al oeste en torno a tres copas compactas; la explanada al este queda despejada. Se usan variantes de la biblioteca ajustadas a la proyección de las copas; no se da por confirmada su especie. Anclas X,Z: bancos `(207.5,14.3)`, `(212.5,13.75)`, `(215.4,9.08)`, `(223.7,10.18)`; árboles `(210.7,12.55)`, `(218.6,8.45)`, `(227.0,9.32)`. La ortofoto fija centros aproximados; las alturas se ajustan al firme jugable donde se apoya cada elemento.

El [detalle de enero de 2025](https://porsantander.com/patrimonio/monumentos/monumento_a_los_raqueros), las [vistas desde ambos extremos](https://tufotodesantanderengrande.es/cantabria/fotos-monumento-raqueros-santander/), la [serie de la bahía y del muelle de 2023](http://www.sandovaldelareina.com/castellano/alrededores/cantabria/santander/por-el-muelle-del-paseo-de-pereda-santander-2023.html) y la [foto de 2006](https://esculturaurbana.com/podescultura/raqueros-monumento-a-los/) dan referencias para juntas, remate y encuadres. Las texturas son de creación propia y no incorporan fotos de referencia. No se sustituye el modelo previo de las figuras ni se reconstruye el resto del Paseo Pereda o la dársena de Molnedo.

## Rodaje: pasado y actualidad

**F10** alterna las figuras en la partida actual. Para una escena, llamar a `WorldManager.set_story_group_visible("raqueros_bronces", false)` antes del plano histórico y a `WorldManager.set_story_group_visible("raqueros_bronces", true)` para la vuelta a la actualidad. La colisión cambia antes del siguiente paso físico; esperar un paso físico antes de mover un personaje. El estado es de la sesión, no se graba en el mapa ni afecta a la siguiente partida. F5 y la descarga/recarga del sector mantienen el estado de la escena. El cantil, el solado, los norayes del puerto y el resto del paseo permanecen en su sitio. Apagar los bronces no convierte en históricos los edificios, las farolas o el carril bici.

```sh
# Rehacer solo el solado desde el GLB anterior a este retoque, sin instalar de nuevo el cantil.
git show 5675b40a:assets/biblioteca/local/centro/pereda_cantil/modelos/pereda_cantil_c_29_11.glb > /tmp/pereda_cantil_base.glb
PYTHONPATH=. python pipeline/landmarks/refine_raqueros_paseo.py --base /tmp/pereda_cantil_base.glb
# Para recrear el modelo de las figuras, requiere scikit-image:
python pipeline/landmarks/los_raqueros.py
python pipeline/sync_game_assets.py
# Verificar tanto las figuras como las dos uniones al resto del paseo:
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/LosRaquerosSmokeTest.gd
CAPTURE_DIR=/tmp/raqueros godot --path game --rendering-method gl_compatibility --script res://scripts/tests/LosRaquerosCapture.gd -- final normal paseo,bancos,planta story_pair
```
