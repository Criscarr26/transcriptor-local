# Local audio and video transcriber

Turns the speech in a video or audio file into text **without uploading the file to any server**.
Everything happens inside your browser. The interface is in English; Spanish is the default transcription language and English is also available.

It came from a concrete need: transcribing a two-and-a-half-hour class recording without sending it to a
third party or paying per minute.

![The page after transcribing a synthetic voice sample](docs/screenshot.png)

## Why it exists

Online transcribers have three problems: the file has to be **uploaded**, almost all of them **charge** per minute,
and many **keep** the audio. For a work meeting, a medical appointment or a recorded class, none of the three is
acceptable.

| | |
|---|---|
| The file never leaves your computer | Yes |
| Free and without a limit of minutes | Yes |
| Works offline after the first run | Yes |
| The size of an MP4 does not matter | Yes |
| Nothing to install except Python | Yes |

It runs OpenAI's **Whisper** locally through
[transformers.js](https://github.com/huggingface/transformers.js). The model is downloaded once and
cached; after that it works offline.

## Usage

1. Download the folder.
2. Double-click **`Transcriptor.bat`**. The browser opens.
3. Choose the file, the model and the language, then press **Transcribe**.

Text appears window by window. When it finishes you can copy it or download it as `.txt` or `.vtt`
(subtitles with timestamps).

The **From** and **To** fields, in `mm:ss` or `h:mm:ss`, transcribe only a section. They are not
needed to make the file fit in memory; they only save time when one part is of interest. The section is taken in
windows of 30 seconds, so the text can start a few seconds before **From** and end a little after **To**.

## Models

| Model | Size | When to use it |
|---|---|---|
| Tiny | ~80 MB | Clear audio, speed matters |
| **Base** | ~150 MB | **Recommended balance** |
| Small | ~500 MB | Difficult audio, several speakers, noise |

With WebGPU, Base runs at roughly real time and Tiny about three times faster, so a two-hour recording with Base
takes about two hours.

## Requirements

- Chrome, Edge, Safari 16.4+ or a recent Firefox. WebGPU makes it several times faster; otherwise it falls
  back to the CPU.
- Python, only to serve the page locally.
- Internet the first time, to download the engine and the model.

When it opens, the page shows what your browser supports and what it lacks, so that you do not find out halfway.

## Why a `.bat` and not just the HTML file

Opened with a double click, the page loads under `file://`, where Chrome **blocks the Web Workers** that
the inference engine (ONNX Runtime) needs. The page looks fine, but the model never loads and there is no
obvious error. `Transcriptor.bat` starts Python's `http.server` on port 8742 and opens the browser. If you
open the HTML directly, the page detects it and tells you what to do.

## Contents

```
transcriptor-local/
├── Transcriptor.bat              the file to open
├── transcriptor.html             the whole application, in a single file
├── _servidor_transcriptor.py     minimal local server
├── docs/screenshot.png
└── tests/                        tests of the window planner and the local server
```

There is no build step, no `npm install` and no runtime dependencies.

## Technical details

### Bounded memory for long files

The first version read the whole file with `arrayBuffer()` and passed it to `decodeAudioData()`. With a
395 MB MP4 the tab crashed, and the error was misleading because the failure looked like an audio of zero samples.
The current version never loads the whole MP4:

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

### The audio buffer

The decoder delivers a frame every ~21 ms of audio. Rebuilding the buffer on each delivery cost a complete copy about
47 times per second of audio: a quadratic behavior that raised the memory to 1.4 GB and slowed everything down. The
buffer is now fixed, with two indices, so adding and consuming have a constant cost.

### Surviving hours of recording

The memory saver of the browser discards background tabs when the computer runs short of RAM. The page then disappears
without an error, as if it had stopped for no reason. The measures, from less to more reliable:

- A Wake Lock keeps the screen on.
- An inaudible tone (volume 1/10000) discourages the browser from discarding the tab. That is why the speaker icon
  appears on it.
- **Autosave after every window.** On reopening, the page offers to recover an unfinished transcription
  and says from which minute to continue. If the new pass is of the same file and starts later, the new text is added
  to the recovered one instead of replacing it.
- A watchdog reports when more than a minute and a half passes without closing a window, because the inference can hang
  when memory runs out. It only counts transcription time, not the first download of the model.

The status line shows the elapsed time and an estimate of what is left. The estimate uses the real pace of the
transcription and not the position of the reader, which runs far ahead when **From** is used.

### Other details

- Windows are 30 s with a 2 s overlap. Duplicates are discarded by where each segment **ends**, because
  Whisper almost always starts its first segment at 0.00.
- Consecutive repeated phrases, typical of Whisper over silence, are collapsed.
- With WebGPU the encoder runs in `fp32` and the decoder in `q4`; the Small model entirely in `fp32` takes
  almost 1 GB and can hang on integrated graphics.
- Resampling averages the samples of each step (box filter) instead of taking one out of three: it works as a simple
  low-pass filter and avoids aliasing.
- Each segment brings its own interval (`return_timestamps: true`), and the offset of the window is added to it so that
  it matches the original video.

## Troubleshooting

| Symptom | Cause |
|---|---|
| Red notice on opening | Opened with a double click; use `Transcriptor.bat` |
| It stopped halfway | The browser put the tab to sleep. Reopen the page, recover the saved text and turn off memory saver for this site |
| It says that a window has not closed for a while | Not enough memory, or a model too large for the computer: close other tabs or choose a smaller model. What was transcribed is saved |
| A speaker icon appears on the tab | It is the inaudible tone. Normal |
| The old page appears after an update | Reload with `Ctrl` + `Shift` + `R` |
| "El archivo no tiene pista de audio" | The file only contains video |
| Python is not found | Install it with *Add Python to PATH* checked |
| "No se pudo descargar el motor" | No internet on the first run, or the network blocks the CDN |
| "El navegador se quedó sin memoria" | A format without the streaming path (MKV, AVI): convert it to MP4 |
| Inaccurate text | Try the Small model, or check the language |

## Tests

The window planner is extracted from `transcriptor.html` and run on simulated recordings from half a second to one
hour: every second of audio must be covered, the overlap must be exact and the loop must end. It only needs Node.js:

```bash
node --test
```

This test guards a bug that older versions had: when only the 2 s overlap was left, the loop advanced one sample at a
time and transcribed the same audio again and again, so the last window seemed to hang.

The local-server smoke test checks that the page is served over loopback with caching disabled, even when the browser sends stale conditional-request headers:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The complete page was also checked in Chromium with WebGPU and the Tiny model, using a synthetic voice: an MP4 of 33
seconds (9 s of processing), an M4A of 1 min 50 s, MKV and WAV through the fallback path, a section with **From** and
**To**, the `.txt` and `.vtt` downloads, and the error messages for an invalid range, a video without audio, a cut
MP4 and a file that is not a video. Accuracy was not measured: Tiny makes small spelling mistakes, as the screenshot shows.

## License

MIT. Whisper is by OpenAI (MIT), transformers.js by Hugging Face (Apache 2.0) and MP4Box.js by Telecom
Paris (BSD-3).
