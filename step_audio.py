"""Spoken summary of each finished step of a UQAC phase.

When a step's card is done, the agent gives a short spoken account in French of what was done (« audio » of
``card_done`` or ``card_audio``). This module writes it next to the phase's documents:

    <phase folder>/audio/<NN>-<card key>.mp3   the recording, NN = the step's number on the board
    <phase folder>/audio/<NN>-<card key>.txt   what it says (kept even when no voice could be made)

The voice is Microsoft Edge's Québec French voice (fr-CA-SylvieNeural, free, needs the Internet), tried twice.
Without it, Hermes's own text_to_speech tool (the provider the user chose) only when that voice speaks French
(Hermes's default Edge voice is English), then a French Windows voice (offline, .wav).
Nothing here raises: a step is done even when its recording could not be made.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import tempfile
import threading
from pathlib import Path

VOICE = "fr-CA-SylvieNeural"
AUDIO_FOLDER = "audio"
TIMEOUT_S = 120
EXTENSIONS = (".mp3", ".ogg", ".wav")


def step_base(phase_folder: Path, number: int, key: str) -> Path:
    """<phase folder>/audio/<NN>-<key>, without extension."""
    return phase_folder / AUDIO_FOLDER / f"{number:02d}-{key}"


def existing(phase_folder: Path, number: int, key: str) -> Path | None:
    """The recording of a step, if one was made."""
    base = step_base(phase_folder, number, key)
    found = next((base.with_suffix(e) for e in EXTENSIONS if base.with_suffix(e).is_file()), None)
    if found is None:  # recorded under another number (the phase's steps were renumbered): its key is unique
        found = next((p for e in EXTENSIONS for p in sorted(base.parent.glob(f"[0-9][0-9]-{key}{e}"))), None)
    return found


def _edge(text: str, out: Path) -> None:
    try:
        from pm import ensure_import  # Hermes installs edge-tts on first use (its default voice provider)
        ensure_import("edge-tts")
    except Exception:
        pass
    import edge_tts

    error: list[BaseException] = []

    def run() -> None:  # its own thread and event loop: the tool may be called from inside a running loop
        try:
            asyncio.run(edge_tts.Communicate(text, VOICE).save(str(out)))
        except BaseException as exc:  # noqa: BLE001 — reported to the caller
            error.append(exc)

    worker = threading.Thread(target=run, name="uqac-step-audio", daemon=True)
    worker.start()
    worker.join(TIMEOUT_S)
    if worker.is_alive():
        raise TimeoutError(f"pas de réponse après {TIMEOUT_S} s")
    if error:
        raise error[0]
    if not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError("fichier vide")


def _not_french(tts: dict, provider: str) -> str:
    """Why Hermes's configured voice would not speak French ('' when it would, or may)."""
    section = tts.get(provider) or {}
    if provider == "edge":  # Hermes's default: en-US-AriaNeural reads French text with an English accent
        voice = str(section.get("voice") or "en-US-AriaNeural")
        return "" if voice.lower().startswith("fr-") else f"voix {voice}, pas française"
    if provider in ("piper", "kittentts", "neutts"):  # one language per local model
        return "" if "fr" in json.dumps(section).lower() else f"modèle {provider} pas français"
    if provider == "xai":
        lang = str(section.get("language") or "en").lower()
        return "" if lang in ("fr", "auto") or lang.startswith("fr-") else f"langue {lang}"
    return ""  # OpenAI, ElevenLabs multilingual, Gemini, Mistral…: they speak the text's language


def _hermes(text: str, out: Path) -> Path:
    from tools.tts_tool import _get_provider, _load_tts_config, text_to_speech_tool
    tts = _load_tts_config()
    why = _not_french(tts, _get_provider(tts))
    if why:
        raise RuntimeError(why)
    result = json.loads(text_to_speech_tool(text, output_path=str(out)))
    path = Path(str(result.get("file_path") or ""))
    if not result.get("success") or not path.is_file():
        raise RuntimeError(str(result.get("error") or "échec"))
    return path


_SAPI = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'fr-*' } |
     Sort-Object { if ($_.VoiceInfo.Culture.Name -eq 'fr-CA') { 0 } else { 1 } } | Select-Object -First 1
if (-not $v) { [Console]::Error.WriteLine('aucune voix française installée dans Windows'); exit 3 }
$s.SelectVoice($v.VoiceInfo.Name)
$s.SetOutputToWaveFile($env:UQAC_AUDIO_OUT)
$s.Speak([IO.File]::ReadAllText($env:UQAC_AUDIO_TEXT, [Text.Encoding]::UTF8))
$s.Dispose()
"""


def _windows(text: str, out: Path) -> Path:
    if os.name != "nt":
        raise RuntimeError("pas sous Windows")
    wav = out.with_suffix(".wav")
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as f:
        f.write(text)  # the text goes through a file, never the command line
    try:
        env = {**os.environ, "UQAC_AUDIO_OUT": str(wav), "UQAC_AUDIO_TEXT": f.name}
        proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _SAPI], env=env,
                              capture_output=True, text=True, timeout=TIMEOUT_S,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        Path(f.name).unlink(missing_ok=True)
    if proc.returncode != 0 or not wav.is_file():
        raise RuntimeError((proc.stderr or "").strip().splitlines()[0] if (proc.stderr or "").strip() else "échec")
    return wav


def record(phase_folder: Path, number: int, key: str, text: str) -> str:
    """Write the step's transcript and recording; returns one line for the agent (✓ or ⚠)."""
    base = step_base(phase_folder, number, key)
    try:
        base.parent.mkdir(parents=True, exist_ok=True)
        base.with_suffix(".txt").write_text(text.strip() + "\n", encoding="utf-8")
    except OSError as exc:
        return f"⚠ Résumé audio non enregistré ({base.parent}) : {exc}"
    for old in EXTENSIONS:  # a step redone: its new account replaces the old one
        base.with_suffix(old).unlink(missing_ok=True)
    errors = []
    # Edge twice (a dropped connection is common), then the others; every voice must speak French
    voices = (("voix Edge", _edge), ("voix Edge, 2e essai", _edge), ("synthèse vocale de Hermes", _hermes),
              ("voix Windows", _windows))
    for name, make in voices:
        target = base.with_suffix(".mp3")
        try:
            made = make(text, target)
            path = made if isinstance(made, Path) else target
            rel = path.relative_to(phase_folder.parent) if phase_folder.parent in path.parents else path
            return f"✓ Résumé audio : {rel}"
        except Exception as exc:  # noqa: BLE001 — try the next voice
            errors.append(f"{name} : {str(exc).strip()[:160] or type(exc).__name__}")
            target.unlink(missing_ok=True)
    return ("⚠ Résumé audio non créé (" + " ; ".join(errors) + "). Son texte est dans "
            f"{base.with_suffix('.txt').name} ; refais-le plus tard avec card_audio.")
