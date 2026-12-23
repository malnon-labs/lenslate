"""Piper voices: the download steps with fake downloads (nothing is fetched, nothing third-party is run)."""
import io
import os
import tarfile
import tempfile
import types
import unittest
import zipfile

from tests import as_linux, ROOT, WIN  # noqa: F401 - sets up the scratch folders first
import voices


def fake_piper(program=True):
    """What the download for this system holds (a zip on Windows), with or without the program."""
    if not WIN:
        return fake_piper_tar() if program else fake_tar_without_piper()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("piper/piper.exe" if program else "readme.txt", b"x")
    return buf.getvalue()


def fake_tar_without_piper():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        ti = tarfile.TarInfo("readme.txt")
        ti.size = 1
        t.addfile(ti, io.BytesIO(b"x"))
    return buf.getvalue()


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


PIPER = voices.PIPER_URL.rsplit("/", 1)[1]
FILES = {PIPER: fake_piper(), ".onnx": b"MODEL" * 10, ".onnx.json": b"{}"}


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.lines = []

    def install(self, code="en", files=None):
        op = opener(files or FILES)
        path = voices.install(code, self.base, op, self.lines.append, pins={})
        return path, op

    def test_install_fetches_piper_and_the_voice_and_says_where_the_licence_is(self):
        path, op = self.install("pt")
        self.assertTrue(voices.available("pt", self.base))
        self.assertFalse(voices.available("en", self.base))
        self.assertTrue(path.endswith("pt_BR-faber-medium.onnx"))
        self.assertEqual(sum(u.endswith(PIPER) for u in op.seen), 1)
        self.assertTrue(any("MODEL_CARD" in l and "pt/pt_BR/faber/medium" in l for l in self.lines))
        self.assertEqual(sum("sha256" in l for l in self.lines), 3)   # piper, model, model json

    def test_a_second_voice_does_not_download_piper_again(self):
        self.install("pt")
        _p, op = self.install("en")
        self.assertFalse(any(u.endswith(PIPER) for u in op.seen))
        self.assertTrue(voices.available("en", self.base))

    def test_unknown_language_and_oversize_download_are_refused(self):
        with self.assertRaises(ValueError):
            self.install("xx")
        with self.assertRaises(ValueError):
            voices._get("https://x/big", os.path.join(self.base, "big"), opener({"big": b"x" * 2048}), 1024)
        self.assertFalse(os.path.exists(os.path.join(self.base, "big")))

    def test_a_checksum_mismatch_is_refused_and_nothing_is_kept(self):
        pins = {voices.PIPER_URL: "0" * 64}
        with self.assertRaises(ValueError) as cm:
            voices.install("en", self.base, opener(FILES), self.lines.append, pins=pins)
        self.assertIn("checksum", str(cm.exception))
        self.assertFalse(voices.piper_path(self.base))
        self.assertFalse(os.path.exists(os.path.join(self.base, "en_US-lessac-low.onnx")))

    def test_the_known_checksums_cover_every_file_install_fetches(self):
        for code, (name, path) in voices.VOICES.items():
            for ext in (".onnx", ".onnx.json"):
                self.assertIn(voices.HF + path + name + ext, voices.PINS, (code, ext))
        self.assertIn(voices.PIPER_URL, voices.PINS)
        self.assertTrue(all(len(h) == 64 for h in voices.PINS.values()))

    def test_member_checks(self):
        def tar_with(*members):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w") as t:
                for name, kind, link in members:
                    ti = tarfile.TarInfo(name)
                    ti.type = kind
                    ti.linkname = link
                    t.addfile(ti, io.BytesIO(b"") if kind == tarfile.REGTYPE else None)
            buf.seek(0)
            return tarfile.open(fileobj=buf)
        ok = tar_with(("piper", tarfile.DIRTYPE, ""), ("piper/lib.so.1", tarfile.REGTYPE, ""), ("piper/lib.so", tarfile.SYMTYPE, "lib.so.1"))
        voices.check_members(ok)
        for bad in (("/etc/x", tarfile.REGTYPE, ""), ("a/../../x", tarfile.REGTYPE, ""),
                    ("piper/l", tarfile.SYMTYPE, "/etc/passwd"), ("piper/l", tarfile.SYMTYPE, "../x"),
                    ("piper/l", tarfile.SYMTYPE, "sub/x"), ("piper/h", tarfile.LNKTYPE, "piper/lib"),
                    ("piper/dev", tarfile.CHRTYPE, "")):
            with self.assertRaises(ValueError, msg=bad):
                voices.check_members(tar_with(bad))

    def test_a_tar_that_tries_to_leave_the_folder_is_refused(self):
        evil = fake_piper_tar({"../escape.txt": b"x"})
        if WIN:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("piper/piper.exe", b"x")
                z.writestr("../escape.txt", b"x")
            evil = buf.getvalue()
        with self.assertRaises(Exception):
            self.install("en", dict(FILES, **{PIPER: evil}))
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.base), "escape.txt")))

    def test_a_download_without_the_piper_program_is_refused(self):
        with self.assertRaises(ValueError):
            self.install("en", dict(FILES, **{PIPER: fake_piper(program=False)}))


