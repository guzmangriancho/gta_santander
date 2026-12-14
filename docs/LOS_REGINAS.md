# Embarque de Los Reginas, Muelle de Calderón

Se conserva el Palacete y su muelle alto tal como estaban. En la cara sur se añade la escala de piedra, el rellano fijo de atraque, las bitas, la barandilla metálica del cantil alto y una pasarela corta guardada sobre el rellano. La escala es de un solo tramo en esta versión. La pasarela no sale sobre la bahía ni conecta a un destino inexistente. No se recrea ningún vehículo, ni estático ni navegable.

## Geometría y referencias

- [Derrotero de la Autoridad Portuaria](https://www.puertosantander.es/sites/default/files/inline-files/Derrotero-Esp.pdf), sección del Muelle de Calderón: las escalas rodean la plataforma del Palacete y sirven al tráfico interior de la bahía.
- [Ortofoto PNOA, IGN/SCNE](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=435058%2C4812300%2C435190%2C4812405&WIDTH=1320&HEIGHT=1050&FORMAT=image%2Fpng), EPSG:25830. La cara sur y el desarrollo junto al cantil fijan el costado y la orientación; la lancha que aparece en la ortofoto no es parte de esta entrega.
- [Fotografía desde la dársena](https://nosvamos.es/un-paseo-en-barco-por-la-bahia-de-santander/) y [serie local del embarcadero](https://tufotodesantanderengrande.es/cantabria/fotos-embarcadero-los-reginas-santander/): la primera documenta el tipo de escalas, bitas, rellanos fijos y barandilla alta; la segunda da contexto del atraque y los acabados. La forma y posición de la pasarela guardada son una decisión de juego, no el levantamiento de un equipo existente.
- Coordenadas del juego: origen XZ `(-47.0, 91.71)`; nueva geometría alineada con el cantil sur existente. Cota de arranque en juego +4,054 m, rellano +1,03 m y mar 0,00 m. Estas alturas adaptan la foto y el plano al motor, no son cotas topográficas.

## Reproducción y prueba

```sh
python pipeline/landmarks/los_reginas.py
godot --headless --path game --disable-render-loop --fixed-fps 120 \
  --script res://scripts/tests/ReginasSmokeTest.gd
CAPTURE_DIR=/ruta/capturas godot --path game --rendering-method gl_compatibility \
  --script res://scripts/tests/ReginasCapture.gd -- despues aerea,paseo,muelle,agua
```

Activos de zona independientes: escala con rellano, y pasarela guardada. Cada uno tiene malla visual y de colisión. El test recorre el paseo alto y la bajada al rellano en ambos sentidos, comprueba las barandillas, mantiene libre el agua al pie, y revisa F1/F5, descarga y recarga del chunk. Ningún binario de terreno, calzada ni paseo se sustituye.
