# Embarcadero de Los Reginas en El Puntal

Es el embarque estacional en la orilla de la bahía, al oeste del chiringuito Tricio. No es el muelle de Somo pueblo ni el lado de la playa abierto al mar. Se reconstruye la pasarela verde de tablas, sobre pilotes arriostrados, con barandillas rojas y su extremo bajo de embarque. Se conserva Tricio y no se añaden barcos, vehículos, navegación ni transporte automático. El extremo queda cerrado mientras no exista destino de embarque en el juego.

## Forma y ajuste en el mundo

- [Los Reginas, recorrido de El Puntal](https://www.losreginas.com/rutas-en-barco-a-la-playa-de-el-puntal/) identifica el servicio. La [serie fotográfica local](https://tufotodesantanderengrande.es/cantabria/fotos-embarcadero-playa-puntal-ribamontan-mar/) muestra los pórticos de madera arriostrados y el perfil longitudinal. La [foto de la pasarela desde el agua](https://eltomavistasdesantander.com/2018/07/10/aqui-va-la-historia-del-embarcadero-que-reparte-toneladas-de-felicidad-a-los-santanderinos/) muestra el tablero de tablas, las barandillas rojas y el letrero verde. El texto del letrero en juego es propio, no una transcripción de la foto.
- [Ortofoto PNOA, IGN/SCNE en EPSG:25830](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=437410%2C4811735%2C437710%2C4811990&WIDTH=1500&HEIGHT=1275&FORMAT=image%2Fpng). El eje va desde XZ de juego `(2334.2,505.0)` hasta aproximadamente `(2287.7,578.5)`; no se usa el largo del barco visible en la ortofoto para prolongar el tablero. El desarrollo entre ambos puntos es de unos 87 m, más un encuentro visual de 1,55 m en la arena.
- Rasante de juego: +1,685 m al inicio, +1,88 m en el tablero central y +0,67 m al final; nivel de mar 0,0 m. Se probó la colocación sobre el terreno del juego, que tiene una cota de mar única y no reproduce el mismo intermareal que la ortofoto de bajamar. No son cotas de obra. El relleno visible sigue siendo arena original, sin modificar playa, terreno, agua o edificios.
- El paseo tiene un colisionador continuo propio; los cierres documentados se mantienen. Los pilotes se ajustan visualmente al lecho sin añadir obstáculos a la zona de baño. El retorno del jugador se prueba hasta pisar la arena original.

## Reproducir

```sh
python pipeline/landmarks/puntal_los_reginas.py
godot --headless --path game --disable-render-loop --fixed-fps 120 \
  --script res://scripts/tests/PuntalReginasSmokeTest.gd
CAPTURE_DIR=/ruta/capturas godot --path game --rendering-method gl_compatibility \
  --script res://scripts/tests/PuntalReginasCapture.gd -- despues aerea,paseo,muelle,agua
```
