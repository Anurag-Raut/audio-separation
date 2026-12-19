#!/usr/bin/env python3
"""Remove background noise from guitar recordings: separate the guitar stem, cut rumble, EQ, normalize."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MODEL = "BS-Roformer-SW.ckpt"
FILTER = (
    "highpass=f=70:poles=2,highpass=f=70:poles=2,"
    "equalizer=f=140:t=q:w=1.2:g=-3,highshelf=f=4000:g=2"
)
TARGET_PEAK_DB = -1.0
DEFAULT_MODEL_DIR = Path.home() / ".cache" / "audio-separator-models"
DEFAULT_VENV_BIN = Path.home() / ".local/share/audio-separator-venv/bin/audio-separator"


def find_audio_separator(explicit: str | None) -> str:
    """Return the audio-separator path from the flag, PATH, or the default setup venv."""
    if explicit:
        return explicit
    found = shutil.which("audio-separator")
    if found:
        return found
    if DEFAULT_VENV_BIN.exists():
        return str(DEFAULT_VENV_BIN)
    sys.exit(
        "audio-separator not found. Install it (see SKILL.md) or pass --audio-separator PATH."
    )


def separate_guitar(
    audio_separator: str, model_dir: Path, src: Path, out_dir: Path
) -> Path:
    """Run BS-Roformer-SW on src and return the guitar stem path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        audio_separator,
        str(src),
        "-m",
        MODEL,
        "--model_file_dir",
        str(model_dir),
        "--output_dir",
        str(out_dir),
        "--output_format",
        "WAV",
    ]
    result = subprocess.run(cmd)
    if result.returncode != 0:
        sys.exit(f"audio-separator failed for {src} (exit {result.returncode}).")
    stems = sorted(out_dir.glob("*guitar*.wav"))
    if not stems:
        produced = ", ".join(p.name for p in out_dir.iterdir()) or "none"
        sys.exit(f"No guitar stem found for {src}. Files produced: {produced}")
    return stems[0]


def measure_peak(path: Path) -> float:
    """Return the peak in dB of path after the filter chain."""
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-i",
        str(path),
        "-af",
        f"{FILTER},volumedetect",
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    match = re.search(r"max_volume:\s*(-?[\d.]+) dB", result.stderr)
    if result.returncode != 0 or not match:
        sys.exit(f"Could not measure peak for {path}.")
    return float(match.group(1))


def clean_one(
    audio_separator: str, model_dir: Path, work_root: Path, src: Path, out_dir: Path
) -> Path:
    """Clean one input file and return the written MP3 path."""
    guitar = separate_guitar(audio_separator, model_dir, src, work_root / src.stem)
    peak = measure_peak(guitar)
    gain = TARGET_PEAK_DB - peak
    out = out_dir / f"{src.stem}-clean.mp3"
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-i",
        str(guitar),
        "-af",
        f"{FILTER},volume={gain:.1f}dB",
        "-b:a",
        "320k",
        str(out),
    ]
    result = subprocess.run(cmd)
    if result.returncode != 0:
        sys.exit(f"ffmpeg failed for {guitar} (exit {result.returncode}).")
    print(f"{src} -> {out} (peak {peak:.1f} dB, gain {gain:+.1f} dB)")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Remove background noise from guitar recordings."
    )
    parser.add_argument("inputs", nargs="+", type=Path, help="Audio files to clean.")
    parser.add_argument(
        "-o", "--output-dir", type=Path, help="Directory for -clean.mp3 outputs (default: next to input)."
    )
    parser.add_argument(
        "--audio-separator", help="Path to the audio-separator executable."
    )
    parser.add_argument(
        "--model-dir", type=Path, default=DEFAULT_MODEL_DIR, help="Model cache directory."
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        help="Keep intermediate stems in this directory (default: temporary directory).",
    )
    args = parser.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH.")
    audio_separator = find_audio_separator(args.audio_separator)
    for src in args.inputs:
        if not src.is_file():
            sys.exit(f"Input file not found: {src}")

    work_root = args.work_dir or Path(tempfile.mkdtemp(prefix="audio-clean-"))
    try:
        for src in args.inputs:
            out_dir = args.output_dir or src.parent
            out_dir.mkdir(parents=True, exist_ok=True)
            clean_one(audio_separator, args.model_dir, work_root, src, out_dir)
    finally:
        if not args.work_dir:
            shutil.rmtree(work_root, ignore_errors=True)


if __name__ == "__main__":
    main()
