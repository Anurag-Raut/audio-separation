# Audio Separation Skill

Agent skill for splitting audio into stems and removing unwanted sound with
`audio-separator` models and `ffmpeg`.

## Files

- `SKILL.md` - instructions for the agent.
- `scripts/audio_sep.py` - `separate` and `clean` commands.

## Install

Put the skill folder where your agent finds skills. For Codex, for example:

```text
~/.codex/skills/audio-separation
```

Install the separator in its own Python environment:

```bash
python3 -m venv ~/.local/share/audio-separator-venv
~/.local/share/audio-separator-venv/bin/pip install "audio-separator[cpu]" audioread
~/.local/share/audio-separator-venv/bin/pip install -U beartype
```

`ffmpeg` must be on `PATH`. The first run of a model downloads its weights.

## Use

Ask the agent to separate tracks or remove background noise, or run:

```bash
# Keep every stem from a mix
python3 scripts/audio_sep.py separate song.mp3

# Keep only vocals and drums
python3 scripts/audio_sep.py separate song.mp3 --stems vocals,drums

# Remove background noise and rumble from a guitar recording
python3 scripts/audio_sep.py clean recording.mp3

# Clean a different target stem
python3 scripts/audio_sep.py clean recording.mp3 --stem vocals --af "highpass=f=80:poles=2"
```

`separate` writes the chosen stems to `<input>-stems/`. `clean` writes
`<input>-clean.mp3` at 320k.

List available models and their stems:

```bash
audio-separator -l
```

Speech denoisers such as RNNoise and DeepFilterNet treat music as noise. Use
them only for speech-only recordings.
