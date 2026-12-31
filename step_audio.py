"""Spoken summary of each finished step of a UQAC phase.

When a step's card is done, the agent gives a short spoken account in French of what was done (« audio » of
``card_done`` or ``card_audio``). This module writes it next to the phase's documents:

    <phase folder>/audio/<NN>-<card key>.mp3   the recording, NN = the step's number on the board
    <phase folder>/audio/<NN>-<card key>.txt   what it says (kept even when no voice could be made)

The user's own speech server comes first when Hermes's config.yaml names one (« plugins: entries:
uqac-project-management: voice: », see voice_setting); when it fails, the next voice is used and the answer says so.
Otherwise the voice is Microsoft Edge's Québec French voice (fr-CA-SylvieNeural, free, needs the Internet), tried twice.
Without it, Hermes's own text_to_speech tool (the provider the user chose) only when that voice speaks French
(Hermes's default Edge voice is English), then a French Windows voice (offline, .wav).
Nothing here raises: a step is done even when its recording could not be made.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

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


def _agent_module() -> Any:
    try:
        from . import uqac_agent
    except ImportError:
        import uqac_agent  # type: ignore[no-redef]
    return uqac_agent


def voice_setting() -> dict[str, Any]:
    """The speech server chosen in config.yaml (this agent's, else Hermes's main one), or {}:

        plugins:
          entries:
            uqac-project-management:
              voice:
                provider: litellm         # a provider of « providers: » (its « api » address and « key_env »)
                model: voicestudio-tts    # an OpenAI-compatible speech model of that provider
                voice: female-standard    # one named voice, so that every summary sounds the same
                language: fr              # optional, with « seed »: sent to the server as they are
    """
    ua = _agent_module()
    for home in dict.fromkeys((ua._current_home(), ua._root_home())):
        entries = (ua._read_yaml(home / "config.yaml").get("plugins") or {}).get("entries") or {}
        found = (entries.get(ua.PLUGIN_NAME) or {}).get("voice")
        if isinstance(found, dict) and found.get("provider"):
            return found
    return {}


def _provider(name: str) -> tuple[str, str]:
    """(address, key) of a provider of Hermes's config.yaml; its key stays in the environment or in .env."""
    ua = _agent_module()
    homes = list(dict.fromkeys((ua._current_home(), ua._root_home())))
    for home in homes:
        provider = (ua._read_yaml(home / "config.yaml").get("providers") or {}).get(name)
        address = str((provider or {}).get("api") or (provider or {}).get("base_url") or "").rstrip("/")
        if not address:
            continue
        variable = str(provider.get("key_env") or "")
        key = os.environ.get(variable, "") if variable else ""
        for env in homes if variable and not key else ():
            text = (env / ".env").read_text(encoding="utf-8", errors="replace") if (env / ".env").is_file() else ""
            line = re.search(rf"(?m)^\s*(?:export\s+)?{re.escape(variable)}\s*=\s*(.*?)\s*$", text)
            if line:
                key = line.group(1).strip("\"'")
                break
        if variable and not key:
            raise RuntimeError(f"clé {variable} introuvable")
        return address, key
    raise RuntimeError(f"fournisseur « {name} » absent de config.yaml")


