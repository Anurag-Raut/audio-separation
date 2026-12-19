# Audio Noise Cleanup Skill

Agent skill for removing background noise from guitar and music recordings.
It separates the guitar stem with `BS-Roformer-SW`, cuts sub-guitar rumble,
applies light EQ, and peak-normalizes to -1 dB.

## Files

- `SKILL.md` - skill instructions for the agent.
- `scripts/clean_guitar.py` - runs the full pipeline on one or more files.

## Install

Put the skill folder where your agent finds skills. For Codex, for example:

```text
~/.codex/skills/audio-noise-cleanup
```

Install the separator in its own Python environment:

```bash
python3 -m venv ~/.local/share/audio-separator-venv
~/.local/share/audio-separator-venv/bin/pip install "audio-separator[cpu]" audioread
~/.local/share/audio-separator-venv/bin/pip install -U beartype
```

`ffmpeg` must be on `PATH`.

## Use

Ask the agent to remove background noise from a recording, or run:

```bash
python3 scripts/clean_guitar.py recording.mp3
```

The output is `recording-clean.mp3`. The first run downloads the
`BS-Roformer-SW` model (several minutes). Later clips take about 90 s each on
CPU.

## Pipeline

1. Separate stems with `BS-Roformer-SW` and keep the guitar stem.
2. Filter with ffmpeg: two 70 Hz highpasses, a -3 dB cut at 140 Hz (Q 1.2),
   and a +2 dB shelf at 4 kHz.
3. Measure the peak with `volumedetect` and apply one gain to reach -1 dB.
4. Encode to 320k MP3.

Do not use speech denoisers (RNNoise, DeepFilterNet) on music: they treat the
guitar as noise.
