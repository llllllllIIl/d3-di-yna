"""Use the Italian Windows desktop voice without sending text off the PC."""
from __future__ import annotations

import base64
from functools import lru_cache
import os
import shutil
import subprocess

from .speaker import SpeakerError

MAX_TEXT_LENGTH = 140
_VOICE_SETUP = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$synth = [System.Speech.Synthesis.SpeechSynthesizer]::new()
$voice = $synth.GetInstalledVoices() |
    Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'it' } |
    Select-Object -First 1
if (-not $voice) { exit 3 }
"""


def _speech_command(script: str, data: bytes = b"") -> subprocess.CompletedProcess:
    encoded = base64.b64encode((_VOICE_SETUP + script).encode("utf-16-le")).decode("ascii")
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        input=data, capture_output=True, timeout=8,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


@lru_cache(maxsize=1)
def speech_voice() -> str | None:
    if os.name != "nt" or not shutil.which("powershell.exe"):
        return None
    try:
        result = _speech_command("[Console]::Write($voice.VoiceInfo.Name)")
        if result.returncode != 0:
            return None
        return result.stdout.decode("utf-8", errors="replace").strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def synthesize(text: object) -> bytes:
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT_LENGTH:
        raise SpeakerError(f"Scrivi un testo da 1 a {MAX_TEXT_LENGTH} caratteri.", 400)
    if not speech_voice():
        raise SpeakerError("Installa una voce desktop italiana nelle impostazioni di Windows.")
    try:
        result = _speech_command("""
$encodedText = [Console]::In.ReadToEnd()
$text = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($encodedText))
$stream = [System.IO.MemoryStream]::new()
try {
    $synth.SelectVoice($voice.VoiceInfo.Name)
    $synth.Rate = -1
    $synth.SetOutputToWaveStream($stream)
    $synth.Speak($text)
    $synth.SetOutputToNull()
    $bytes = $stream.ToArray()
    [Console]::OpenStandardOutput().Write($bytes, 0, $bytes.Length)
} finally {
    $synth.Dispose()
    $stream.Dispose()
}
""", base64.b64encode(text.strip().encode("utf-8")))
    except (OSError, subprocess.SubprocessError, UnicodeError) as error:
        raise SpeakerError("La sintesi vocale italiana sul PC non è riuscita.", 502) from error
    if result.returncode or not result.stdout.startswith(b"RIFF"):
        raise SpeakerError("La sintesi vocale italiana sul PC non è riuscita.", 502)
    return result.stdout