def _server(text: str, out: Path) -> None:
    """The user's speech server (voice_setting): POST <api>/audio/speech, as OpenAI's API."""
    setting = voice_setting()
    address, key = _provider(str(setting["provider"]))
    body = {**{k: v for k, v in setting.items() if k != "provider"}, "input": text, "response_format": "mp3"}
    request = urllib.request.Request(address + "/audio/speech", data=json.dumps(body).encode("utf-8"), headers={
        "Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as answer:
            kind, sound = answer.headers.get_content_type(), answer.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"réponse {exc.code} du serveur") from None
    if not sound or not kind.startswith("audio/"):
        raise RuntimeError(f"le serveur n'a pas rendu de son ({kind})")
    out.write_bytes(sound)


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


def speak(text: str, target: Path) -> tuple[Path | None, str, list[str]]:
    """Say *text* into *target* (.mp3; .wav by the Windows voice), with the first voice that works. Returns the
    recording (None when no voice could), the voice used when it is not the chosen one (""), and what failed."""
    paths, instead, errors = _speak([text], [target])
    return (paths[0] if paths else None), instead, errors


def record_all(texts: list[str], folder: Path) -> tuple[list[Path], str, list[str]]:
    """Say *texts* into *folder*/voix<n>, all with the same voice: when it fails partway, everything is said again with
    the next one. Returns what ``speak`` does, with every recording ([] when no voice could)."""
    return _speak(texts, [folder / f"voix{n}.mp3" for n in range(len(texts))])


def _speak(texts: list[str], targets: list[Path]) -> tuple[list[Path], str, list[str]]:
    errors: list[str] = []
    # Edge twice (a dropped connection is common), then the others; every voice must speak French
    voices = (("voix Edge", _edge), ("voix Edge, 2e essai", _edge), ("synthèse vocale de Hermes", _hermes),
              ("voix Windows", _windows))
    try:
        chosen = voice_setting()
    except Exception as exc:  # noqa: BLE001 — a wrong config.yaml must not stop the step
        chosen = {}
        errors.append(f"réglage de la voix illisible : {str(exc)[:160]}")
    own = f"voix {chosen.get('voice') or chosen.get('model')} de {chosen['provider']}" if chosen else ""
    if chosen:
        voices = ((own, _server), *voices)
    for name, make in voices:
        try:
            paths = []
            for text, target in zip(texts, targets):
                made = make(text, target)
                paths.append(made if isinstance(made, Path) else target)
            instead = name if errors and name != own and (own or errors[0].startswith("réglage")) else ""
            return paths, instead, errors
        except Exception as exc:  # noqa: BLE001 — try the next voice
            errors.append(f"{name} : {str(exc).strip()[:160] or type(exc).__name__}")
            for target in targets:
                target.unlink(missing_ok=True)
    return [], "", errors


GOAL_LOCK = threading.Lock()  # two clicks: one recording at a time, the second finds the first one's


def goal(folder: Path, text: str, prefix: str = "but") -> tuple[Path | None, bytes, str]:
    """The recording of a goal (of the project, a phase or a step), made the first time it is asked for and kept in
    *folder*: its name changes with the text and the chosen voice. Returns (path, sound, problem). A recording by a
    stand-in voice is not kept: the next time tries the chosen voice again."""
    try:
        setting = voice_setting()
    except Exception:  # noqa: BLE001 — speak() reports it
        setting = {}
    mark = hashlib.sha256(json.dumps([text, setting], sort_keys=True, ensure_ascii=False, default=str).encode("utf-8"))
    base = f"{prefix}-{mark.hexdigest()[:16]}"
    with GOAL_LOCK:
        kept = next((folder / (base + e) for e in EXTENSIONS if (folder / (base + e)).is_file()), None)
        if kept is not None:
            return kept, kept.read_bytes(), ""
        folder.mkdir(parents=True, exist_ok=True)
        path, instead, errors = speak(text, folder / f"{base}.part.mp3")
        if path is None:
            return None, b"", "Aucune voix disponible (" + " ; ".join(errors) + ")"
        sound = path.read_bytes()
        if instead:
            path.unlink(missing_ok=True)
            return path, sound, f"{errors[0]}. Lu avec une autre voix ({instead})."
        final = folder / (base + path.suffix)
        path.replace(final)
        return final, sound, ""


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
    path, instead, errors = speak(text, base.with_suffix(".mp3"))
    if path is not None:
        rel = path.relative_to(phase_folder.parent) if phase_folder.parent in path.parents else path
        return f"✓ Résumé audio : {rel}" + (f"\n⚠ {errors[0]}. Enregistré avec une autre voix ({instead})." if instead else "")
    return ("⚠ Résumé audio non créé (" + " ; ".join(errors) + "). Son texte est dans "
            f"{base.with_suffix('.txt').name} ; refais-le plus tard avec card_audio.")