class CompatibleConfigTests(unittest.TestCase):
    def write(self, keys):
        import json
        p = os.path.join(tempfile.mkdtemp(), "v.onnx.json")
        json.dump({"audio": {"sample_rate": 22050}, "phoneme_id_map": {k: [i] for i, k in enumerate(keys)}}, open(p, "w"))
        return p

    def test_multi_character_phoneme_keys_are_dropped_and_the_rest_kept(self):
        import json
        p = self.write(["_", "a", "ɪ", "aɪ", "aʊ", "ɔɪ", "eɪ", "oʊ"])
        self.assertEqual(voices.make_compatible(p), 5)
        cfg = json.load(open(p))
        self.assertEqual(sorted(cfg["phoneme_id_map"]), ["_", "a", "ɪ"])
        self.assertEqual(cfg["audio"]["sample_rate"], 22050)

    def test_it_is_idempotent_and_leaves_good_or_broken_files_alone(self):
        p = self.write(["_", "a"])
        before = open(p).read()
        self.assertEqual(voices.make_compatible(p), 0)
        self.assertEqual(open(p).read(), before)
        self.assertEqual(voices.make_compatible(os.path.join(tempfile.mkdtemp(), "none.json")), 0)
        bad = os.path.join(tempfile.mkdtemp(), "bad.json")
        open(bad, "w").write("not json")
        self.assertEqual(voices.make_compatible(bad), 0)

    def test_an_installed_voice_is_repaired_when_it_is_looked_up(self):
        import json
        base = tempfile.mkdtemp()
        open(os.path.join(base, "pt_BR-faber-medium.onnx"), "w").write("x")
        p = os.path.join(base, "pt_BR-faber-medium.onnx.json")
        json.dump({"phoneme_id_map": {"a": [1], "aɪ": [2]}}, open(p, "w"))
        self.assertTrue(voices.voice_path("pt", base))
        self.assertEqual(list(json.load(open(p))["phoneme_id_map"]), ["a"])


