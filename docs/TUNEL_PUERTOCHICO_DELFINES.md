# Túnel de Casimiro Sáinz–Los Delfines

Candidato local. Eje OSM 22934122. Un tubo abovedado, un carril por sentido, acera peatonal al oeste y carril ciclista al este. Boca sur con acabado corten y norte caliza. El perfil, los anchos de acera, la sección y el gálibo del juego son estimaciones, no un levantamiento del túnel real. La pendiente de los empalmes se ajusta a los datos ya presentes en el juego. Los extremos se extienden hasta la malla receptora real (al norte, el eje medio de las dos ramas tras el cruce) y se ajustan a ella en cota, peralte y tangente con `pipeline/tunnels/portal_grade.py`; la ruta de prueba llega más allá de cada empalme.

- [Ayuntamiento de Santander, distribución de aceras](https://www.santander.es/content/junta-aprobara-lunes-proyecto-del-carril-bici-entre-frente-maritimo-castros)
- [Contratista, acabados de las bocas](https://sadisa.es/proyectos/98-fase-tunel-casimiro-sainz-en-avda-de-los-castros-santander)
- [Eje de OpenStreetMap](https://www.openstreetmap.org/way/22934122)

Generador: `python -m pipeline.tunnels.bore pipeline/tunnels/sites/puertochico_delfines.json --base /copia/limpia`. Usa la misma triangulación de terrenos y escritura de mallas que el sistema de Centro Botín, con variante de perfil longitudinal y bóveda. Si la parcela ya tiene un contorno personalizado, recorta ese contorno en las bocas, sin regenerar el resto. No hay cambio en el mar ni se regenera Botín. El grafo general mantiene la red y las cotas originales; las rutas de prueba usan el perfil modelado. Se ha probado el paso del jugador con el coche, no tráfico autónomo.

Pruebas: `godot --headless --path game --fixed-fps 60 --script res://scripts/tests/SingleBoreSmokeTest.gd -- puertochico_delfines`. Regresión de ajuste: `python -m unittest pipeline.tunnels.test_portal_grade`. Vista de mallas: `godot --path game --rendering-method gl_compatibility --script res://scripts/tests/SingleBorePreview.gd -- sur` (también `norte` e `interior`, con `CAPTURE_DIR` definido). La vista desactiva materiales de paisaje para inspeccionar geometría.
