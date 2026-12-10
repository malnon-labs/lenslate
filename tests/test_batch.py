"""`lenslate batch`: finding images, the side list, resuming, drawing from a corrected list (no models)."""
import json
import os
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QGuiApplication, QImage

APP = QGuiApplication.instance() or QGuiApplication([])
import batch  # noqa: E402


def make_png(path, shade=40):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img = QImage(300, 120, QImage.Format_RGB32)
    img.fill(QColor(shade, shade, shade))
    assert img.save(path)


def fake_entries(img):
    return [{"rect": [150, 60, 100, 20], "orig": "b", "tr": "second", "lh": 16, "bg": "#000000", "fg": "#ffffff"},
            {"rect": [10, 10, 100, 20], "orig": "a", "tr": "first", "lh": 16, "bg": "#000000", "fg": "#ffffff"}]


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.inp = os.path.join(self.tmp, "in")
        make_png(os.path.join(self.inp, "a.png"))
        make_png(os.path.join(self.inp, "sub", "b.png"), 90)
        open(os.path.join(self.inp, "notes.txt"), "w").close()
        self.out = os.path.join(self.tmp, "out")

    def run_batch(self, **kw):
        calls = []

        def translate(img):
            calls.append(1)
            return fake_entries(img)
        s = batch.run([self.inp], self.out, lang="pt-BR", translate=translate, progress=lambda *_: None, **kw)
        return s, len(calls)

    def test_collect_keeps_subfolders_and_skips_other_files_and_own_output(self):
        make_png(os.path.join(self.inp, "a.pt-BR.png"))   # a copy lenslate wrote earlier
        rels = [r for _p, r in batch.collect([self.inp], ["pt-BR"])]
        self.assertEqual(rels, ["a.png", os.path.join("sub", "b.png")])

    def test_entries_are_in_reading_order(self):
        cards = [{"rect": QRect(200, 50, 10, 10), "orig": "c", "tr": "3", "bg": QColor("#000"), "fg": QColor("#fff"), "lh": 9},
                 {"rect": QRect(5, 50, 10, 10), "orig": "b", "tr": "2", "bg": QColor("#000"), "fg": QColor("#fff"), "lh": 9},
                 {"rect": QRect(300, 5, 10, 10), "orig": "a", "tr": None, "bg": QColor("#000"), "fg": QColor("#fff"), "lh": 9}]
        self.assertEqual([e["orig"] for e in batch.entries_from_cards(cards)], ["a", "b", "c"])

    def test_a_run_for_another_language_does_not_translate_the_first_run_s_pictures(self):
        make_png(os.path.join(self.inp, "lenslate-en", "a.en.png"))
        make_png(os.path.join(self.inp, "elsewhere", "b.es.png"))                    # tagged with another target code
        make_png(os.path.join(self.inp, "custom-out", "c.png"))
        with open(os.path.join(self.inp, "custom-out", batch.MANIFEST), "w") as f:     # a --out folder inside the input
            f.write("{}")
        rels = [r for _p, r in batch.collect([self.inp], ["pt"])]
        self.assertEqual(rels, ["a.png", os.path.join("sub", "b.png")])

    def test_a_transparent_picture_stays_transparent_where_nothing_is_drawn(self):
        inp = os.path.join(self.tmp, "alpha")
        os.makedirs(inp)
        img = QImage(120, 40, QImage.Format_ARGB32)
        img.fill(QColor(0, 0, 0, 0))
        img.save(os.path.join(inp, "t.png"))
        ent = lambda im: [{"rect": [5, 5, 60, 20], "orig": "x", "tr": "Hello", "lh": 16, "bg": "#000000", "fg": "#ffffff"}]  # noqa: E731
        out = os.path.join(self.tmp, "alpha-out")
        s = batch.run([inp], out, lang="en", translate=ent, progress=lambda *_: None, inpaint=True)   # inpaint is skipped
        self.assertEqual(s["done"], 1)
        o = QImage(os.path.join(out, "t.en.png"))
        self.assertTrue(o.hasAlphaChannel())
        self.assertEqual(o.pixelColor(115, 35).alpha(), 0)          # far from the text: still see-through
        self.assertGreater(o.pixelColor(10, 15).alpha(), 0)         # the card is drawn
        batch.apply_lists([inp], out, "en", progress=lambda *_: None)
        self.assertEqual(QImage(os.path.join(out, "t.en.png")).pixelColor(115, 35).alpha(), 0)

    def test_a_picture_with_no_text_is_listed_apart(self):
        said = []
        s = batch.run([self.inp], os.path.join(self.tmp, "empty-out"), lang="en", translate=lambda im: [],
                      progress=said.append)
        self.assertEqual((s["done"], sorted(s["empty"])), (2, sorted(["a.png", os.path.join("sub", "b.png")])))
        self.assertTrue(any("no text found" in x for x in said), said)

    def test_output_names(self):
        self.assertEqual(batch.output_names(os.path.join("sub", "b.png"), "es"),
                         (os.path.join("sub", "b.es.png"), os.path.join("sub", "b.es.json")))

    def test_run_writes_images_and_lists_in_reading_order(self):
        s, n = self.run_batch()
        self.assertEqual((s["done"], s["skipped"], s["failed"], n), (2, 0, [], 2))
        self.assertTrue(os.path.exists(os.path.join(self.out, "a.pt-BR.png")))
        self.assertTrue(os.path.exists(os.path.join(self.out, "sub", "b.pt-BR.png")))
        lang, src, lines = batch.read_list(os.path.join(self.out, "sub", "b.pt-BR.json"))
        self.assertEqual((lang, src), ("pt-BR", os.path.join("sub", "b.png")))
        self.assertEqual(len(lines), 2)
        self.assertTrue(QImage(os.path.join(self.out, "a.pt-BR.png")).width() == 300)

    def test_originals_are_untouched(self):
        before = batch.file_hash(os.path.join(self.inp, "a.png"))
        self.run_batch()
        self.assertEqual(batch.file_hash(os.path.join(self.inp, "a.png")), before)
        self.assertEqual(sorted(os.listdir(self.inp)), ["a.png", "notes.txt", "sub"])

    def test_second_run_skips_done_images_and_force_redoes_them(self):
        self.run_batch()
        s, n = self.run_batch()
        self.assertEqual((s["done"], s["skipped"], n), (0, 2, 0))
        s, n = self.run_batch(force=True)
        self.assertEqual((s["done"], n), (2, 2))

    def test_changed_image_or_deleted_output_is_done_again(self):
        self.run_batch()
        make_png(os.path.join(self.inp, "a.png"), 200)             # the image changed
        os.remove(os.path.join(self.out, "sub", "b.pt-BR.png"))     # an output went missing
        s, n = self.run_batch()
        self.assertEqual((s["done"], s["skipped"]), (2, 0))

    def test_stop_resumes_where_it_ended(self):
        seen = []
        s = batch.run([self.inp], self.out, lang="pt-BR", translate=fake_entries, progress=lambda *_: None,
                      stop=lambda: bool(seen.append(1)) or len(seen) > 1)
        self.assertTrue(s["stopped"])
        self.assertEqual(s["done"], 1)
        s, n = self.run_batch()
        self.assertEqual((s["done"], s["skipped"]), (1, 1))

    def test_one_bad_image_does_not_stop_the_folder(self):
        def translate(img):
            if img.width() == 300 and not getattr(translate, "n", 0):
                translate.n = 1
                raise RuntimeError("reader crashed")
            return fake_entries(img)
        s = batch.run([self.inp], self.out, lang="pt-BR", translate=translate, progress=lambda *_: None)
        self.assertEqual((s["done"], len(s["failed"])), (1, 1))
        self.assertIn("reader crashed", s["failed"][0][1])
        s2, n = self.run_batch()   # the failed one is tried again, the finished one is not
        self.assertEqual((s2["done"], s2["skipped"], n), (1, 1, 1))

    def test_text_only_writes_no_image(self):
        s, _n = self.run_batch(text_only=True)
        self.assertEqual(s["done"], 2)
        self.assertFalse(os.path.exists(os.path.join(self.out, "a.pt-BR.png")))
        self.assertTrue(os.path.exists(os.path.join(self.out, "a.pt-BR.json")))

    def test_corrected_list_is_applied_without_reading(self):
        self.run_batch(text_only=True)
        lst = os.path.join(self.out, "a.pt-BR.json")
        with open(lst, encoding="utf-8") as f:
            data = json.load(f)
        data["lines"][0]["tr"] = "corrected"
        data["lines"][1]["tr"] = ""      # an emptied line is not drawn
        with open(lst, "w", encoding="utf-8") as f:
            json.dump(data, f)
        r = batch.apply_lists([self.inp], self.out, "pt-BR", progress=lambda *_: None)
        self.assertEqual((r["redrawn"], r["missing"]), (2, []))
        out = QImage(os.path.join(self.out, "a.pt-BR.png"))
        orig = QImage(os.path.join(self.inp, "a.png"))
        self.assertNotEqual(out, orig)                       # the corrected line was drawn
        self.assertEqual(len(batch.cards_from_entries(data["lines"])), 1)   # the emptied one was not
        os.remove(os.path.join(self.out, "sub", "b.pt-BR.json"))
        r = batch.apply_lists([self.inp], self.out, "pt-BR", progress=lambda *_: None)
        self.assertEqual(r["missing"], [os.path.join("sub", "b.png")])

    def test_bad_list_is_refused(self):
        p = os.path.join(self.tmp, "x.json")
        with open(p, "w") as f:
            json.dump({"nope": 1}, f)
        with self.assertRaises(ValueError):
            batch.read_list(p)

    def test_options(self):
        paths, o = batch.parse_args(["a", "--reading", "accurate", "--translator", "llm", "--preview", "b", "--text-only"])
        self.assertEqual((paths, o["reading"], o["translator"], o["preview"], o["text_only"]),
                         (["a", "b"], "accurate", "llm", 3, True))
        self.assertEqual(batch.parse_args(["a", "--preview", "5"])[1]["preview"], 5)
        self.assertEqual(batch.parse_args(["a", "--game", "Hades.exe"])[1]["game"], "Hades.exe")
        for bad in (["a", "--reading", "slow"], ["a", "--translator"], ["a", "--wat"]):
            with self.assertRaises(ValueError):
                batch.parse_args(bad)

    def test_spread_picks_first_last_and_middle(self):
        self.assertEqual(batch.spread(list(range(10)), 3), [0, 4, 9])   # round(4.5) -> 4
        self.assertEqual(batch.spread(list(range(10)), 1), [0])
        self.assertEqual(batch.spread([1, 2], 5), [1, 2])

    def test_preview_goes_to_its_own_folder_and_does_not_count_as_done(self):
        s, n = self.run_batch(preview=1)
        self.assertEqual((s["done"], n), (1, 1))
        self.assertTrue(os.path.isdir(os.path.join(self.out, "preview")))
        self.assertEqual([f for f in os.listdir(self.out) if f != "preview"], [])
        s, n = self.run_batch()   # the real run does everything
        self.assertEqual((s["done"], s["skipped"]), (2, 0))

    def test_corrupt_manifest_means_start_over(self):
        os.makedirs(self.out)
        with open(os.path.join(self.out, batch.MANIFEST), "w") as f:
            f.write("{broken")
        s, n = self.run_batch()
        self.assertEqual(s["done"], 2)