class SayTests(unittest.TestCase):
    def tearDown(self):
        import shutil
        if voices._last_dir:                                # the folder a fake sentence made
            shutil.rmtree(voices._last_dir, ignore_errors=True)
            voices._last_dir = None

    def setUp(self):
        as_linux(self)
        self.base = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.base, "piper"))
        p = os.path.join(self.base, "piper", "piper")
        open(p, "w").write("#!/bin/sh\n")
        os.chmod(p, 0o755)
        for ext in (".onnx", ".onnx.json"):
            open(os.path.join(self.base, "en_US-lessac-low" + ext), "w").write("x")

    def test_the_previous_sentence_s_temp_folder_is_removed(self):
        def run(cmd, **kw):
            open(cmd[cmd.index("--output_file") + 1], "wb").write(b"RIFF")
            return types.SimpleNamespace(returncode=0)
        played = []
        for _i in range(2):
            voices.say("x", "en", self.base, which=lambda t: "/bin/" + t, run=run, popen=lambda c, **k: played.append(c[-1]))
        self.assertFalse(os.path.exists(os.path.dirname(played[0])), "the first folder is gone")
        self.assertTrue(os.path.exists(os.path.dirname(played[1])))

    def make_run(self, on_run=None):
        def run(cmd, **kw):
            open(cmd[cmd.index("--output_file") + 1], "wb").write(b"RIFF")
            if on_run:
                on_run()
            return types.SimpleNamespace(returncode=0)
        return run

    class Player:
        def __init__(self):
            self.ended = False

        def poll(self):
            return None

        def terminate(self):
            self.ended = True

    def test_stop_ends_the_sentence_being_played(self):
        players = []

        def popen(cmd, **kw):
            players.append(self.Player())
            return players[-1]
        voices.say("one", "en", self.base, which=lambda t: "/bin/" + t, run=self.make_run(), popen=popen)
        voices.stop()
        self.assertTrue(players[0].ended)

    def test_a_new_sentence_ends_the_one_before(self):
        players = []

        def popen(cmd, **kw):
            players.append(self.Player())
            return players[-1]
        for _i in range(2):
            voices.say("x", "en", self.base, which=lambda t: "/bin/" + t, run=self.make_run(), popen=popen)
        self.assertEqual([p.ended for p in players], [True, False])
        voices.stop()

    def test_stop_while_the_sound_is_still_being_made_means_it_is_never_played(self):
        played = []
        ok = voices.say("x", "en", self.base, which=lambda t: "/bin/" + t, run=self.make_run(on_run=voices.stop),
                        popen=lambda cmd, **kw: played.append(cmd))
        self.assertTrue(ok)
        self.assertEqual(played, [])

    def test_a_stop_racing_the_player_start_cannot_leave_it_playing(self):
        """The player is started inside the same lock stop() takes, so a stop is either before (nothing plays) or after
        (the player exists and is ended); never in between."""
        import threading as th
        order = []
        started = th.Event()

        def popen(cmd, **kw):
            order.append("popen-begin")
            started.set()
            th.Event().wait(0.2)                  # a slow start: stop() arrives meanwhile
            order.append("popen-end")
            return self.Player()
        t = th.Thread(target=lambda: voices.say("x", "en", self.base, which=lambda n: "/bin/" + n, run=self.make_run(),
                                                popen=popen))
        t.start()
        started.wait(2)
        voices.stop()                             # blocks until the player exists, then ends it
        order.append("stop-done")
        t.join()
        self.assertEqual(order, ["popen-begin", "popen-end", "stop-done"])

    def test_speech_stop_also_stops_piper(self):
        import speech
        players = []
        voices.say("x", "en", self.base, which=lambda t: "/bin/" + t, run=self.make_run(),
                   popen=lambda cmd, **kw: players.append(self.Player()) or players[-1])
        speech.stop(which=lambda t: None)
        self.assertTrue(players[0].ended)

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
    def setUp(self):
        as_linux(self)

    def test_translations_go_to_piper_first_and_originals_never(self):
        from PySide6.QtCore import QRect
        import speech
        cards = [{"rect": QRect(0, 0, 9, 9), "orig": "ゲーム", "tr": "Game", "lh": 16}]
        said = []
        self.assertEqual(speech.speak(cards, language="Spanish", piper=lambda t, c: said.append((t, c)) or True,
                                      spawn=lambda fn: fn()), (1, "piper"))
        self.assertEqual(said, [("Game", "es")])
        said.clear()
        speech.speak(cards, original=True, which=lambda t: None, piper=lambda t, c: said.append(1) or True,
                     spawn=lambda fn: fn())
        self.assertEqual(said, [])


if __name__ == "__main__":
    unittest.main()
