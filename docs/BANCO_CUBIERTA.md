# Cubierta del antiguo Banco Santander (Paseo de Pereda)

La cubierta anterior dibujaba remates en cada división catastral. Algunas divisiones son interiores y sus cornisas y barandillas atravesaban los faldones. La fachada se cierra ahora en el contorno exterior, con una cornisa común, dos cuerpos de pizarra a cuatro aguas y un tramo central más bajo. El remate sobre el arco, los pináculos, las cuatro figuras y la bandera son simplificados. La bóveda y su moldura se unen a las caras reales del muro sin cerrar el paso.

## Referencias

- [PNOA histórico 2017, recorte de 95 × 95 m](https://www.ign.es/wms/pnoa-historico?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=PNOA2017&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=434958,4812396,435053,4812491&WIDTH=950&HEIGHT=950): dos tejados inclinados y cuerpo central. Obra derivada de PNOA 2017, IGN / SCNE, CC BY 4.0.
- [Fotografía histórica desde el paseo](https://lugaresextraordinarios.com/lugar/edificio-banco-de-santander): cornisa, pináculos, figuras y perfil de la fachada sobre la bóveda.
- [Faro Santander, David Chipperfield Architects](https://davidchipperfield.com/projects/paseo-de-pereda-912): vista oblicua fotografiada y diferencias con la reforma terminada en 2026. La versión del juego conserva la configuración anterior, sin pabellón, lucernarios ni instalaciones de azotea. No reproduce el museo actual.

## Verificación

```sh
python pipeline/landmarks/banco_santander.py --models-only
python pipeline/sync_game_assets.py
CAPTURE_DIR=/tmp godot --path game --script res://scripts/tests/BancoCapture.gd -- banco
python pipeline/materiales/verificar_glb.py --inventario
```

`BancoCapture` verifica las cotas de colisión de las dos cumbreras, los faldones, el tramo central y el remate. `CentroSmokeTest` verifica que la bóveda siga abierta a altura de peatón y que la fábrica encima del arco siga teniendo colisión. La comprobación de la terraza de Porticada ya falla sin este cambio. No se modifican los datos de las calles, terrenos o plazas.
