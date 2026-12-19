#!/usr/bin/env python3
"""Separate audio into stems or remove noise with audio-separator models and ffmpeg."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_MODEL = "BS-Roformer-SW.ckpt"
DEFAULT_CLEAN_STEM = "guitar"
DEFAULT_CLEAN_FILTER = (
    "highpass=f=70:poles=2,highpass=f=70:poles=2,"
    "equalizer=f=140:t=q:w=1.2:g=-3,highshelf=f=4000:g=2"
)
TARGET_PEAK_DB = -1.0
DEFAULT_MODEL_DIR = Path.home() / ".cache" / "audio-separator-models"
DEFAULT_VENV_BIN = Path.home() / ".local/share/audio-separator-venv/bin/audio-separator"


def find_audio_separator(explicit: str | None) -> str:
    """Return the audio-separator path from the flag, PATH, or the setup venv."""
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


def run_separator(
    audio_separator: str, model: str, model_dir: Path, src: Path, out_dir: Path
) -> list[Path]:
    """Run one separation model on src and return the stem files it wrote."""
    out_dir.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        audio_separator,
        str(src),
        "-m",
        model,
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
    stems = sorted(p for p in out_dir.iterdir() if p.suffix.lower() == ".wav")
    if not stems:
        sys.exit(f"audio-separator wrote no WAV stems for {src}.")
    return stems


def make_work_root(explicit: Path | None) -> tuple[Path, bool]:
    """Return a work directory and whether it must be removed at the end."""
    if explicit:
        explicit.mkdir(parents=True, exist_ok=True)
        return explicit, False
    return Path(tempfile.mkdtemp(prefix="audio-sep-")), True


def stem_matches(path: Path, stem: str) -> bool:
    return f"({stem.lower()})" in path.name.lower()


def command_separate(args: argparse.Namespace, audio_separator: str) -> None:
    """Copy the requested (or all) stems from the separator into the output directory."""
    work_root, cleanup = make_work_root(args.work_dir)
    try:
        raw = run_separator(
            audio_separator, args.model, args.model_dir, args.input, work_root / args.input.stem
        )
        chosen = raw
        if args.stems:
            wanted = [s.strip() for s in args.stems.split(",") if s.strip()]
            chosen = [p for p in raw if any(stem_matches(p, w) for w in wanted)]
            missing = [w for w in wanted if not any(stem_matches(p, w) for p in raw)]
            if missing:
                print(
                    f"Warning: no stem named {', '.join(missing)}. "
                    f"Available: {', '.join(p.name for p in raw)}",
                    file=sys.stderr,
                )
            if not chosen:
                sys.exit(f"No matching stems. Available: {', '.join(p.name for p in raw)}")
        out_dir = args.output_dir or args.input.parent / f"{args.input.stem}-stems"
        out_dir.mkdir(parents=True, exist_ok=True)
        for path in chosen:
            dst = out_dir / path.name
            if dst.resolve() != path.resolve():
                shutil.copy2(path, dst)
            print(dst)
    finally:
        if cleanup:
            shutil.rmtree(work_root, ignore_errors=True)


def measure_peak(path: Path, audio_filter: str) -> float:
    """Return the peak in dB of path after the filter chain."""
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-i",
        str(path),
        "-af",
        f"{audio_filter},volumedetect",
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    match = re.search(r"max_volume:\s*(-?[\d.]+) dB", result.stderr)
    if result.returncode != 0 or not match:
        sys.exit(f"Could not measure peak for {path}.")
    return float(match.group(1))


def command_clean(args: argparse.Namespace, audio_separator: str) -> None:
    """Separate the target stem, apply the filter chain, and normalize the peak."""
    work_root, cleanup = make_work_root(args.work_dir)
    try:
        raw = run_separator(
            audio_separator, args.model, args.model_dir, args.input, work_root / args.input.stem
        )
        matches = [p for p in raw if stem_matches(p, args.stem)]
        if not matches:
            sys.exit(
                f"No stem named {args.stem}. Available: {', '.join(p.name for p in raw)}"
            )
        target = matches[0]
        audio_filter = args.af.strip() or "anull"
        peak = measure_peak(target, audio_filter)
        gain = TARGET_PEAK_DB - peak
        out_dir = args.output_dir or args.input.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"{args.input.stem}-clean.mp3"
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(target),
            "-af",
            f"{audio_filter},volume={gain:.1f}dB",
            "-b:a",
            "320k",
            str(out),
        ]
        result = subprocess.run(cmd)
        if result.returncode != 0:
            sys.exit(f"ffmpeg failed for {target} (exit {result.returncode}).")
        print(f"{args.input} -> {out} ({args.stem} stem; peak {peak:.1f} dB, gain {gain:+.1f} dB)")
    finally:
        if cleanup:
            shutil.rmtree(work_root, ignore_errors=True)


def add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="Audio file to process.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="audio-separator model filename.")
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        help="Output directory (default: '<input>-stems/' for separate, next to input for clean).",
    )
    parser.add_argument("--audio-separator", help="Path to the audio-separator executable.")
    parser.add_argument(
        "--model-dir", type=Path, default=DEFAULT_MODEL_DIR, help="Model cache directory."
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        help="Keep raw stems in this directory (default: temporary directory).",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Separate audio into stems or remove noise with audio-separator and ffmpeg."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sep = sub.add_parser("separate", help="Split a recording into stems.")
    add_common(p_sep)
    p_sep.add_argument(
        "--stems",
        help="Comma-separated stems to keep, for example vocals,drums (default: all).",
    )
    p_sep.set_defaults(func=command_separate)

    p_clean = sub.add_parser("clean", help="Keep one target stem and remove noise and rumble.")
    add_common(p_clean)
    p_clean.add_argument(
        "--stem",
        default=DEFAULT_CLEAN_STEM,
        help=f"Target stem to keep (default: {DEFAULT_CLEAN_STEM}).",
    )
    p_clean.add_argument(
        "--af",
        default=DEFAULT_CLEAN_FILTER,
        help="ffmpeg audio filter chain; pass an empty string to skip EQ.",
    )
    p_clean.set_defaults(func=command_clean)

    args = parser.parse_args()
    if not args.input.is_file():
        sys.exit(f"Input file not found: {args.input}")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH.")
    audio_separator = find_audio_separator(args.audio_separator)
    args.func(args, audio_separator)


if __name__ == "__main__":
    main()
