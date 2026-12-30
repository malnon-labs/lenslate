"""Long prose through a language model (prose.py, docs/SPEC-prose.md): what goes along with each piece, how the answer is checked. No models: `ask` stands in for one."""
import os
import shutil
import tempfile
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - the scratch folders come first
import books
import config as cfgmod
import hwcheck
import prose


class Model:
    """Remembers what it was asked. says: {text: answer, or a list of answers in turn}"""

    def __init__(self, says=()):
        self.says, self.asked = dict(says), []

    def __call__(self, text, context):
        self.asked.append((text, [a for a, _b in context]))
        got = self.says.get(text, "T" + text.lower())
        got = got.pop(0) if isinstance(got, list) else got
        if isinstance(got, Exception):
            raise got
        return got


class Earlier(unittest.TestCase):
    def test_the_pieces_before_go_along_in_reading_order(self):
        m = Model()
        p = prose.Prose(m)
        for t in ("One two.", "Three four.", "Five six."):
            p.translate(t)
        self.assertEqual([c for _t, c in m.asked], [[], ["One two."], ["One two.", "Three four."]])

    def test_a_piece_translated_on_an_earlier_day_counts_too(self):
        m = Model()
        p = prose.Prose(m)
        p.known("One two.", "Eins zwei.")
        p.translate("Three four.")
        self.assertEqual(m.asked[0][1], ["One two."])

    def test_the_history_only_grows_until_it_is_cut_to_the_last_ones(self):
        """The model keeps what it has read: with the same beginning each time, only the new piece costs time."""
        m = Model()
        p = prose.Prose(m)
        for i in range(40):
            p.translate("Sentence number %d." % i)
        lengths = [len(c) for _t, c in m.asked]
        self.assertEqual(max(lengths), prose.MOST)
        cuts = [i for i in range(1, 40) if lengths[i] < lengths[i - 1]]
        self.assertEqual({lengths[i] for i in cuts}, {prose.KEPT})
        self.assertLessEqual(len(cuts), 3)

    def test_it_never_outgrows_the_models_memory(self):
        for text in ("word " * 120, "語" * 250, "က" * 250):
            m = Model({text: "x " * 200})
            p = prose.Prose(m, room=1200)
            for _i in range(9):
                p.translate(text)
                self.assertLessEqual(prose.tokens("".join(a + b for a, b in p.history)), 1200)

    def test_another_file_starts_new(self):
        m = Model()
        p = prose.Prose(m)
        p.translate("One two.")
        p.start()
        p.translate("Three four.")
        self.assertEqual(m.asked[1][1], [])


