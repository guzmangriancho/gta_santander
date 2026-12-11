> **Ubicacion en este repo:** los GLB estan en `modelos/<familia>/` (ya no en `glb/`), salvo dos piezas locales: `banco_sardinero_camello` en `../local/sardinero/el_camello/modelos/mobiliario/` y `banco_azul_piquio` en `../local/sardinero/piquio/modelos/mobiliario/`. El catalogo (`catalogo_kit_v4.json` / `.csv`) ya guarda las rutas nuevas en `archivo`.

# Santander · Kit low poly v4

**230 modelos GLB:** 176 nuevos, 53 conservados de v3 y el banco azul de El Camello corregido. Solo objetos fijos, vegetación y módulos de adorno. No incluye coches, furgonetas, remolques ni carritos, ni piezas móviles del aeropuerto.

## Para empezar

1. Abre `catalogo.csv` para filtrar por familia o busca el ID de una pieza. `catalogo.json` añade las cotas locales `min`/`max`, el tipo de anclaje, las medidas de encaje y la referencia. `Santander_v4_230_piezas.jpg` muestra cada GLB una vez, por familia. Los encuadres no comparten escala.
2. Importa los `.glb` que necesites, no la carpeta entera de golpe. Son glTF 2.0 independientes. Metros aproximados, Y arriba, +Z hacia delante en los modelos nuevos. Comprueba escala y orientación con el banco y una farola antes de colocar muchas copias.
3. Las piezas con anclaje `suelo` tienen el punto de apoyo en Y=0. En bancos, farolas y postes puedes ajustar la altura sin deformarlos. Las casetas y marquesinas necesitan suelo local razonablemente plano; no tienen cimientos ni un parche de terreno. En elementos para carretera o prado, gira y escalona tramos cortos si cambia la pendiente. `murete_seco_*`, `cierre_*` y `quitamiedos_*` son tramos rectos: no se curvan ni siguen el relieve solos.
4. Las escaleras de desnivel y los antiguos módulos con retales de fachada no están en v4. Los bordillos, sumideros, muretes y quitamiedos se apoyan sobre el nivel que determines en el editor; no cambian la malla del terreno.

## Ventanas sobre edificios existentes

- `marco_vano_*`, `vidrio_vano_*` y `contraventanas_vano_*` son archivos separados. Empareja sus sufijos (`s`, `m` o `l`) y ponles la misma posición, rotación y escala. El arco tiene marco y vidrio propios, ambos con sufijo `arco`. El origen común va abajo y al centro del vano; el plano de montaje está en Z=0 y la cara exterior mira a +Z. Las contraventanas vienen abiertas como un par estático, sin muro.
- Tamaños nominales de marco (ancho × alto): `s` 0,90 × 1,15 m; `m` 1,20 × 1,45 m; `l` 1,80 × 1,42 m; `arco` 1,06 × 1,52 m. Si el hueco mide distinto, ajusta X e Y al conjunto, no a cada pieza por separado. El vidrio estilizado es opaco de color, no un material transparente ni un sistema de reflejos.
- Los GLB no abren huecos ni recortan la malla del edificio. Para una ventana pintada, coloca el conjunto delante de la fachada y ajusta Z si se superpone con otra geometría. Para un hueco real, adapta el edificio en tu editor. El alféizar, la reja y las barandillas son extras sueltos; alinea las barandillas al forjado que ya tengas. La pared de la captura es solo de prueba, no se incluye.

## Si ya usabas v3

- Sustituye `glb/banco_sardinero_camello.glb` por el de v4 si quieres quitar los reposabrazos. Mantiene el mismo ID; se conserva el lateral curvo por debajo del asiento.
- Los 53 modelos retenidos conservan sus archivos originales. Se dejaron fuera 29 de v3, incluidos la escalinata, las fachadas con retales de pared y el conjunto de terraza. Si ya los importaste no tienes que moverlos ni borrarlos: este ZIP no modifica el proyecto. Para añadir solamente lo nuevo, filtra `lote=4` en el catálogo. El banco corregido aparece como `4_revision`.

## Al poblar un mapa grande

- Reutiliza mallas e instancia por modelo/material si tu motor lo permite; añade colisión simple solo donde afecte al jugador. Pon farolas y bolardos verticales aunque la calle tenga algo de peralte. Deja las transiciones de escalera, bordillo e infraestructuras largas para cuando puedas medir el terreno real del mapa.
- Los modelos nuevos tienen entre 16 y 2.312 triángulos por pieza, con 1 a 12 primitivas en total según la pieza. No se incluyen texturas externas, UV, colisiones, luces de escena, animaciones ni LOD. La barrera de parking y las portillas se exportan en posición fija; los paneles neutros no incluyen rótulos de destinos. Los vidrios de las marquesinas TUS tienen transparencia sencilla, sin reflejos reales. Las balizas son decorativas. No se ha probado el importador ni el rendimiento en el motor del juego.

## Referencias de diseño

- [Paseo de El Camello, Street View](https://www.google.com/maps?layer=c&cbll=43.47044,-3.77688): el banco confirmado por Guzmán. La ausencia de reposabrazos se aplicó según su corrección; color, medidas y detalles son aproximados. [Paseo Marítimo, foto de la Menina](https://descubresantander.es/wp-content/uploads/2025/12/paseo-maritimo-santander-menina_11zon.webp): referencia de v3 del banco marrón, un modelo distinto.
- [Patrimonio cultural del Valle del Miera](https://vallespasiegos.org/patrimonio-cultural-miera/) y [Liérganes, Turismo de Cantabria](https://turismodecantabria.com/lugar-interes/lierganes/): contexto de los corredores y balcones montañeses. La baranda de solana y las demás piezas son diseños estilizados, no copias de edificios concretos.
- [Aena, parking del Aeropuerto Seve Ballesteros-Santander](https://www.aena.es/es/seve-ballesteros-santander/parking/parking-del-aeropuerto.html): contexto para la barrera y el cajero. El lote de aeropuerto es de ambientación genérica, no un levantamiento de la terminal ni de la plataforma.
- Paradas de Santander: [Casimiro Sainz](https://www.eldiariomontanes.es/santander/empresa-riu-instalara-marquesinas-paradas-demanda-viajes-20250822071242-nt.html), [marquesina verde de arco y poste solar](https://www.santander.es/content/comienza-instalacion-150-nuevos-paneles-informativos-marquesinas-del-tus), [marquesina de acero del MetroTUS](https://www.eldiariomontanes.es/santander/nuevas-marquesinas-metrotus-20171126222455-ntvo.html) y [marquesina verde de barrio](https://www.santander.es/content/tus-inicia-obras-instalar-41-nuevas-marquesinas-largo-toda-red). El poste sin cubierta es una interpretación, no una parada numerada. Sin anuncios, marcas ni líneas reales. Las medidas son aproximadas, incluido el encaje en la acera.
- [Árboles de Mataleñas](https://eltomavistasdesantander.com/2013/07/09/arboles-de-altura-en-matalenas/) y [Jardines de Pereda y Castelar](https://turismodecantabria.com/lugar-interes/paseo-y-jardines-de-pereda-y-calle-castelar/): inspiración vegetal.
