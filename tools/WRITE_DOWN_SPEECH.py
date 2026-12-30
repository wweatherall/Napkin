#!/usr/bin/env python3
"""Transcribe a local audio file on this computer using faster-whisper (H923).

  python3 tools/WRITE_DOWN_SPEECH.py <audio_file>          print the transcript text
  python3 tools/WRITE_DOWN_SPEECH.py <audio_file> --json   print JSON with per-phrase start/end times
  python3 tools/WRITE_DOWN_SPEECH.py --check               exit 0 if ready, else print one-line setup hint
  python3 tools/WRITE_DOWN_SPEECH.py --set-up              create a Python venv outside the repo with faster-whisper

All transcription runs strictly offline (HF_HUB_OFFLINE=1, local_files_only=True); nothing spoken leaves this
computer. The default model is mobiuslabsgmbh/faster-whisper-large-v3-turbo (already cached on William's Mac).
Override the venv location with NAPKIN_SPEECH_VENV or --venv, and the model with NAPKIN_SPEECH_MODEL or --model.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

DEFAULT_MODEL = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
DEFAULT_PROMPT = (
    "Push/Pull, Tape, tenon, mortise, chamfer, fillet, bevel, dado, rabbet, "
    "FreeCAD, Napkin, SketchUp, kittens, mm, inches."
)
# What faster-whisper's own packages can be installed for. The Mac's python3 is newer than they are (2026-12-29).
PYTHONS = ("3.13", "3.12", "3.11", "3.10")
PACKAGES = ("faster-whisper", "av<18")      # av 19 breaks its reading of a sound file ('metadata_errors'); 17.1 works
SETUP_HINT = "Speech setup needed: run python3 tools/WRITE_DOWN_SPEECH.py --set-up"


def default_venv_path():
    env = os.environ.get("NAPKIN_SPEECH_VENV", "").strip()
    if env:
        return Path(env).expanduser()
    if platform.system() == "Darwin":
        return Path.home() / "Library" / "Application Support" / "Napkin" / "speech-venv"
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg).expanduser() if xdg else (Path.home() / ".local" / "share")
    return base / "napkin" / "speech-venv"


def venv_python(venv_path):
    if os.name == "nt":
        return venv_path / "Scripts" / "python.exe"
    return venv_path / "bin" / "python"


def _has_faster_whisper():
    return importlib.util.find_spec("faster_whisper") is not None      # found, not imported: that takes seconds


def _venv_has_faster_whisper(venv_path):
    py = venv_python(venv_path)
    if not py.exists():
        return False
    r = subprocess.run(
        [str(py), "-c", "import importlib.util, sys; sys.exit(importlib.util.find_spec('faster_whisper') is None)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return r.returncode == 0


def _hf_cache_has_model(model_name):
    hub = Path(os.environ.get("HF_HUB_CACHE", Path.home() / ".cache" / "huggingface" / "hub")).expanduser()
    if not hub.is_dir():
        return False
    folder_name = "models--" + model_name.replace("/", "--")
    candidate = hub / folder_name
    return candidate.is_dir() and any(candidate.rglob("*.bin"))


def find_python():
    """A Python that faster-whisper installs for, or None. The one running this only if it's one of them."""
    if "%d.%d" % sys.version_info[:2] in PYTHONS:
        return sys.executable
    for v in PYTHONS:
        for place in (None, "/opt/homebrew/bin:/usr/local/bin"):      # an app started from Finder has a short PATH
            found = shutil.which("python" + v, path=place)
            if found:
                return found
    return None


def set_up(venv_path):
    venv_path = Path(venv_path).expanduser().resolve()
    py = venv_python(venv_path)
    if not py.exists():
        python = find_python()
        if not python:
            how = "brew install python@3.13" if platform.system() == "Darwin" else "install Python 3.13"
            print(f"Speech needs Python {PYTHONS[-1]} to {PYTHONS[0]}, and this computer has none: {how}, then run --set-up again.")
            return 1
        print(f"Creating speech environment at {venv_path} ...")
        venv_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([python, "-m", "venv", str(venv_path)], check=True)
    if not _venv_has_faster_whisper(venv_path):
        print("Installing faster-whisper ...")
        subprocess.run([str(py), "-m", "pip", "install", "--upgrade", "pip"], check=True)
        subprocess.run([str(py), "-m", "pip", "install", *PACKAGES], check=True)
    else:
        print(f"Speech environment already ready at {venv_path}.")
    model = os.environ.get("NAPKIN_SPEECH_MODEL", "").strip() or DEFAULT_MODEL
    if _hf_cache_has_model(model):
        print(f"Local model found: {model}")
    else:
        print(
            f"Note: local model {model} was not found in ~/.cache/huggingface/hub. "
            "Download it separately before transcribing."
        )
    return 0


