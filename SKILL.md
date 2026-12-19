---
name: audio-separation
description: >
  Separate audio into stems and remove unwanted sound with audio-separator
  models and ffmpeg. Use when the user asks to split a song or recording into
  tracks (vocals, drums, bass, guitar, piano, other), isolate or remove vocals
  or an instrument, remove background noise, or clean up a noisy recording.
---

# Audio Separation and Cleanup

Most audio cleanup tasks use the same two tools:

- `audio-separator` runs pretrained source-separation models on CPU or GPU.
- `ffmpeg` cuts rumble, applies EQ, adjusts gain, and encodes the result.

There are two jobs:

- **Separate**: split a mix into stems.
- **Clean**: remove unwanted sound and keep the target.

## Choose the approach

| The user wants | What to do |
| --- | --- |
| Stems from a song or mix | `separate` with a multi-stem model. |
| To remove voices, an instrument, or crowd noise | `separate`, then keep the target stem. |
| To remove steady hiss, fan, or room noise | Run a music denoiser model on the stem, or use `clean`. |
| To remove rumble or low hum | Use an ffmpeg highpass below the target's lowest note. |
| A louder final file | Apply one peak-normalize gain. Do not compress. |

Speech denoisers such as RNNoise and DeepFilterNet are trained on voice. They
treat music as noise and ruin guitar tracks. Use them only for speech-only
recordings.

## Setup

```bash
python3 -m venv ~/.local/share/audio-separator-venv
~/.local/share/audio-separator-venv/bin/pip install "audio-separator[cpu]" audioread
~/.local/share/audio-separator-venv/bin/pip install -U beartype
```

- `ffmpeg` must be on `PATH`.
- The bundled script finds `audio-separator` on `PATH`, then in that venv.
  Pass `--audio-separator PATH` to override it.
- The first run of a model downloads its weights and can take several minutes.
- On Python 3.14, `beartype` 0.18.x fails to load models. Version 0.19 or newer
  works, even if pip warns about the version pin.
- If `ModuleNotFoundError: No module named 'audioread'` appears, install
  `audioread` in the same venv.

## Separate a recording into stems

List the installed models and their output stems:

```bash
audio-separator -l
audio-separator -l --list_filter vocals
```

Then run the bundled script:

```bash
python3 scripts/audio_sep.py separate song.mp3
python3 scripts/audio_sep.py separate song.mp3 --stems vocals,drums
python3 scripts/audio_sep.py separate song.mp3 --model htdemucs_6s.yaml --output-dir stems/
```

- The default model, `BS-Roformer-SW.ckpt`, outputs six stems: `vocals`,
  `drums`, `bass`, `guitar`, `piano`, and `other`.
- Files go to `<input>-stems/` by default and keep the separator naming, for
  example `song_(vocals)_BS-Roformer-SW.wav`.
- Omit `--stems` to keep every stem. List stems to keep only those.
- On a published guitar benchmark, `BS-Roformer-SW` scored about 9 for
  separation quality and Demucs scored about 5.
- `htdemucs_6s.yaml` is the Demucs fallback. It leaks more background voices
  and fan thumps into the wrong stems.
- On CPU, a one-minute clip takes about 90 seconds with `BS-Roformer-SW`.

## Clean a recording

```bash
python3 scripts/audio_sep.py clean recording.mp3
python3 scripts/audio_sep.py clean recording.mp3 --stem vocals --af "highpass=f=80:poles=2"
python3 scripts/audio_sep.py clean recording.mp3 --stem guitar --af ""
```

`clean` runs the target stem through a filter chain and writes
`<input>-clean.mp3` at 320k. Defaults target the guitar stem with the guitar
chain:

```text
highpass=f=70:poles=2,highpass=f=70:poles=2,equalizer=f=140:t=q:w=1.2:g=-3,highshelf=f=4000:g=2
```

- The two 70 Hz highpasses remove rumble. Guitar low E is 82 Hz and drop D is
  73 Hz, so no guitar notes are lost.
- The EQ cuts phone-mic boom at 140 Hz and adds string clarity above 4 kHz.
- Set `--af` to suit the target. Use a highpass below the lowest note of the
  stem: about 41 Hz for bass, about 70 Hz for guitar. Pass `--af ""` to skip
  the EQ.
- The script measures the peak with `volumedetect` and applies one gain to
  reach -1 dB. It does not gate or compress: both cause pumping and artifacts.

### Optional denoiser pass

For steady hiss or fan noise on a whole recording, run a music denoiser before
the EQ:

```bash
python3 scripts/audio_sep.py separate recording.mp3 \
  --model denoise_mel_band_roformer_aufr33_sdr_27.9959.ckpt --output-dir denoised/
```

- Keep the `(dry)` stem. The other stem holds the removed noise.
- `denoise_mel_band_roformer_aufr33_aggr_sdr_27.9768.ckpt` is the aggressive
  variant.
- In the original guitar tests, this pass removed almost nothing extra. Try it
  only when noise is still audible, and compare before and after.

## Checking the result

- Measure how much energy each removed stem holds relative to the original
  mix. For example, a vocals stem at about -21 dB shows that background voices
  left the guitar track.
- Compare band energies (20-70, 70-1000, 1000-8000 Hz) before and after.
- Do not use silent gaps between notes as the main noise metric. Continuous
  playing and silent intros make it misleading.
- Numbers cannot judge timbre. Save an alternate version when you try a new
  model or chain. Ask the user to listen and choose.

## Models verified in this workflow

| Model file | Output stems |
| --- | --- |
| `BS-Roformer-SW.ckpt` | vocals, drums, bass, guitar, piano, other |
| `htdemucs_6s.yaml` | vocals, drums, bass, guitar, piano, other |
| `denoise_mel_band_roformer_aufr33_sdr_27.9959.ckpt` | dry, other |
| `denoise_mel_band_roformer_aufr33_aggr_sdr_27.9768.ckpt` | dry, other |
| `mel_band_roformer_denoise_debleed_gabox.ckpt` | listed as Unknown; run `-l` to check |
| `UVR-DeNoise.pth`, `UVR-DeNoise-Lite.pth` | noise, no noise |

For other targets, run `audio-separator -l --list_format json` to see every
available model and its stem names.
