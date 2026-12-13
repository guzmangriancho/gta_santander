# Iglesia de la Consolación (Calle Alta)

Recreación de la portada barroca (1757-1773, Francisco Pérez del Hoyo) y su encaje con las casas y la acera de la Calle Alta. Ref. catastral 4324023VP3142C, chunk c_27_11.

## Qué se modela
- Portada: gran arco de medio punto empotrado, puerta con abanico, friso con las cabezas de San Emeterio y San Celedonio, cornisa, hornacina con estatua entre volutas, frontón y cruz; espadaña de dos campanas con frontón.
- Tambor curvo de sillería en la esquina este, ala oeste retranqueada de mampostería con sillares en las esquinas, nave con tejado a dos aguas, anexos sur y edificio oeste según sus partes catastrales.
- Atrio elevado sobre la calle con muro de contención, verja de hierro con pilares de piedra y dos accesos: rampa a la puerta (umbral catastral 28,45 m) y rampa de la verja; rampa interior del pórtico.

## Causas y comprobaciones
- Suelos del atrio/pórtico a 27,90 m (umbral 28,45 m): las gradas discretas del primer intento bloquearon al peatón. Se usaron rampas cuña de unos 26° y se dividió el suelo del pórtico donde la rampa interior encuentra el umbral. La prueba de bajada sitúa al peatón sobre el suelo elevado medido; la rutina normal de teletransporte ajusta su altura a terreno y calzada, por debajo del pórtico. No se cambió el controlador.
- La envolvente catastral toca 0,87 m² de la acera nativa en la esquina NE del edificio oeste: se retranquea esa parte 0,35 m (nunca la calle).
- Huecos de terreno entre el muro del atrio y la acera nativa: el muro baja hasta 26,85 m y llega a v=0,66 m para cerrar el resquicio verde.
- Malla nativa GTAB recortada con la envolvente exacta; verificación `ConsolacionSmokeTest.gd`: un solo edificio de zona, fachadas nativas de la parcela suprimidas, subida y bajada entre la acera y la puerta, ida y vuelta por la verja al atrio, IDs de inspección en suelos y puerta, F1/F5/streaming y cuatro rutas nativas de Calle Alta sin cambios con y sin colisión. Los pasos con bordillo conservan el comportamiento original. F1: cinco pares con y sin el edificio idénticos píxel a píxel. Calzada: distancia mínima 1,786 m e intersección 0 m²; marcas: 3,234 m (malla visible) y 3,295 m (colisión).
- Los paños del arco sobrepasaban la altura de cierre original, dejando huecos y caras invertidas. Se reconstruyeron las enjutas y jambas, se cerraron los encuentros del tambor y se triangularon las cubiertas a ambos lados de su cumbrera para evitar caras cruzadas. El tambor tenía una mezcla de coordenadas locales y absolutas en el ápice; se corrigió y se activó la comprobación GTAR antes de exportar.