def check(venv_path):
    if _has_faster_whisper() or _venv_has_faster_whisper(venv_path):
        return 0
    print(SETUP_HINT)
    return 2


def maybe_reexec_in_venv(venv_path):
    if _has_faster_whisper():
        return
    py = venv_python(venv_path)
    # Compare the environments, not the programs: a venv's python is a link to the python that made it.
    if py.exists() and Path(sys.prefix).resolve() != Path(venv_path).resolve():
        os.execv(str(py), [str(py), os.path.abspath(__file__), *sys.argv[1:]])
    print(SETUP_HINT)
    sys.exit(2)


def transcribe(audio_path, model_name, prompt, language=None, as_json=False):
    audio = Path(audio_path).expanduser()
    if not audio.is_file():
        print(f"Audio file not found: {audio}", file=sys.stderr)
        return 1
    if audio.stat().st_size == 0:
        print(f"Audio file is empty: {audio}", file=sys.stderr)
        return 1

    # Enforce strictly offline local transcription.
    os.environ["HF_HUB_OFFLINE"] = "1"
    from faster_whisper import WhisperModel

    try:
        model = WhisperModel(model_name, device="auto", compute_type="int8", local_files_only=True)
    except Exception as exc:
        print(f"Could not load local model '{model_name}': {exc}", file=sys.stderr)
        return 1

    kwargs = {
        "initial_prompt": prompt,
        "vad_filter": True,
    }
    if language:
        kwargs["language"] = language

    try:
        segments_iter, info = model.transcribe(str(audio), **kwargs)
        segments = []
        texts = []
        for seg in segments_iter:
            text = (seg.text or "").strip()
            if not text:
                continue
            segments.append({
                "start": round(float(seg.start), 3),
                "end": round(float(seg.end), 3),
                "text": text,
            })
            texts.append(text)
    except Exception as exc:
        print(f"Transcription failed: {exc}", file=sys.stderr)
        return 1

    full_text = " ".join(texts).strip()
    if as_json:
        payload = {
            "text": full_text,
            "model": model_name,
            "language": getattr(info, "language", language or ""),
            "duration": round(float(getattr(info, "duration", 0.0)), 3),
            "segments": segments,
        }
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(full_text)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Transcribe a local audio file offline with faster-whisper.",
    )
    ap.add_argument("audio", nargs="?", help="Path to the audio file (16 kHz mono WAV recommended)")
    ap.add_argument("--json", action="store_true", help="Print JSON with per-phrase start and end times")
    ap.add_argument("--model", default="", help=f"Model name or path (default: {DEFAULT_MODEL})")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT, help="Initial prompt words for Napkin vocabulary")
    ap.add_argument("--language", default=None, help="Optional language code (e.g. en)")
    ap.add_argument("--set-up", action="store_true", help="Create the Python environment outside the repo")
    ap.add_argument("--check", action="store_true", help="Check whether the speech environment is ready")
    ap.add_argument("--venv", default="", help="Override the speech virtual environment path")
    args = ap.parse_args(argv)

    venv_path = Path(args.venv).expanduser() if args.venv else default_venv_path()

    if args.set_up:
        return set_up(venv_path)
    if args.check:
        return check(venv_path)
    if not args.audio:
        ap.error("audio file path is required (unless using --set-up or --check)")

    maybe_reexec_in_venv(venv_path)
    model_name = args.model.strip() or os.environ.get("NAPKIN_SPEECH_MODEL", "").strip() or DEFAULT_MODEL
    return transcribe(args.audio, model_name, args.prompt, language=args.language, as_json=args.json)


if __name__ == "__main__":
    sys.exit(main())