class InpaintTests(unittest.TestCase):
    def gradient_with_text(self):
        """A horizontal gradient (40..200) with white 'letters' (vertical strokes) in a box."""
        import numpy as np
        arr = np.zeros((60, 200, 3), np.uint8)
        arr[:] = np.linspace(40, 200, 200).astype(np.uint8)[None, :, None]
        clean = arr.copy()
        for x in range(60, 130, 6):
            arr[20:40, x:x + 2] = 255
        return arr, clean

    def entry(self):
        return {"rect": [55, 15, 80, 30], "orig": "x", "tr": "Hello", "lh": 16, "bg": "#7d7d7d", "fg": "#ffffff"}

    def test_the_text_is_filled_in_from_the_gradient_around_it(self):
        import numpy as np
        arr, clean = self.gradient_with_text()
        out = batch._bits(batch.inpaint_text(batch._from_array(arr), [self.entry()]))
        inside = (slice(20, 40), slice(58, 132))
        err = np.abs(out[inside].astype(int) - clean[inside].astype(int)).mean()
        before = np.abs(arr[inside].astype(int) - clean[inside].astype(int)).mean()
        self.assertLess(err, 8, "the strokes are gone and the gradient is back")
        self.assertLess(err, before / 4)
        self.assertTrue((out[:, :50] == arr[:, :50]).all())       # nothing outside the text's box is touched
        self.assertTrue((out[:, 140:] == arr[:, 140:]).all())

    def test_entries_without_a_translation_are_left_alone(self):
        arr, _clean = self.gradient_with_text()
        e = dict(self.entry(), tr="  ")
        out = batch._bits(batch.inpaint_text(batch._from_array(arr), [e]))
        self.assertTrue((out == arr).all())

    def test_roundtrip_of_the_array_helpers(self):
        arr, _c = self.gradient_with_text()
        self.assertTrue((batch._bits(batch._from_array(arr)) == arr).all())

    def test_a_box_at_the_edge_of_the_picture_does_not_crash(self):
        arr, _c = self.gradient_with_text()
        e = dict(self.entry(), rect=[-10, -10, 40, 30])
        batch.inpaint_text(batch._from_array(arr), [e])

    def test_flag_draws_without_a_card_and_is_parsed(self):
        self.assertTrue(batch.parse_args(["a", "--inpaint"])[1]["inpaint"])
        img = batch._from_array(self.gradient_with_text()[0])
        plain, filled = batch.draw(img, [self.entry()]), batch.draw(img, [self.entry()], inpaint=True)
        self.assertEqual((plain.width(), filled.width()), (200, 200))
        self.assertNotEqual(plain, filled)


class SaysWhatItFound(unittest.TestCase):
    def test_another_language_is_named(self):
        import batch
        why = batch.found_instead(["开始游戏", "设置选项"], {"ja"}, "en")
        self.assertIn("Chinese", why)
        self.assertIn("zh", why)

    def test_text_already_in_the_target_language(self):
        import batch
        self.assertIn("translate into", batch.found_instead(["Start game", "Options"], {"ja"}, "en"))

    def test_nothing_readable_says_nothing(self):
        import batch
        self.assertEqual(batch.found_instead(["12/45", "×"], {"ja"}, "en"), "")
        self.assertEqual(batch.found_instead([], {"ja"}, "en"), "")


if __name__ == "__main__":
    unittest.main()
