# Palacio de Correos y plaza de las Farolas

Recreación exterior del edificio completo de Alfonso XIII, con las dos torres poligonales, cubierta de teja alrededor del lucernario, aleros, banda ocre, reloj, arcos, escalinata y marquesina. El portal está cerrado y no hay interior jugable. La plaza conserva su superficie peatonal nativa y recibe el busto y farolas de tres globos; el mobiliario es representativo. No se añade adoquín, calzada, bordillo ni marca, y se conservan los edificios vecinos.

## Causas y comprobaciones

- Se sustituye la parcela `4826401VP3142F`: se retiran 330 triángulos nativos del edificio genérico. Los grupos y vértices existentes se conservan; no se modifica el terreno, la malla peatonal, carreteras ni el controlador.
- Las primeras ventanas tenían parpadeo por marco y vidrio coplanares. Se escalonaron las superficies y se modeló cada arco como un semicírculo con su propio marco. Los aleros norte y oeste de la primera versión se proyectaban hacia los viales: se ajustaron sin mover calles. La verificación proyecta los triángulos de los cuatro GLB sobre las calzadas nativas GTAR: separaciones mínimas de 0,326 m en el edificio, 0,426 m en su colisión, 4,204 m en el mobiliario y 5,024 m en su colisión.
- El mobiliario usa coordenadas relativas al mismo origen que el edificio, para que el chunk correcto lo cargue y descargue. F1 retira el edificio completo y conserva busto y farolas. Se comprobó a pie, en ambos sentidos, el acceso a la fachada y los recorridos por la explanada, sin usar como punto de arranque un borde o una jardinera de la plaza original.
- Generación: `PYTHONPATH=pipeline/landmarks python pipeline/landmarks/correos.py --trim-native` (requiere NumPy, Pillow y Shapely 2.1+), `python pipeline/sync_game_assets.py --mode link` e importación en Godot. `CorreosSmokeTest.gd` comprueba las rutas citadas, colisión de portal, torre y pedestal, F1, y descarga y recarga del chunk sin duplicados. `CorreosCapture.gd`: aérea y dos vistas a pie; admite `f1`.

## Referencias

- [Turismo de Cantabria: Edificio de Correos](https://turismodecantabria.com/lugar-interes/edificio-de-correos/).
- [Vista frontal](https://yourtourguide.es/en/cantabria/santander/santander-delegacion-de-correos) y [vista desde la plaza](https://www.verpueblos.com/cantabria/cantabria/santander/foto/1813284/), consultadas como referencia, no redistribuidas.
- Ortofoto PNOA (IGN / SCNE, CC BY 4.0), EPSG:25830, `434691.5,4812317.5,434771.5,4812397.5`: 80 × 80 m, norte arriba. Centro equivalente en el juego: `(-460.5,82.5)`.
