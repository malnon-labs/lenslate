"""Read the cards aloud with a voice that is already on the PC (`lenslate speak [original]`).

Uses speech-dispatcher (`spd-say`) or espeak-ng, whichever is installed; nothing is downloaded and nothing leaves the
PC. With a Piper voice installed (`lenslate voice install en|es|pt|zh`, optional) the translations are read with it.
`lenslate speak` reads the translations, `lenslate speak original` the original lines (for learners), `lenslate speak
stop` silences it. Off the keyboard until a hotkey exists: it is a command and a tray menu entry.
"""
import os
import shutil
import subprocess

import cardtext
import plat

# a language code per script/target for the voice: spd-say and espeak-ng both take "-l / -v <code>"
TARGET_VOICE = {"English": "en", "Spanish": "es", "Portuguese (Brazil)": "pt-br", "Chinese (Simplified)": "zh",
                "Japanese": "ja", "Korean": "ko", "Russian": "ru"}


# the daemon's debug recording: called with what was spoken, by which voice, and how it went (None: not recording)
on_event = None


def _note(**what):
    if on_event is not None:
        try:
            on_event(**what)
        except Exception:  # noqa: BLE001 - logging must never stop the voice
            pass


def voice_for(language):
    import langs
    code = langs.target_code(language)
    return TARGET_VOICE.get(language) or ("zh" if code == "zh-hant" else code)


def source_voice(text):
    """The voice code of a line in its own language (for the originals)."""
    import langs
    if langs.KANA.search(text):
        return "ja"
    if langs.HANGUL.search(text):
        return "ko"
    if langs.HAN.search(text):
        return "zh"
    import config as cfgmod
    enabled = langs.sources(cfgmod.get("translator.sources"))
    if langs.CYRILLIC.search(text):
        return "uk" if "uk" in enabled else "ru"
    return next((voice_for(n) for c, n in langs.LATIN_ALONE.items() if c in enabled), "en")


# Windows' own voices, through .NET. The text comes in the environment, so nothing read off the screen is ever part of
# a command. Without a voice for the language, Windows' default one reads.
_SAPI = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
         "$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like "
         "($env:LENSLATE_VOICE + '*') } | Select-Object -First 1; "
         "if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }; $s.Speak($env:LENSLATE_SAY)")


def voice_env(text, voice):
    """The environment for command() on Windows; None elsewhere (this process's own)."""
    return dict(os.environ, LENSLATE_SAY=text[:30000], LENSLATE_VOICE=voice) if plat.WIN else None


def command(text, voice, which=shutil.which):
    """The command line that speaks `text`, or None when no speech tool is installed."""
    if plat.WIN:
        return ["powershell", "-NoProfile", "-NonInteractive", "-Command", _SAPI]
    if which("spd-say"):
        return ["spd-say", "--wait", "-l", voice.split("-")[0], "--", text]
    if which("espeak-ng"):
        return ["espeak-ng", "-v", voice, "--", text]
    return None


def speak(cards, original=False, language="English", which=shutil.which, popen=subprocess.Popen, piper=None,
          spawn=None):
    """Start reading the cards (reading order). Returns (number of lines, tool name) or (0, None).
    `piper(text, code) -> bool` speaks with an installed Piper voice (see voices.py); tried first for the target language
    (the originals use the system voices: Piper has no Japanese or Korean voice here). Piper makes the sound first and
    that takes a second or more for a screenful, so it runs in a thread (`spawn(fn)`, a daemon thread by default) and
    the overlay keeps answering; if Piper fails, the system voice reads instead."""
    which_text = "original" if original else "translation"
    lines = cardtext.text_of(cards, which_text).splitlines()
    if not lines:
        return 0, None
    text = "\n".join(lines)

    def system_voice():
        voice = source_voice(lines[0]) if original else voice_for(language)
        cmd = command(text, voice, which)
        _note(step="system voice", tool=cmd[0] if cmd else None, voice=voice, which=which_text, lines=len(lines),
              text=text)
        if cmd is not None:
            stop(which)
            extra = {"env": voice_env(text, voice), **plat.hidden()} if plat.WIN else {}
            proc = popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **extra)
            if plat.WIN:
                plat.tie(proc)
            _keep(proc)
        return cmd

    if not original:
        import voices
        code = voice_for(language).split("-")[0]
        if piper is not None or voices.available(code):
            say = piper or voices.say

            def work():
                import time
                t0, err = time.time(), None
                try:
                    ok = say(text, code)
                except Exception as e:  # noqa: BLE001 - a failing voice must not end the overlay's thread
                    ok, err = False, "%s: %s" % (type(e).__name__, e)
                _note(step="piper", voice=code, ok=bool(ok), error=err, start_s=round(time.time() - t0, 2),
                      which=which_text, lines=len(lines), text=text)
                if not ok:
                    system_voice()
            (spawn or _thread)(work)
            return len(lines), "piper"
    cmd = system_voice()
    return (len(lines), cmd[0]) if cmd is not None else (len(lines), None)


_PROC = []   # the system voice still reading (spd-say --wait / espeak-ng): ended by stop()


def _keep(proc):
    """Remember the voice process and reap it when it ends (lenslate keeps running for hours: an unreaped spd-say
    stayed behind as a <defunct> process after every read)."""
    if not hasattr(proc, "wait"):
        return
    _PROC[:] = [proc]
    _thread(proc.wait)


def _thread(fn):
    import threading
    threading.Thread(target=fn, daemon=True).start()


def stop(which=shutil.which, run=subprocess.run):
    import voices
    voices.stop()                    # a Piper sentence, being made or played
    for proc in _PROC:               # the system voice we started: ended even when its service does not answer
        if proc.poll() is None:
            proc.terminate()
    _PROC[:] = []
    if which("spd-say"):
        try:
            run(["spd-say", "--cancel"], capture_output=True, timeout=3)
        except (OSError, subprocess.SubprocessError):   # a hung speech service; our own process is ended above
            pass
