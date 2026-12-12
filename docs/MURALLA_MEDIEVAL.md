# Centro Arqueológico de la Muralla Medieval — acceso

Solo el acceso exterior en la Plaza Porticada: ascensor acristalado bajo un
arco de la galería este, boca de escalera con antepecho acristalado y tótem
azul. Sin escena subterránea y sin tocar la plaza ni la galería.

- Generador: `pipeline/landmarks/muralla_medieval.py`
- Zona: `assets/mapa/zonas/centro/muralla_medieval/`
- Origen local O=(-393.24, 8.54), tangente T=(.99582,-.09132), cota BASE=5.175.
- El ascensor (1.83x1.30 m, 4.15 m de altura) ocupa un vano entre pilares
  existentes; la escalera (2.61x1.40 m) queda al sur, cerrada con antepecho
  de vidrio; el tótem (0.43 m) junto al ascensor, nunca sobre el cuadrado abierto.
- Referencias: turismo.santander.es (centro arqueológico), Tur4all 99596,
  ortofoto PNOA (IGN).
- Pruebas: `CentroSmokeTest -- muralla` (ascensor, antepecho, tótem y cuadrado
  despejado) y `MurallaCapture` (aérea, esquina, este, pasaje). La comprobación
  de la terraza de Porticada ya fallaba antes (ver BANCO_CUBIERTA.md).
