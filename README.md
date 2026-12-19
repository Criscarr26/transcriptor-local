# Local audio and video transcriber

Turns the speech in a video or audio file into text **without uploading the file to any server**.
Everything happens inside your browser. The interface is in Spanish.

It came from a concrete need: transcribing a two-and-a-half-hour class recording without sending it to a
third party or paying per minute.

It runs OpenAI's **Whisper** locally through
[transformers.js](https://github.com/huggingface/transformers.js). The model is downloaded once and
cached; after that it works offline.

## Usage

1. Download the folder.
2. Double-click **`Transcriptor.bat`**. The browser opens.
3. Choose the file, the model and the language, then press **Transcribir**.

Text appears window by window. When it finishes you can copy it or download it as `.txt` or `.vtt`
(subtitles with timestamps). The **Desde** and **Hasta** fields (`mm:ss` or `h:mm:ss`) transcribe only a
section.

| Model | Size | When to use it |
|---|---|---|
| Tiny | ~80 MB | Clear audio, speed matters |
| **Base** | ~150 MB | **Recommended balance** |
| Small | ~500 MB | Difficult audio, several speakers, noise |

With WebGPU, Base runs at roughly real time and Tiny about three times faster.

## Requirements

- Chrome, Edge, Safari 16.4+ or a recent Firefox. WebGPU makes it several times faster; otherwise it falls
  back to the CPU.
- Python, only to serve the page locally.
- Internet the first time, to download the engine and the model.

## Why a `.bat` and not just the HTML file

Opened with a double click, the page loads under `file://`, where Chrome **blocks the Web Workers** that
the inference engine (ONNX Runtime) needs. The page looks fine, but the model never loads and there is no
obvious error. `Transcriptor.bat` starts Python's `http.server` on port 8742 and opens the browser. If you
open the HTML directly, the page detects it and tells you what to do.

## Technical details

### Bounded memory for long files

The first version read the whole file with `arrayBuffer()` and passed it to `decodeAudioData()`. With a
395 MB MP4 the tab crashed. The current version never loads the whole MP4:

1. `file.slice()` reads it in 1 MB chunks.
2. **MP4Box.js** demultiplexes the chunks and releases samples already delivered.
3. **WebCodecs (`AudioDecoder`)** decodes packet by packet; each `AudioData` is resampled to 16 kHz mono
   and closed at once.
4. PCM accumulates in a fixed-size buffer until it fills a 30-second window, which is transcribed and
   discarded.

Measured on a real **395 MB / 2 h 37 min** MP4: transcribing a two-and-a-half-minute section read **71 MB
(18 %)** of the file, with a memory peak of **336 MB**, most of it the model itself.

**Limit:** this streaming path covers MP4 in browsers with WebCodecs. MKV, AVI and other cases fall back
to `decodeAudioData`, which does load everything into memory. The page says which path it will use.

### Two brakes on the producer

- The reader pauses while more than two minutes of decoded audio are waiting.
- It also watches `decodeQueueSize`. `AudioDecoder.decode()` accepts unlimited work and returns
  immediately: in one test the whole file ended up queued *inside* the decoder, using 637 MB, while the
  audio queue looked empty.

### No `setTimeout` in the loop

Browsers throttle `setTimeout` in background tabs to as little as once a minute, so switching tabs nearly
stopped a long transcription. Reader and transcriber are coordinated with explicit promises, and the
thread is yielded with `MessageChannel`.

### Surviving hours of recording

- A Wake Lock keeps the screen on, and an inaudible tone discourages the browser from discarding the tab.
- **Autosave after every window.** On reopening, the page offers to recover an unfinished transcription
  and says from which minute to continue.
- A watchdog reports when more than a minute and a half passes without closing a window.

### Other details

- Windows are 30 s with a 2 s overlap. Duplicates are discarded by where each segment **ends**, because
  Whisper almost always starts its first segment at 0.00.
- Consecutive repeated phrases, typical of Whisper over silence, are collapsed.
- With WebGPU the encoder runs in `fp32` and the decoder in `q4`; the Small model entirely in `fp32` takes
  almost 1 GB and can hang on integrated graphics.

## Troubleshooting

| Symptom | Cause |
|---|---|
| Red notice on opening | Opened with a double click; use `Transcriptor.bat` |
| It stopped halfway | The browser put the tab to sleep. Reopen the page, recover the saved text and turn off memory saver for this site |
| Stuck on the last window | Can happen on long recordings. Press **Detener**; the text is kept |
| "No se pudo descargar el motor" | No internet on the first run, or the network blocks the CDN |
| "El navegador se quedó sin memoria" | A format without the streaming path (MKV, AVI): convert it to MP4 |
| Inaccurate text | Try the Small model, or check the language |

## License

MIT. Whisper is by OpenAI (MIT), transformers.js by Hugging Face (Apache 2.0) and MP4Box.js by Telecom
Paris (BSD-3).
