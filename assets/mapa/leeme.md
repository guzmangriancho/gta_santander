# Mapa · colocaciones por zona

Aquí va dónde se coloca cada cosa, separado de los archivos del modelo o la textura (que se guardan una sola vez en `assets/biblioteca/`). Aún no hay zonas creadas.

Una carpeta por zona, por ejemplo `zonas/sardinero/el_camello/`, con solo los archivos que necesite:

- `zona.json`: límites y versión de la zona.
- `objetos.json`: piezas una a una: ID del modelo, posición, giro y escala.
- `tramos.json`: repeticiones a lo largo de una línea (farolas, bolardos, barandillas): línea, módulos y separación. En barandillas, dos tramos contiguos comparten poste.
- `areas.json`: reparto dentro de un polígono (vegetación): polígono, densidad y semilla.
- `fachadas.json`: cara de fachada, patrón de ventanas (pisos, separación, márgenes) y excepciones.
- `superficies.json`: material por cara o paño de suelo, con repetición en metros, giro y desplazamiento.
- `ajustes_terreno.json` (opcional).

Las piezas se apoyan en el suelo y se mantienen verticales; en pendiente se ajusta cada tramo al terreno. Editar una colocación es editar el archivo de su zona, sin tocar código ni la biblioteca.

Zonas previstas: `sardinero/el_camello`, `centro/canadio`, `mortera`, `aeropuerto/parayas`. Cañadío, Mortera y Parayas repiten solo los archivos que necesiten, no la biblioteca.

Los datos GIS (`datos_reales/`) quedan aparte: no mezclar Catastro, ortofoto ni relieve original con los modelos del juego.
