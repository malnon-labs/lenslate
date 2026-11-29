"""Piper voices: the download steps with fake downloads (nothing is fetched, nothing third-party is run)."""
import io
import os
import tarfile
import tempfile
import types
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import voices


def fake_piper_tar(extra=None):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        data = b"#!/bin/sh\necho piper\n"
        ti = tarfile.TarInfo("piper/piper")
        ti.size, ti.mode = len(data), 0o755
        t.addfile(ti, io.BytesIO(data))
        for name, payload in (extra or {}).items():
            ti = tarfile.TarInfo(name)
            ti.size = len(payload)
            t.addfile(ti, io.BytesIO(payload))
    return buf.getvalue()


class Reply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener(files):
    seen = []

    def op(req, timeout=0):
        seen.append(req.full_url)
        for suffix, payload in files.items():
            if req.full_url.endswith(suffix):
                return Reply(payload)
        raise OSError("not found: " + req.full_url)
    op.seen = seen
    return op


FILES = {"piper_linux_x86_64.tar.gz": fake_piper_tar(), ".onnx": b"MODEL" * 10, ".onnx.json": b"{}"}


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.lines = []

    def install(self, code="en", files=None):
        op = opener(files or FILES)
        path = voices.install(code, self.base, op, self.lines.append)
        return path, op

    def test_install_fetches_piper_and_the_voice_and_says_where_the_licence_is(self):
        path, op = self.install("pt")
        self.assertTrue(voices.available("pt", self.base))
        self.assertFalse(voices.available("en", self.base))
        self.assertTrue(path.endswith("pt_BR-faber-medium.onnx"))
        self.assertEqual(sum(u.endswith("piper_linux_x86_64.tar.gz") for u in op.seen), 1)
        self.assertTrue(any("MODEL_CARD" in l and "pt/pt_BR/faber/medium" in l for l in self.lines))
        self.assertEqual(sum("sha256" in l for l in self.lines), 3)   # piper, model, model json

    def test_a_second_voice_does_not_download_piper_again(self):
        self.install("pt")
        _p, op = self.install("en")
        self.assertFalse(any(u.endswith(".tar.gz") for u in op.seen))
        self.assertTrue(voices.available("en", self.base))

    def test_unknown_language_and_oversize_download_are_refused(self):
        with self.assertRaises(ValueError):
            self.install("xx")
        with self.assertRaises(ValueError):
            voices._get("https://x/big", os.path.join(self.base, "big"), opener({"big": b"x" * 2048}), 1024)
        self.assertFalse(os.path.exists(os.path.join(self.base, "big")))

    def test_a_tar_that_tries_to_leave_the_folder_is_refused(self):
        evil = fake_piper_tar({"../escape.txt": b"x"})
        with self.assertRaises(Exception):
            self.install("en", dict(FILES, **{"piper_linux_x86_64.tar.gz": evil}))
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.base), "escape.txt")))

    def test_a_download_without_the_piper_program_is_refused(self):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            ti = tarfile.TarInfo("readme.txt")
            ti.size = 1
            t.addfile(ti, io.BytesIO(b"x"))
        with self.assertRaises(ValueError):
            self.install("en", dict(FILES, **{"piper_linux_x86_64.tar.gz": buf.getvalue()}))


class SayTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.base, "piper"))
        p = os.path.join(self.base, "piper", "piper")
        open(p, "w").write("#!/bin/sh\n")
        os.chmod(p, 0o755)
        for ext in (".onnx", ".onnx.json"):
            open(os.path.join(self.base, "en_US-lessac-low" + ext), "w").write("x")

    def test_say_synthesises_then_plays_in_the_background(self):
        played, ran = [], []

        def run(cmd, **kw):
            ran.append((cmd, kw["input"]))
            open(cmd[cmd.index("--output_file") + 1], "wb").write(b"RIFF")
            return types.SimpleNamespace(returncode=0)
        ok = voices.say("Hello", "en", self.base, which=lambda t: t == "aplay" and "/usr/bin/aplay", run=run,
                        popen=lambda cmd, **kw: played.append(cmd))
        self.assertTrue(ok)
        self.assertEqual(ran[0][1], b"Hello")
        self.assertEqual(played[0][:2], ["aplay", "-q"])
        self.assertTrue(played[0][2].endswith("say.wav"))

    def test_no_voice_no_player_or_a_failing_synth_means_false_so_speech_falls_back(self):
        self.assertFalse(voices.say("x", "pt", self.base, which=lambda t: "/bin/" + t))                     # voice missing
        self.assertFalse(voices.say("x", "en", self.base, which=lambda t: None))                            # no player
        self.assertFalse(voices.say("x", "en", self.base, which=lambda t: "/bin/" + t,
                                    run=lambda *a, **k: types.SimpleNamespace(returncode=1)))


class SpeechUsesPiperTests(unittest.TestCase):
    def test_translations_go_to_piper_first_and_originals_never(self):
        from PySide6.QtCore import QRect
        import speech
        cards = [{"rect": QRect(0, 0, 9, 9), "orig": "ゲーム", "tr": "Game", "lh": 16}]
        said = []
        self.assertEqual(speech.speak(cards, language="Spanish", piper=lambda t, c: said.append((t, c)) or True), (1, "piper"))
        self.assertEqual(said, [("Game", "es")])
        said.clear()
        speech.speak(cards, original=True, which=lambda t: None, piper=lambda t, c: said.append(1) or True)
        self.assertEqual(said, [])


if __name__ == "__main__":
    unittest.main()
