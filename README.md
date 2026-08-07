# Transcriptor local de video y audio

Convierte la voz de un video o audio en texto **sin subir el archivo a ningún servidor**.
Todo ocurre dentro de tu navegador.

Nació de una necesidad concreta: transcribir la grabación de una clase de dos horas sin
mandarla a un servicio de terceros ni pagar por minuto.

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
| Sin instalar nada más que Python | ✅ |

---

## Uso

1. Descarga la carpeta.
2. Doble clic en **`Transcriptor.bat`**.
3. Se abre el navegador. Elige el archivo, el modelo y el idioma.
4. **Transcribir**.

Al terminar puedes copiar el texto o descargarlo como `.txt` o `.vtt` (subtítulos con marcas
de tiempo).

### Recortar por tiempo

Los campos **Desde** y **Hasta** (formato `mm:ss`) transcriben solo un tramo. En una grabación
larga esto es la diferencia entre esperar media hora y esperar dos minutos — y evita que el
navegador se quede sin memoria.

---

## Modelos disponibles

| Modelo | Tamaño | Cuándo usarlo |
|---|---|---|
| Tiny | ~80 MB | Audio claro, quieres velocidad |
| **Base** | ~150 MB | **Equilibrio recomendado** |
| Small | ~500 MB | Audio difícil, varios interlocutores, ruido |

---

## Requisitos

- **Chrome** o **Edge**. Con WebGPU disponible va varias veces más rápido; si no, cae a CPU.
- **Python** instalado (solo para servir la página localmente).
- Internet **la primera vez**, para descargar el modelo.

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

No hay build, ni `npm install`, ni dependencias que instalar. `transcriptor.html` es un
archivo autocontenido de unas 300 líneas.

---

## Detalles técnicos

**Decodificación del audio.** El archivo se decodifica directamente a 16 kHz mono usando un
`OfflineAudioContext` creado a esa frecuencia, en vez de decodificar a 48 kHz estéreo y
convertir después. Reduce la memoria a la sexta parte, que en un video de una hora es la
diferencia entre funcionar y que la pestaña se caiga.

**Transcripción larga.** Whisper procesa ventanas de 30 segundos. Se usa `chunk_length_s: 30`
con `stride_length_s: 5`, de modo que las ventanas se solapan y no se pierden palabras en los
cortes.

**Marcas de tiempo.** Con `return_timestamps: true` cada segmento trae su intervalo, que es lo
que permite generar el `.vtt`. Si se recortó por tiempo, se suma el desplazamiento para que
las marcas correspondan al video original y no al fragmento.

---

## Si algo falla

| Síntoma | Causa |
|---|---|
| Aviso rojo al abrir | Lo abriste con doble clic; usa `Transcriptor.bat` |
| «No se pudo cargar el motor» | Sin internet en la primera ejecución, o red que bloquea el CDN |
| Se queda sin memoria | Video muy largo: usa **Desde** y **Hasta** |
| No encuentra Python | Instálalo marcando *Add Python to PATH* |
| Transcripción imprecisa | Prueba el modelo Small, o revisa que el idioma sea el correcto |

---

## Licencia

MIT. El modelo Whisper es de OpenAI (MIT) y transformers.js de Hugging Face (Apache 2.0).

Hecho por [Cristian Carrera](https://github.com/Criscarr26).
