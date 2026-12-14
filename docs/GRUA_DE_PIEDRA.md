# Grúa de Piedra · muelle de Maura

Objeto estático sobre el muelle original, sin cambios de costa, pavimento, relieve, mobiliario ni rutas. La colisión cubre el pedestal de piedra; gancho, pluma, contrapeso y escalera son elementos estáticos del modelo, no jugables.

- Situación y orientación noreste: [PNOA](https://www.ign.es/wms-inspire/pnoa-ma), EPSG:25830, BBOX `434995,4812253,435085,4812343`; [vista satélite](https://www.google.com/maps/@43.460778,-3.803036,78m/data=!3m1!1e3?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D) y nodo 2395111618 de OpenStreetMap.
- Volúmenes y detalles: [Red de Patrimonio Industrial de Cantabria](https://redpatrimonioindustrialcantabria.org/portfolio-item/grua-de-piedra/) (vistas desde el paseo, parte posterior, cabina y gancho) y [Turismo de Cantabria](https://turismodecantabria.com/lugar-interes/grua-de-piedra/). Altura aproximada de punta 14 m, alcance 11 m según la ficha industrial. El resto del modelo se estima por fotos, no es un levantamiento métrico.
- Ancla local `(-153.35, 139.15)` en `c_29_11`. La plataforma nativa `jardines_geometria` da Y=4.14 m en el motor. Se usa esa cota y no la del terreno situado debajo. El borde y el remate de la plataforma del mapa base no calcan la ortofoto y no se tocan.

```sh
python pipeline/landmarks/grua_de_piedra.py
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/GruaDePiedraSmokeTest.gd
CAPTURE_DIR=/tmp/grua godot --path game --rendering-method gl_compatibility --script res://scripts/tests/GruaDePiedraCapture.gd -- final normal paseo
```

La prueba recorre el paseo y el lado del agua en ambos sentidos con el jugador. Comprueba el pedestal, la cota nativa, F1, F5 y descarga/recarga del chunk. La imagen aérea usa norte arriba, 90 m de ancho y no muestra sombras; las vistas a pie usan la misma cámara antes y después. Usar un ángulo por ejecución de captura.
