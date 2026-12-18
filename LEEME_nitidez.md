# Nitidez al acercar el mapa (parche v3, diciembre de 2026)

**Problema.** Cada portal pinta las sombras en un lienzo de 1000 × 1000 píxeles, uno por cada celda de 2 m
del MDS02. Al acercarse, el portal no vuelve a pintar: solo amplía ese lienzo (hasta 12 aumentos) y el
navegador lo estira y lo suaviza. Por eso, de cerca, el mapa se ve desenfocado.

**Arreglo.** `parche_nitidez.py` añade a cada portal un segundo lienzo que se vuelve a pintar, a la resolución
real de la pantalla, solo con la parte visible del mapa. Cada píxel interpola los mismos datos que ya usa el
portal (altura del MDS02, superficie de sombra, iluminación, relieve y máscara de mar) y decide sol o sombra
a esa escala. Los bordes de las sombras quedan limpios en lugar de escalonados y borrosos. Funciona en las
tres vistas (sombra en un instante, horas de sol del día, vivienda edificio a edificio). No cambia el cálculo
del sol ni los datos, y sigue sin dependencias externas.

![Antes y después, Arona, 21 de junio a las 19:30, 10 aumentos](docs/nitidez_antes_despues.png)

**Límite.** El dato sigue siendo de 2 m: el parche dibuja mejor lo que hay, no añade detalle. Las esquinas de
los edificios salen algo redondeadas, y el relieve de fondo sigue siendo suave porque ese es su detalle real.

## Cómo aplicarlo a todos los portales

En la carpeta completa del portal (la del servidor, con los 126 HTML):

```bash
python3 parche_nitidez.py /ruta/a/shadows
```

Solo usa la biblioteca estándar de Python 3. Modifica los ficheros en su sitio, así que conviene hacerlo
sobre una copia. Se puede repetir sin problema: si el bloque ya está, lo sustituye. Los ficheros que no son
portales de sombras (el índice, por ejemplo) los deja igual.

Los portales los genera `build_sombras.py`. Para que el arreglo no se pierda al regenerarlos, hay que añadir
el bloque `<!-- nitidez v3 -->` a la plantilla de ese script, o volver a pasar este parche después de cada
generación.
