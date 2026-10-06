# Transcriptor local de video y audio

Convierte la voz de un video o audio en texto **sin subir el archivo a ningún servidor**.
Todo ocurre dentro de tu navegador.

Nació de una necesidad concreta: transcribir la grabación de una clase de dos horas y media
sin mandarla a un servicio de terceros ni pagar por minuto.

---

## Por qué existe

Los transcriptores online tienen tres problemas: hay que **subir** el archivo, casi siempre
**cobran** por minuto, y muchas veces **guardan** el audio. Para una reunión de trabajo, una
consulta médica o una clase grabada, ninguna de las tres cosas es aceptable.

Esta herramienta usa **Whisper** de OpenAI ejecutado localmente mediante
[transformers.js](https://github.com/huggingface/transformers.js). El modelo se descarga una
vez, queda en caché, y a partir de ahí funciona **sin internet**.

| | |
|---|---|
| El archivo no sale de tu máquina | ✅ |
| Gratis y sin límite de minutos | ✅ |
| Funciona sin conexión (tras la primera vez) | ✅ |
| El tamaño del archivo no importa | ✅ |
| Sin instalar nada más que Python | ✅ |

---

## Uso

1. Descarga la carpeta.
2. Doble clic en **`Transcriptor.bat`**.
3. Se abre el navegador. Elige el archivo, el modelo y el idioma.
4. **Transcribir**.

El texto va apareciendo mientras avanza, ventana por ventana. Al terminar puedes copiarlo o
descargarlo como `.txt` o `.vtt` (subtítulos con marcas de tiempo).

### Recortar por tiempo

Los campos **Desde** y **Hasta** (formato `mm:ss`, o `h:mm:ss` para pasar de la hora)
transcriben solo un tramo. Ya **no** hacen
falta para que el archivo quepa en memoria; sirven únicamente para ahorrar tiempo cuando solo
te interesa una parte.

---

## Modelos disponibles

| Modelo | Tamaño | Cuándo usarlo |
|---|---|---|
| Tiny | ~80 MB | Audio claro, quieres velocidad |
| **Base** | ~150 MB | **Equilibrio recomendado** |
| Small | ~500 MB | Audio difícil, varios interlocutores, ruido |

La transcripción va aproximadamente a tiempo real con el modelo Base y unas tres veces más
rápido con Tiny (medido con WebGPU disponible). Una grabación de dos horas con Base tarda,
por tanto, unas dos horas.

---

## Requisitos

- **Chrome**, **Edge**, **Safari 16.4+** o un **Firefox** reciente. Con WebGPU disponible va
  varias veces más rápido; si no, cae a CPU.
- **Python** instalado (solo para servir la página localmente).
- Internet **la primera vez**, para descargar el modelo.

La página muestra al abrirse qué tiene tu navegador y qué no, para que no te enteres a mitad
del proceso.

---

## Por qué hace falta el `.bat` y no basta con abrir el HTML

Esta es la parte interesante, y la que cuesta descubrir.

Si abres `transcriptor.html` con doble clic, el navegador lo carga bajo el protocolo
`file://`. En ese contexto Chrome **bloquea los Web Workers**, y el motor de inferencia
(ONNX Runtime) los necesita para funcionar. La página se ve perfecta, el botón se activa,
pero al pulsar *Transcribir* el modelo nunca carga y no hay ningún mensaje de error obvio.

La solución es servir la página por HTTP, aunque sea desde `localhost`. Eso es todo lo que
hace `Transcriptor.bat`: levanta un `http.server` de Python en el puerto 8742, abre el
navegador y se queda esperando.

La página detecta el caso: si la abres con doble clic, muestra un aviso explicando qué hacer
en vez de fallar en silencio.

---

## Contenido

```
transcriptor-local/
├── Transcriptor.bat              <- el que hay que abrir
├── transcriptor.html             la aplicación completa, en un solo archivo
├── _servidor_transcriptor.py     servidor local mínimo
└── README.md
```

No hay build, ni `npm install`, ni dependencias que instalar.

---

## Detalles técnicos

### El problema del tamaño

La primera versión hacía lo obvio: leer el archivo entero con `arrayBuffer()` y pasárselo a
`decodeAudioData()`. Con un MP4 de 395 MB eso significa cientos de megabytes de archivo más
todo el audio descomprimido a la vez, y la pestaña se caía. Peor aún, el error que salía era
engañoso, porque el fallo se manifestaba como un audio de cero muestras.

La versión actual **no carga el archivo nunca entero**:

1. **`file.slice()`** lee el MP4 en porciones de 1 MB.
2. **MP4Box.js** demultiplexa esas porciones y va soltando los paquetes de audio.
   `releaseUsedSamples()` libera los que ya se entregaron.
3. **WebCodecs (`AudioDecoder`)** descomprime paquete a paquete. Cada `AudioData` se convierte
   a 16 kHz mono y se cierra inmediatamente.
4. El PCM se acumula en un búfer de tamaño fijo hasta completar una ventana de 30 segundos,
   se transcribe, y **se descarta**.

Resultado medido sobre un MP4 real de **395 MB / 2 h 37 min**: para transcribir un tramo de
dos minutos y medio se leyeron **71 MB (18 %)** del archivo y el pico de memoria fue de
**336 MB**, la mayor parte del propio modelo. La versión anterior ni siquiera llegaba a
empezar.

### Los dos frenos

Que la memoria quede acotada no sale gratis: hay que frenar al productor.

- **Freno de la cola de audio.** El lector se detiene mientras haya más de dos minutos de
  audio decodificado esperando turno.
- **Freno del decodificador.** Este es el que no es obvio. `AudioDecoder.decode()` acepta
  trabajo sin límite y devuelve el control enseguida, así que vigilar solo el audio ya
  decodificado no sirve: en una prueba, el archivo entero acabó encolado *dentro* del
  decodificador mientras la cola de audio parecía vacía, con 637 MB de memoria. Hay que
  vigilar también `decodeQueueSize`.

### Nada de `setTimeout` en el bucle

La coordinación entre el lector y el transcriptor se hace con señales explícitas
(promesas que el productor resuelve), no sondeando con temporizadores.

El motivo es concreto: en una pestaña de segundo plano el navegador estrangula `setTimeout`
hasta una vez por minuto. Con temporizadores, cambiar de pestaña durante una transcripción
larga la dejaba prácticamente parada. Para ceder el hilo sin temporizadores se usa
`MessageChannel`, que no sufre ese recorte.

### El búfer de audio

El decodificador entrega un fotograma cada ~21 ms de audio. Reconstruir el búfer en cada
entrega costaba una copia completa unas 47 veces por segundo de audio: comportamiento
cuadrático que disparaba la memoria a 1,4 GB y frenaba todo. El búfer es ahora fijo con dos
índices, así que anexar y consumir son de coste constante.

### Sobrevivir a una grabación de horas

Que la memoria esté acotada no basta si el proceso dura dos horas y media: en ese tiempo pasan
cosas. El navegador trae un **ahorro de memoria** que descarta pestañas de segundo plano cuando
el equipo va justo de RAM, y cuando lo hace la página desaparece sin dejar error ni informe de
fallo — parece que «se paró» sin motivo.

Tres medidas, de menos a más fiable:

1. **Wake Lock**, para que la pantalla no se apague.
2. **Un tono inaudible** mientras trabaja (volumen 1/10000). El navegador no descarta una
   pestaña que está emitiendo sonido. Por eso aparece el icono de altavoz en la pestaña.
3. **Guardado automático tras cada ventana.** Las dos anteriores son peticiones al navegador y
   puede ignorarlas; esta no depende de él. Al reabrir la página, si quedó una transcripción a
   medias, se ofrece recuperarla y se indica en qué minuto poner «Desde» para continuar. Ese
   texto ya no se pierde al volver a pulsar *Transcribir*: si la nueva pasada es del mismo
   archivo y empieza más adelante, lo nuevo se le añade en vez de reemplazarlo.
4. **Un vigilante.** Si pasa más de minuto y medio sin cerrarse una ventana —la inferencia
   puede colgarse cuando al equipo le falta memoria— la línea de estado lo dice, en lugar de
   quedarse en silencio aparentando que trabaja. Solo cuenta el tiempo de la transcripción:
   bajar medio giga de pesos o montarlos en la sesión puede llevar varios minutos la primera
   vez, y eso no es un atasco. El aviso viaja pegado al mensaje de estado, porque el
   decodificador lo repinta cada vez que lee un trozo y un aviso suelto duraba un instante.

Además, la línea de estado muestra el tiempo transcurrido y una estimación de lo que falta. La
estimación se calcula con el ritmo real de la **transcripción**, no con la posición del
demultiplexado: cuando se usa «Desde», el demux corre muy por delante y una regla de tres sobre
su posición da tiempos sin sentido.

### Otros detalles

- **Ventanas y solape.** Se transcriben ventanas de 30 s con 2 s de solape. Para no duplicar
  frases se descarta lo que ya estaba transcrito, mirando dónde **termina** cada segmento y no
  dónde empieza: Whisper abre casi siempre su primer segmento en 0.00, así que filtrar por el
  arranque tiraba entero el primer segmento de cada ventana —durase lo que durase— y faltaba
  texto en cada salto.
- **Frases repetidas.** Sobre los silencios el modelo se engancha y devuelve la misma frase una
  y otra vez. Las repeticiones consecutivas se colapsan en un solo segmento.
- **Precisión de los pesos.** Con WebGPU el codificador va en `fp32` y el decodificador en `q4`.
  Entero en `fp32`, el modelo Small ocupa casi 1 GB sobre una gráfica integrada —que tira de la
  RAM del equipo— y la transcripción se cuelga a mitad sin dar ningún error.
- **Remuestreo.** Se promedian las muestras que caen en cada paso (filtro de caja) en lugar de
  tomar una de cada tres: actúa como paso-bajo rudimentario y evita el aliasing.
- **Marcas de tiempo.** Con `return_timestamps: true` cada segmento trae su intervalo, al que
  se suma el desplazamiento de la ventana para que corresponda al video original.
- **Respaldo.** Para MKV, AVI o navegadores sin WebCodecs se usa `decodeAudioData`, que sí
  carga todo en memoria. La página avisa de cuál de las dos rutas va a usar en cuanto eliges
  el archivo.

---

## Si algo falla

| Síntoma | Causa |
|---|---|
| Aviso rojo al abrir | Lo abriste con doble clic; usa `Transcriptor.bat` |
| Se paró solo a mitad | El navegador durmió la pestaña por falta de memoria. Reabre la página y recupera lo guardado; desactiva el ahorro de memoria para este sitio |
| Dice que lleva rato sin cerrar una ventana | Falta de memoria, o un modelo demasiado grande para el equipo: cierra otras pestañas o baja de modelo. Lo transcrito está guardado |
| Se queda en la última ventana con el audio ya leído | Pasa con grabaciones largas: el cierre final puede colgarse. Pulsa **Detener**; el texto se conserva entero y el estado pasa a «Listo» |
| Sale el icono de altavoz | Es el tono inaudible que evita que duerman la pestaña. Normal |
| Aparece la página vieja tras actualizar | Recarga con `Ctrl` + `Shift` + `R` |
| «No se pudo descargar el motor» | Sin internet en la primera ejecución, o red que bloquea el CDN |
| «El navegador se quedó sin memoria» | Es un formato sin ruta de streaming (MKV, AVI): conviértelo a MP4 |
| «El archivo no tiene pista de audio» | El contenedor solo trae video |
| No encuentra Python | Instálalo marcando *Add Python to PATH* |
| Transcripción imprecisa | Prueba el modelo Small, o revisa que el idioma sea el correcto |

---

## Licencia

MIT. El modelo Whisper es de OpenAI (MIT), transformers.js de Hugging Face (Apache 2.0) y
MP4Box.js de Telecom Paris (BSD-3).

Hecho por [Cristian Carrera](https://github.com/Criscarr26).
