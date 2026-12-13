# Césped base del terreno

El suelo que ya se dibujaba como hierba reutiliza el albedo de los parterres de Jardines de Pereda, un verde oliva más sobrio con grano. Se usa la misma textura del repositorio (`assets/biblioteca/local/centro/pereda/texturas/jardines_geometria/cesped/cesped_albedo.png`) y la escala comprobada en las UV del modelo: una repetición cada 3,8 m. El shader añade variación leve de tono a mayor escala; los mipmaps y el sesgo a distancia atenúan la repetición en panorámicas.

Es un cambio de material, no de clasificación ni de geometría. Los parques y jardines modelados conservan sus propios materiales. El suelo del agua, las playas y las laderas rocosas conservan la prioridad; las máscaras de costa y pavimento se aplican después. El césped general entra gradualmente entre 2,2 y 3,5 m, en pendientes donde antes se dibujaba césped. El material es compartido por los niveles de detalle cercano y lejano. Si falta el archivo, mantiene el color anterior y avisa.

Comparativas reproducibles con `PeredaGrassCapture.gd` desde la raíz del juego: usar `-- matalenas matalenas`, `-- magdalena magdalena`, `-- vaca vaca` o `-- pereda pereda`. Cada par usa cámara, luz y geometría idénticas; la única diferencia es activar el material.
