"""Read the cards aloud with a voice that is already on the PC (`lenslate speak [original]`).

Uses speech-dispatcher (`spd-say`) or espeak-ng, whichever is installed; nothing is downloaded and nothing leaves the
PC. With a Piper voice installed (`lenslate voice install en|es|pt|zh`, optional) the translations are read with it.
`lenslate speak` reads the translations, `lenslate speak original` the original lines (for learners), `lenslate speak
stop` silences it. Off the keyboard until a hotkey exists: it is a command and a tray menu entry.
"""
import shutil
import subprocess

import cardtext

# a language code per script/target for the voice: spd-say and espeak-ng both take "-l / -v <code>"
TARGET_VOICE = {"English": "en", "Spanish": "es", "Portuguese (Brazil)": "pt-br", "Chinese (Simplified)": "zh"}


def voice_for(language):
    return TARGET_VOICE.get(language, "en")


def source_voice(text):
    """The voice code of a line in its own language (for the originals)."""
    import langs
    if langs.KANA.search(text):
        return "ja"
    if langs.HANGUL.search(text):
        return "ko"
    if langs.CYRILLIC.search(text):
        return "ru"
    if langs.HAN.search(text):
        return "zh"
    return "en"


def command(text, voice, which=shutil.which):
    """The command line that speaks `text`, or None when no speech tool is installed."""
    if which("spd-say"):
        return ["spd-say", "--wait", "-l", voice.split("-")[0], "--", text]
    if which("espeak-ng"):
        return ["espeak-ng", "-v", voice, "--", text]
    return None


def speak(cards, original=False, language="English", which=shutil.which, popen=subprocess.Popen, piper=None):
    """Start reading the cards (reading order). Returns (number of lines, tool name) or (0, None).
    `piper(text, code) -> bool` speaks with an installed Piper voice (see voices.py); tried first for the target language
    (the originals use the system voices: Piper has no Japanese or Korean voice here)."""
    which_text = "original" if original else "translation"
    lines = cardtext.text_of(cards, which_text).splitlines()
    if not lines:
        return 0, None
    if piper is None:
        import voices
        piper = voices.say
    if not original and piper("\n".join(lines), voice_for(language).split("-")[0]):
        return len(lines), "piper"
    voice = source_voice(lines[0]) if original else voice_for(language)
    cmd = command("\n".join(lines), voice, which)
    if cmd is None:
        return len(lines), None
    stop(which)
    popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return len(lines), cmd[0]


def stop(which=shutil.which, run=subprocess.run):
    if which("spd-say"):
        run(["spd-say", "--cancel"], capture_output=True, timeout=3)
    elif which("pkill"):
        run(["pkill", "-x", "espeak-ng"], capture_output=True, timeout=3)
