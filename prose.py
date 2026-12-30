"""Long prose through a language model (docs/SPEC-prose.md). A book is translated piece by piece; on their own the pieces lose who
"he" is, change names from page to page and now and then come back broken. So the pieces before go along and each answer is
checked. The small translators (quickmt, Sugoi) take one sentence and none of this."""
import collections
import re
import unicodedata

PIECE = 250, 600        # letters of one request: Japanese and Chinese, other letters. Measured 2026-12-30: better than single sentences
MOST, KEPT = 16, 4      # pieces before that go along: up to MOST, then only the last KEPT. (Growing, not sliding: the model keeps what
#                         it has read as long as the beginning stays the same, so a long history costs hardly any time)


def tokens(text):
    """About how many tokens a model makes of it, rather too many."""
    n = 0.0
    for c in text:
        n += .35 if c < "\u0250" else .6 if c < "\u0590" else 1.1 if "\u3000" <= c <= "\u9fff" or "\uac00" <= c <= "\ud7a3" else 2.5
    return int(n) + 1


def _repeats(text):
    """How often the text says the same three words (or, without spaces, the same eight letters)."""
    words = re.findall(r"\w+", text.lower())
    if len(words) < 6 and len(text) > 40:
        runs = collections.Counter(text[i:i + 8] for i in range(len(text) - 7))
    else:
        runs = collections.Counter(zip(words, words[1:], words[2:]))
    return max(runs.values(), default=0)


def _weight(text):
    """How much is said, whatever the letters: a Japanese or Chinese one is about two of the others."""
    return sum(2 if "\u3000" <= c <= "\ud7a3" else 1 for c in text if not c.isspace())


def _numbers(text):
    """The numbers in it, however they are written: 12,500 and 12 500, full-width, Arabic or Thai digits."""
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    text = re.sub(r"(?<!\d)\d{1,3}(?:[,.\s]\d{3})+(?!\d)", lambda m: re.sub(r"\D", "", m[0]), text)
    return {int(d) for d in re.findall(r"\d+", text)}


def fault(text, tr):
    """What is wrong with a translation: "missing", "repeats", "short", "number", or None."""
    if not tr:
        return "missing"
    if _repeats(tr) >= max(4, 2 * _repeats(text)) and not re.search(r"(\w+)(?:\W+\1){2}", text) and not re.search(r"(.{2,8})\1\1", text):
        return "repeats"
    if _weight(text) >= 50 and _weight(tr) < .35 * _weight(text):
        return "short"
    # (small numbers are often written as words, big ones with a sign for thousand or million)
    if any(n > 100 for n in _numbers(text) - _numbers(tr)) and not re.search("[百千万亿億兆만천]", text + tr):
        return "number"
    return None


def quieter(text):
    """A heading in capitals as it is usually written, None for anything else. (The models leave capitals as they are or
    make words of them that do not exist: THE HOUSE BY THE RIVER -> ДОМ РОВНЫМ РЕКИ, 2026-12-30.)"""
    letters = [c for c in text if c.isalpha()]
    if not text.isupper() or len(letters) < 8 or any(c.lower() == c.upper() for c in letters):   # (NASA in a Japanese sentence)
        return None
    words = [w if re.fullmatch(r"[IVXLC]+\W*", w) else w.lower() for w in text.split(" ")]        # (PART II)
    text = " ".join(words)
    return re.sub(r"(^\W*|[.:!?]\s+)([^\W\d_])", lambda m: m[1] + m[2].upper(), text)


def louder(text, target):
    """The answer in capitals again."""
    return (text.replace("i", "İ") if target == "tr" else text).upper()


# ------------------------------------------------------------------------------------------------ pieces
class Prose:
    """translate(text) -> its translation or None. ask(text, history): one request to the model; halt(): was it stopped?"""

    def __init__(self, ask, room=1800, halt=lambda: False):
        self.ask, self.room, self.halt = ask, room, halt
        self.start()

    def start(self):
        """A new file."""
        self.history, self.asked_again, self.partial = [], 0, False

    def known(self, text, tr):
        """A piece that is translated (now, or on an earlier day). A doubtful one is no example for the next."""
        if self._fault(text, tr):
            return
        self.history.append((text, tr))
        if len(self.history) > MOST or self._size() > self.room:
            self.history = self.history[-KEPT:]
            while self.history and self._size() > self.room * .7:
                self.history.pop(0)

    def _size(self):
        return tokens("".join(a + b for a, b in self.history))

    def _fault(self, text, tr):
        if tr and any(b == tr and a != text for a, b in self.history[-2:]) and _weight(text) > 12:
            return "copied"
        return fault(text, tr)

    def translate(self, text):
        """self.partial afterwards: some of its sentences have no translation and stand there as they were. Stopped before a
        bad answer could be asked again: None, so that it is not saved."""
        import books
        self.partial, errors = False, []

        def again(text):
            """A failure here must not cost what is there already; twice in a row, it is not worth going on."""
            if len(errors) > 1:
                return None
            try:
                got = self.ask(text, [])
                errors.clear()
                return got
            except Exception as e:  # noqa: BLE001 - a timeout, the server's answer
                errors.append(e)
                return None
        try:
            tr = self.ask(text, list(self.history))
        except Exception:  # noqa: BLE001 - e.g. too long with all of the history
            if not self.history:
                raise
            tr = None
        wrong = self._fault(text, tr)
        if wrong:
            if self.halt():
                return None
            self.asked_again += 1
            if self.history:
                other = again(text)
                if other and (not tr or not fault(text, other)):
                    tr, wrong = other, fault(text, other)
        parts = books.pieces(text, 1) if wrong else []
        if len(parts) > 1:
            got = []
            for p in parts:
                if self.halt():
                    return None
                g = again(p)
                got.append(None if fault(p, g) else g)
            if all(got) or not tr and any(got):
                self.partial = not all(got)
                tr = ""
                for p, g in zip(parts, got):
                    tr = books.join(tr, g or p)
        if wrong and self.halt():
            return None
        if errors and not tr:
            raise errors[-1]
        if tr and not self.partial:
            self.known(text, tr)
        return tr or None
