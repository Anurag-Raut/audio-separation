---
name: audio-noise-cleanup
description: >
  Remove background noise (fan hum, rumble, room noise, voices) from guitar or
  music recordings with music source separation and ffmpeg. Use when the user
  asks to remove background noise from an audio file, clean a noisy recording,
  denoise a voice-note or phone recording of music, or make a guitar recording
  sound clearer.
---

# Audio Noise Cleanup

Separate the instrument first, then cut sub-guitar rumble and apply light EQ.
Speech denoisers such as RNNoise and DeepFilterNet treat guitar as noise. Do
not use them on music.

## Workflow

1. Check that `ffmpeg` and `audio-separator` are available. If
   `audio-separator` is missing, set it up:

   ```bash
   python3 -m venv ~/.local/share/audio-separator-venv
   ~/.local/share/audio-separator-venv/bin/pip install "audio-separator[cpu]" audioread
   ~/.local/share/audio-separator-venv/bin/pip install -U beartype
   ```

   Completion: both tools run and print a version.

2. Run the bundled script on each recording:

   ```bash
   python3 scripts/clean_guitar.py recording.mp3
   ```

   The script writes `recording-clean.mp3` next to the input. The first run
   downloads `BS-Roformer-SW.ckpt` into the model cache and can take several
   minutes. Later clips take about 90 s each on CPU.

   Completion: the script exits 0 and each `-clean.mp3` file exists.

3. Report the output paths and the measured peak and gain. State that you have
   not listened to the result. Ask the user to listen and compare.

## Pipeline reference

1. Separate stems with `BS-Roformer-SW.ckpt` through `audio-separator`. Keep
   the `(guitar)` stem. Use `htdemucs_6s` (Demucs) only as a fallback.
2. Optional music denoiser: run
   `denoise_mel_band_roformer_aufr33_sdr_27.9959.ckpt` on the guitar stem and
   keep its `(dry)` output. In tests it removed almost nothing. Skip it unless
   noise is still audible.
3. Apply the ffmpeg filter chain:

   ```text
   highpass=f=70:poles=2,highpass=f=70:poles=2,equalizer=f=140:t=q:w=1.2:g=-3,highshelf=f=4000:g=2
   ```

   Guitar low E is 82 Hz, so the 70 Hz highpass removes rumble without cutting
   notes. Do not add a gate or compressor: they cause pumping and artifacts.
4. Measure the peak with `volumedetect` after the filter chain. Apply a single
   `volume` gain so the peak sits at -1 dB. Encode to 320k MP3 with `-b:a 320k`.

## Checking the result

- Measure how much energy the removed stems hold relative to the original mix.
  For example, a vocals stem at about -21 dB shows that background voices left
  the guitar track.
- Compare band energies (20-70, 70-1000, 1000-8000 Hz) before and after.
- Do not use gap-to-peak in silent sections as the main metric. Continuous
  guitar playing and silent intros make it misleading.
- These numbers cannot judge timbre. Keep an alternate version when you try a
  new method, and let the user pick by ear.

## Setup gotchas

- On Python 3.14, `beartype` 0.18.x fails on the model type hints. Install
  `beartype` 0.19 or newer, even if pip warns about the version pin.
- `ModuleNotFoundError: No module named 'audioread'` means the `audioread`
  package is missing. Install it in the same venv.
- If `audio-separator` is not on `PATH`, pass `--audio-separator PATH` to the
  script. The script also checks
  `~/.local/share/audio-separator-venv/bin/audio-separator`.
