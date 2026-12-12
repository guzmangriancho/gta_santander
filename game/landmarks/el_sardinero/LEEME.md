# Campos de Sport de El Sardinero

## Cómo jugar

Este parche se probó sobre `main` en `3ae73d538184284275219e5437de4e92b1c6444d` (El Camello, Puerto Chico y Pereda/Centro Botín ya integrados). Cierra la partida. Desde la raíz del repositorio:

```sh
git apply --check el_sardinero.patch.txt
git apply el_sardinero.patch.txt
```

Usa el nombre que haya guardado tu aplicación de chat si es distinto. Vuelve a abrir el proyecto en Godot 4.7, espera a que termine la importación de las dos mallas y ejecuta la escena principal. `[7]` lleva a la fachada oeste. `[Mayús+7]` lleva al césped en modo peatón. También hay un acceso de juego bajo la tribuna oeste. Las gradas y el terreno de juego son una recreación visual; no incluye vestuarios, oficinas, público ni partido jugable. El escudo está dibujado de forma simplificada y los marcadores son decorativos.

## Datos de base y regeneración

Se utilizaron las 17 partes contiguas del Catastro `5542090VP3154D` para la posición, orientación y contorno exterior. Tres cuerpos separados de la misma referencia se mantienen. No se cambiaron los datos fuente ni el registro de edificios del chunk. Se retiraron las caras de la extrusión genérica dentro del recinto para evitar superficies y colisiones duplicadas. El terreno se ajustó localmente en `c_30_14` y `c_30_15` para que no atraviese el campo ni los fosos. Las alturas de las tribunas son una aproximación visual y la geometría detallada de butacas no reproduce el aforo real.

Los archivos `estadio.glb`, `colision.glb`, `butacas.bin`, `origen.json` y las modificaciones locales de terreno/edificación se generan con `python pipeline/landmarks/el_sardinero.py`. Para regenerar de cero, vuelve primero a los binarios del mundo base. El generador requiere Python 3.11+, NumPy, Shapely 2.1+, Pillow y DejaVu Sans Bold; no son dependencias para jugar.

Prueba local:

```sh
godot --headless --path game --script res://scripts/tests/SardineroSmokeTest.gd
```

## Referencias

- Dirección General del Catastro, Ministerio de Hacienda, a través de las capas ya incluidas en el repo. IGN/SCNE, ortofoto y MDT del repo.
- [WSP, Campos de Sport de El Sardinero](https://www.wsp.com/es-es/proyectos/campos-sport-sardinero): dimensiones del terreno de juego, gradas, fosos y cubierta.
- [Real Racing Club, color de las butacas](https://www.realracingclub.es/noticias/casi-millar-asientos-preferencia-este-el-sardinero-lucen-de-verde-racing) y [última fila de las cuatro tribunas](https://www.realracingclub.es/noticias/el-sardinero-recupera-la-ultima-fila-y-crece-en-790-localidades).
- [El Diario Montañés, fachada y mejoras de 2024](https://www.eldiariomontanes.es/deportes/racing/sardinero-quiere-estadio-altura-aficion-20240816073833-nt.html), [Racinguismo, letras de Tribuna Este](https://www.racinguismo.com/2023/11/letras-racing-tribuna-este.html), [vista aérea del estadio y el Palacio de Deportes](https://commons.wikimedia.org/wiki/File:El_Sardinero_-_Palacio_de_Deportes.jpg) y [foto de la fachada oeste](https://commons.wikimedia.org/wiki/File:Fachada_oeste_Campos_de_Sport_de_El_Sardinero.jpg).

Las fotografías se emplearon como referencia, no se distribuyen en los archivos del juego.
