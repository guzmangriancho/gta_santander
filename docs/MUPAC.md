# Nuevo MUPAC (Casimiro Sainz)

Recreación exterior del Museo de Prehistoria y Arqueología de Cantabria y del cuerpo administrativo del paseo de Canalejas. Incluye cubiertas dentadas, testeros plegados, bandas de ladrillo claro, enlace de vidrio, lucernario, terraza y pavimento en el interior de la parcela. La puerta se ve y tiene colisión; no se recrearon interiores ni se hizo transitable la cubierta.

## Referencias

- [Mendoza Partida / MUPAC](https://mendozapartida.com/project/mupac/): renders del estudio, relación entre los cuerpos y materialidad exterior.
- [ArchDaily / concurso MUPAC](https://www.archdaily.com/es/943423/los-ganadores-del-concurso-para-el-museo-de-prehistoria-y-arqueologia-de-cantabria): implantación, plantas y alzados de Casimiro, Juan de la Cosa y San Vicente de la Barquera. Se simplifican la modulación, el mobiliario y los detalles de cubierta a escala de juego.
- [El Diario Montañés / foto aérea de obra](https://www.eldiariomontanes.es/santander/nuevo-mupac-afronta-recta-final-tras-tres-20260726072626-nt.html) y [Cantabria Directa / obra](https://www.cantabriadirecta.es/146644-2-noticias-cantabria-santander-mupac-museo-prehistoria-arqueologia/): contraste de volumen y muro cortina con lo ejecutado.
- [PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma), IGN/SCNE, CC BY 4.0: parcela entre Casimiro, Canalejas, San Vicente y Juan de la Cosa. EPSG:25830 `435534.5,4812587.5,435649.5,4812702.5`, 115 × 115 m. No se comprobó la fecha exacta del vuelo. No se empaquetan fotos, planos ni texturas de terceros: las texturas del modelo se generan en el script.

## Implantación y pruebas

- Zona `centro/mupac`, chunk `c_30_12`, ancla `(400,-205)`. Separados el modelo visual y la colisión. El pavimento sigue la triangulación del terreno y se recorta contra la huella de los triángulos GTAR/GTAP. En la entrega peatonal de Casimiro se iguala la cota de la plataforma nativa. No se sustituyen calzadas, marcas, bordillos, aceras ni pasos preexistentes.
- El acceso comprobado empieza en el desembarco del paso, en la plataforma GTAP preexistente (no al pie del bordillo en la calzada). El bordillo y desnivel nativos se conservan. En San Vicente se comprueba el tramo alto a ambos lados del enlace, no se rediseña la escalinata de la calle.
- Checks: geometría sin solape plano con GTAR/GTAP, seis raycasts sin colisión MUPAC en las calzadas, puerta cerrada y rasante de la plaza, recorridos a pie en ambos sentidos y carga/descarga/recarga. Capturas cenital, oblicua y de calle.

```sh
python pipeline/landmarks/mupac.py
python pipeline/sync_game_assets.py --mode link
godot --headless --path game --editor --import
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MupacSmokeTest.gd
CAPTURE_DIR=/tmp/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MupacCapture.gd -- mupac
```