class Checked(unittest.TestCase):
    def test_what_counts_as_a_fault(self):
        long = "He walked down to the harbour, and the boats lay still in the grey morning light, waiting."
        for tr, why in ((None, "missing"), ("", "missing"), ("la la la la la la la la la la la la", "repeats"), ("Он ушёл.", "short"),
                        ("Он шёл и шёл и шёл, и шёл и шёл, и шёл и шёл, и шёл и шёл, и шёл и шёл, и шёл и шёл.", "repeats")):
            self.assertEqual(prose.fault(long, tr), why, tr)
        self.assertIsNone(prose.fault(long, "Он спустился к гавани; лодки неподвижно лежали в сером утреннем свете и ждали."))
        self.assertIsNone(prose.fault("いいえ、いいえ、いいえ、いいえ！", "No, no, no, no!"))        # (the original repeats)
        self.assertIsNone(prose.fault("吾輩は猫である。名前はまだ無い。", "I am a cat. As yet I have no name."))
        self.assertEqual(prose.fault("The house was built in 1874 by his uncle.", "Дом построил его дядя."), "number")
        for text, tr in (("その家は１８７４年に建てられた。", "The house was built in 1874."), ("Он заплатил 12 500 рублей.", "He paid 12,500 roubles."),
                         ("بني البيت عام ١٨٧٤.", "The house was built in 1874."), ("それは12,500円だった。", "It was 12.500 yen."),
                         ("1万2500円を払った。", "He paid 12,500 yen.")):
            self.assertIsNone(prose.fault(text, tr), text)
        self.assertIsNone(prose.fault("彼は12人の兄がいた。", "He had twelve older brothers."))

    def test_a_bad_answer_is_asked_again_without_the_history(self):
        m = Model({"Good morning to you all.": ["la la la la la la la la la la", "Guten Morgen."]})
        p = prose.Prose(m)
        p.translate("One two.")
        self.assertEqual(p.translate("Good morning to you all."), "Guten Morgen.")
        self.assertEqual([c for _t, c in m.asked[1:]], [["One two."], []])

    def test_then_sentence_by_sentence(self):
        text = "The first one is here. The second one is there."
        m = Model({text: None, "The first one is here.": "A.", "The second one is there.": "B."})
        self.assertEqual(prose.Prose(m).translate(text), "A. B.")

    def test_the_translation_of_the_piece_before_is_no_answer(self):
        m = Model({"One two three four.": "Eins zwei drei vier.", "Five six seven eight.": ["Eins zwei drei vier.", "Fünf sechs."]})
        p = prose.Prose(m)
        p.translate("One two three four.")
        self.assertEqual(p.translate("Five six seven eight."), "Fünf sechs.")

    def test_a_doubtful_answer_is_better_than_none_but_teaches_nothing(self):
        m = Model({"It was in 1874.": "Es war einmal."})
        p = prose.Prose(m)
        self.assertEqual(p.translate("It was in 1874."), "Es war einmal.")
        self.assertEqual(p.history, [])
        self.assertIsNone(prose.Prose(Model({"Hm.": None})).translate("Hm."))


class Capitals(unittest.TestCase):
    def test_a_heading_in_capitals_is_sent_as_it_is_usually_written(self):
        for text, want in (("THE HOUSE BY THE RIVER", "The house by the river"), ("PART II: THE STORM", "Part II: The storm"),
                           ("«ГЛАВА ПЕРВАЯ»", "«Глава первая»"), ("NASA", None), ("He read THE TIMES.", None), ("第一章", None),
                           ("彼は昨日NASAに行きました。", None), ("그는 FBI와 NASA의 USA 본부에 갔다.", None)):
            self.assertEqual(prose.quieter(text), want)
        self.assertEqual((prose.louder("Das Haus", "de"), prose.louder("Bir şehir", "tr")), ("DAS HAUS", "BİR ŞEHİR"))


class Trouble(unittest.TestCase):
    three = "The first one is here. The second one is there. The third one is gone."

    def test_a_sentence_without_an_answer_costs_only_itself(self):
        m = Model({self.three: None, "The first one is here.": "A.", "The second one is there.": None, "The third one is gone.": "C."})
        p = prose.Prose(m)
        self.assertEqual(p.translate(self.three), "A. The second one is there. C.")
        self.assertTrue(p.partial)
        self.assertEqual(p.history, [])

    def test_stopped_it_asks_nothing_more_and_gives_no_doubtful_answer(self):
        stopped = []

        def ask(text, history):
            asked.append(text)
            stopped.append(1)
            return "la la la la la la la la la la la la"
        for before in ([], [("One two.", "Eins zwei.")]):
            asked = []
            stopped.clear()
            p = prose.Prose(ask, halt=lambda: bool(stopped))
            p.history = list(before)
            self.assertIsNone(p.translate(self.three))
            self.assertEqual(asked, [self.three])

    def test_a_doubtful_answer_from_an_earlier_day_does_not_go_along(self):
        p = prose.Prose(Model())
        p.known(self.three, "la la la la la la la la la la la la")
        self.assertEqual(p.history, [])

    def test_a_later_failure_loses_nothing_that_was_there(self):
        bad = "la la la la la la la la la la la la"
        gone = RuntimeError("timeout")
        m = Model({self.three: [bad, gone], "The first one is here.": gone})
        p = prose.Prose(m)
        p.translate("One two.")
        self.assertEqual(p.translate(self.three), bad)
        m = Model({self.three: None, "The first one is here.": "A.", "The second one is there.": gone, "The third one is gone.": "C."})
        self.assertEqual(prose.Prose(m).translate(self.three), "A. The second one is there. C.")
        with self.assertRaises(RuntimeError):
            prose.Prose(Model({self.three: None, **{t: gone for t in books.pieces(self.three, 1)}})).translate(self.three)

    def test_a_request_that_fails_with_the_history_is_tried_without(self):
        m = Model({"Three four.": [RuntimeError("too long"), "Drei vier."]})
        p = prose.Prose(m)
        p.translate("One two.")
        self.assertEqual(p.translate("Three four."), "Drei vier.")


