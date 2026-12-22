# Hotel París, El Sardinero

Avenida de los Hoteles, 6. Se representa **el exterior previsto para la reconstrucción**, no la obra que se ve ahora, el interior ni una reproducción del proyecto de ejecución. El Gran Hotel Sardinero, el Hotel Hoyuela, el Casino y el parque quedan intactos. No se construye la pasarela posterior al Hoyuela: consta en las noticias del proyecto, pero no se pudieron verificar la planta y la sección de ejecución. Se conservaron los huecos documentados de planta baja en vez de adivinar cuáles se rasgarán.

## Fuentes

- [Aprobación definitiva, BOC 2025-9394](https://boc.cantabria.es/boces/verAnuncioAction.do?idAnuBlob=426981): obra mayor 112/22, referencia catastral `6737004VP3163F0001GS`. Reposición fiel de fachadas y conservación de volumetría y morfología general, con posible modificación de huecos de planta baja. [BOC 2021-2935](https://boc.cantabria.es/boces/verAnuncioAction.do?idAnuBlob=360249), ficha 2.57: esos huecos se deben ajustar a la documentación gráfica de la modificación. [Nota municipal](https://www.santander.es/content/ayuntamiento-aprueba-forma-inicial-obras-reconstruccion-del-hotel-paris): ámbito de protección y tramitación.
- [Levantamiento láser de GIM Geomatics, septiembre de 2023](https://www.gim-geomatics.com/proyectos/caracterizacion-geometrica-del-hotel-paris-santander/). Fotos principal y patio, escáner 3D y dos alzados con escala, N5 (1:70) y S1 (1:50). Las escalas gráficas dan 15,4 m de ancho en el paño principal, del suelo junto al paño al alero aproximadamente 12 m y al vértice del frontón unos 14 m. No se descargó la nube ni el proyecto de ejecución. Las ventanas laterales y traseras, las chimeneas y la pendiente de la cubierta están simplificadas; las alturas absolutas se ajustan a las cotas del mapa.
- [EFE, noviembre de 2025](https://efe.com/cultura/2025-11-28/hotel-paris-santanderino-va-a-reconstruirse/): dos vistas a pie del original, galerías, rotulación, paneles en rombo, ventanas y frontones. [Diario Montañés, septiembre de 2026](https://www.eldiariomontanes.es/santander/concluye-excavacion-hotel-paris-comienza-reforma-hoyuela-20260903180224-nt.html): excavación terminada y futura conexión trasera. [Seguimiento de diciembre de 2026](https://www.eldiariomontanes.es/santander/cinco-obras-ampliaran-mapa-hotelero-santander-20261205073605-nt.html): parcela de obra, no edificio terminado.
- [Google Maps, vista de satélite](https://www.google.com/maps/place/Hotel+Par%C3%ADs/@43.4717208,-3.7841089,623m/data=!3m2!1e3!4b1!4m6!3m5!1s0xd494ba77873bc9f:0x1974caf01c58236!8m2!3d43.4717208!4d-3.7841089!16s%2Fg%2F11xslt398): confirma sede, patio y relación con Avenida de los Hoteles, el parque y la plaza. Solo contraste, sin extraer imágenes ni texturas de Google.
- [IGN, PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma), mosaico en la parcela de agosto de 2023 (GetFeatureInfo). PNOA 2023 CC-BY 4.0 scne.es. Grounding y comparativa: EPSG:25830, BBOX `436522.12,4813472.255,436618.12,4813536.255`, 1200 × 800, norte arriba. Tejado a cuatro aguas en las alas, encuentro posterior, posición de la verja delantera y patio abierto hacia el norte. La ortofoto no se usa como textura.

## Encaje y control

- `c_32_14`, ancla de Catastro `(1378.120, -1064.255)` y giro Godot `-3.4474°`. Huella de aproximadamente 45,6 × 20,7 m, sin transformar la escala del mapa. Fachadas completas, cuatro miradores, frontones, balcones, rótulos dibujados, cubierta a varias aguas, verja y patio abierto. Se conservan el GTAR de acera existente, la calzada, los pasos, GTAP, MDT y vegetación; el jardín que aparece en PNOA sigue figurando como pavimento del mapa en parte de la parcela. No se puso una segunda superficie por encima. Separación en planta de la envolvente de prueba frente al asfalto y marcas: 1,858 m, sin solape.
- Se recortaron 24 triángulos GTAB cercanos, 24 de LOD y 10 de cubierta, solo las caras cuyos tres vértices son de la parcela del hotel y en sus respectivos grupos 1, 9 y 10. En segunda ejecución no se recortó nada más. `FacadeBuilder` excluye únicamente este edificio; sobre la huella no se encontraron paños procedurales, y la parcela vecina de control conserva 232.
- `HotelParisSmokeTest.gd`: cero fallos. Acera pública 6/6 puntos en ambos sentidos; desde la verja al umbral exterior cerrado, 4/4 en ambos sentidos. Los cuatro recorridos coinciden con el control, hasta el número de pasos físicos. Colisión en las cubiertas y fachada, cierre/gate abierto en su hueco, rayos de identificación a `hotel_paris`, F5, descarga y reentrada con una sola instancia. F1 apaga y enciende la parte visible, como en el resto del mapa; se deja intacto el comportamiento del depurador con las colisiones. En cuatro cámaras con F1, píxeles idénticos a la base.
- En la primera revisión aparecieron dos rótulos espejados y cielo bajo el encuentro de cubierta. Se corrigieron las UV y se cerraron aleros, faldones y testeros inclinados sin cubrir el vano alto de los frontones. Se rehicieron e inspeccionaron la aérea y las tomas a pie. No se probó bicicleta ni se midió rendimiento.

## Repetir

```sh
python pipeline/landmarks/hotel_paris.py
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/HotelParisSmokeTest.gd
CAPTURE_DIR=/tmp/hotel-paris godot --path game --rendering-method gl_compatibility --script res://scripts/tests/HotelParisCapture.gd -- despues aerea,principal,esquina,oeste,patio,cubierta
```

Control sin la intervención: mismos scripts de prueba sobre la base `728ede83`; pasar `-- control` en el smoke test. En el script de captura, un prefijo que contenga `f1` oculta los edificios. La generación requiere Python con NumPy, Pillow, Shapely 2.1 o superior y SciPy.