class Files(unittest.TestCase):
    """The way from a file to the model and back, with the real Translator and a model that is played."""

    def setUp(self):
        self.asked = []

        self.fails = lambda text: False

        def one(text, lang, model, stop=None, names="", on_partial=None, context=()):
            self.asked.append((text, model, [a for a, _b in context]))
            if self.fails(text):
                raise RuntimeError("HTTP 400")
            return "Said: " + "".join(chr(97 + ord(c) % 26) for c in text) + "."
        for patch in (mock.patch("textflow.translate_one", one), mock.patch("models.Model.installed", lambda self, wait=False: self.name in here)):
            patch.start()
            self.addCleanup(patch.stop)
        here = self.here = {"plamo-3-translate-0.8b"}
        old = {k: cfgmod.get(k) for k in ("translator.kind", "translator.sources", "translator.language", "books.translator")}
        self.addCleanup(cfgmod.set_many, old)
        cfgmod.set_many({"translator.kind": "mt", "translator.sources": "ja", "translator.language": "English", "books.translator": "natural"})
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def book(self, name, text):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        many, end = books.translator()
        self.addCleanup(end)
        return books.translate(path, lang="en", many=many, progress=lambda t: None)

    def test_a_book_goes_to_the_language_model_with_what_came_before(self):
        r = self.book("a.txt", "朝になった。\n雨が降っていた。\n彼は出かけた。")
        self.assertEqual(r["missing"], 0)
        self.assertEqual([(m, len(c)) for _t, m, c in self.asked], [("plamo-3-translate-0.8b", n) for n in range(3)])

    def test_going_on_after_a_stop_uses_what_was_saved(self):
        self.book("b.txt", "昼になった。\n風が吹いていた。")
        self.asked.clear()
        self.book("c.txt", "昼になった。\n風が吹いていた。\n彼女は待っていた。")
        self.assertEqual([(t, len(c)) for t, _m, c in self.asked], [("彼女は待っていた。", 2)])

    def test_a_line_that_begins_like_the_one_before_is_saved_as_well(self):
        self.book("d.txt", "夜が来た\n夜が来たのだった。")
        self.asked.clear()
        self.book("e.txt", "夜が来た\n夜が来たのだった。")
        self.assertEqual(self.asked, [])

    def test_bigger_pieces_only_for_a_language_model(self):
        text = "長い文がここにあるのだった。" * 40
        self.book("f.txt", text)
        self.assertTrue(all(160 < len(t) <= prose.PIECE[0] for t, _m, _c in self.asked[:-1]), [len(t) for t, _m, _c in self.asked])
        cfgmod.set("books.translator", "same")
        many, end = books.translator()
        self.addCleanup(end)
        lines = books.Lines(many, lambda t: True)
        lines(text)
        self.assertTrue(all(len(p) <= 160 for p in lines.need))

    def test_a_heading_comes_back_in_capitals(self):
        cfgmod.set("translator.sources", "ru")
        with open(self.book("m.txt", "ГЛАВА ПЕРВАЯ\nОн ушёл домой.")["out"], encoding="utf-8") as f:
            self.assertEqual([x.isupper() for x in f.read().split("\n")], [True, False])
        self.assertEqual(self.asked[0][0], "Глава первая")

    def test_one_failed_request_costs_one_piece(self):
        self.fails = lambda t: "雨" in t
        r = self.book("g.txt", "朝だった。\n雨だった。\n夜だった。")
        self.assertEqual(r["missing"], 1)
        with open(r["out"], encoding="utf-8") as f:
            self.assertEqual([("雨だった" in x) for x in f.read().split("\n")], [False, True, False])

    def test_a_model_that_is_gone_says_why(self):
        self.fails = lambda t: True
        for name, text in (("h.txt", "春だった。"), ("i.txt", "\n".join("%s月だった。" % c for c in "一二三四五六七八"))):
            self.asked.clear()
            with self.assertRaisesRegex(RuntimeError, "HTTP 400"):
                self.book(name, text)
            self.assertLessEqual(len(self.asked), 3)

    def test_the_online_translator_helps_out_only_when_allowed(self):
        self.addCleanup(cfgmod.set, "translator.online_fallback", cfgmod.get("translator.online_fallback"))
        self.fails = lambda t: "雪" in t
        with mock.patch("online.translate", lambda text, dst=None: "Snow fell.") as _o:
            cfgmod.set("translator.online_fallback", False)
            self.assertEqual(self.book("j.txt", "秋だった。\n雪だった。")["missing"], 1)
            cfgmod.set("translator.online_fallback", True)
            self.assertEqual(self.book("k.txt", "秋だった。\n雪だった。")["missing"], 0)

    def test_every_piece_is_saved_and_told_at_once(self):
        saved, told = [], []
        path = os.path.join(self.dir, "l.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("海だった。\n山だった。\n川だった。")
        with mock.patch("textflow.Translator.save", lambda s: saved.append(len(self.asked))):
            many, end = books.translator()
            books.translate(path, lang="en", many=many, progress=told.append)
            end()
        self.assertEqual(saved[:3], [1, 2, 3])
        self.assertEqual([t.split("]")[0] for t in told if t[0] == "["], ["[1/3", "[2/3", "[3/3"])

    def test_a_model_for_two_languages_gets_no_others(self):
        self.here.clear()
        self.here.add("lfm2-350m-enjp")
        self.addCleanup(cfgmod.set, "translator.llm_model", cfgmod.get("translator.llm_model"))
        cfgmod.set_many({"translator.llm_model": "lfm2-350m-enjp", "translator.sources": "ru"})
        self.assertFalse(hwcheck.book_model()[1])
        cfgmod.set("translator.sources", "ja")
        self.assertEqual(hwcheck.book_model(), ("lfm2-350m-enjp", True))

    def test_who_translates(self):
        self.assertEqual(books.model_for(), ("llm", "plamo-3-translate-0.8b"))
        self.assertEqual(books.model_for("mt")[0], "mt")                       # (asked for on the command line)
        cfgmod.set("books.translator", "same")
        self.assertEqual(books.model_for()[0], "mt")
        cfgmod.set("books.translator", "natural")
        cfgmod.set("translator.sources", "zh")
        self.here.add("gemma-4-e2b")
        self.assertEqual(books.model_for(), ("llm", "plamo-3-translate-0.8b"))
        self.here.remove("gemma-4-e2b")
        cfgmod.set("translator.sources", "pt")                                 # PLaMo does not know Portuguese
        self.assertEqual(books.model_for()[0], "mt")
        self.here.add("gemma-4-e2b")
        self.assertEqual(books.model_for(), ("llm", "gemma-4-e2b"))
        self.here.clear()
        self.assertEqual(books.model_for()[0], "mt")
        self.assertEqual(hwcheck.book_model(), ("gemma-4-e2b", False))


if __name__ == "__main__":
    unittest.main()
