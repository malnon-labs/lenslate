"""Pronunciation for learners, with no dictionary: Hepburn romaji for kana and Revised Romanization for Korean.

    lenslate romanize "ニューゲーム"      ->  nyuugeemu        (also: lenslate romanize 설정 -> seoljeong)

Kanji get readings when the Japanese dictionary (JMdict, `lenslate dict install ja`) is installed; without it they are
left as they are, and a line that mixes kanji and kana still shows its kana readings (okurigana, particles).
"""
import re
import sys

_BASE = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o", "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so", "た": "ta", "ち": "chi", "つ": "tsu", "て": "te",
    "と": "to", "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no", "は": "ha", "ひ": "hi", "ふ": "fu",
    "へ": "he", "ほ": "ho", "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo", "や": "ya", "ゆ": "yu",
    "よ": "yo", "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro", "わ": "wa", "ゐ": "i", "ゑ": "e",
    "を": "o", "ん": "n", "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go", "ざ": "za", "じ": "ji",
    "ず": "zu", "ぜ": "ze", "ぞ": "zo", "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do", "ば": "ba",
    "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo", "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ゔ": "vu", "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o",
}
_COMBO = {"ゃ": "ya", "ゅ": "yu", "ょ": "yo"}
_PALATAL = {"き": "ky", "ぎ": "gy", "し": "sh", "じ": "j", "ち": "ch", "ぢ": "j", "に": "ny", "ひ": "hy", "び": "by",
            "ぴ": "py", "み": "my", "り": "ry"}
# small vowels after a katakana syllable: ファ -> fa, ティ -> ti, ウィ -> wi, チェ -> che
_SMALL_V = {"ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o"}


def _kata_to_hira(text):
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text)


# greetings whose last は is read wa (the only particle-like case a dictionary-free reader can get right)
_GREETINGS = {"こんにちは": "konnichiwa", "こんばんは": "konbanwa"}


def romanize_kana(text):
    # the small ヶ of counting (3ヶ月) is read ka
    t = _kata_to_hira(text.replace("を", "\1").replace("ヶ", "か"))   # \1 = hiragana を (katakana ヲ is a plain syllable)
    for k, v in _GREETINGS.items():
        t = t.replace(k, "\0" + v + "\0")
    out, i, geminate = [], 0, False
    while i < len(t):
        c = t[i]
        nxt = t[i + 1] if i + 1 < len(t) else ""
        if c == "\0":
            j = t.index("\0", i + 1)
            out.append(t[i + 1:j])
            i = j + 1
            continue
        if c == "っ":
            geminate = True
            i += 1
            continue
        if c == "ー":   # long vowel: repeat the last vowel
            if out and out[-1][-1:] in "aiueo":
                out.append(out[-1][-1])
            elif not out:
                out.append(c)
            i += 1
            continue
        if c in _PALATAL and nxt in _COMBO:
            r = _PALATAL[c] + _COMBO[nxt][1:]   # きゃ -> kya, しゃ -> sha (the y is already in "sh")
            if c in "しじちぢ":
                r = _PALATAL[c] + _COMBO[nxt][1:]
            i += 2
        elif c in _BASE and nxt in _SMALL_V and c in "ゔふうてでつ":
            base = {"ゔ": "v", "ふ": "f", "う": "w", "て": "t", "で": "d", "つ": "ts"}.get(c, _BASE[c][:-1])
            r = base + _SMALL_V[nxt]
            i += 2
        elif c in "しじち" and nxt in _SMALL_V:   # シェ -> she, ジェ -> je, チェ -> che
            r = {"し": "sh", "じ": "j", "ち": "ch"}[c] + _SMALL_V[nxt]
            i += 2
        elif c == "\1":   # hiragana を is (almost) only ever the particle: a word of its own
            r = " o "
            i += 1
        elif c in _BASE:
            r = _BASE[c]
            i += 1
        else:
            out.append(c)
            geminate = False
            i += 1
            continue
        if geminate:
            r = ("t" if r.startswith("ch") else r[0]) + r
            geminate = False
        if c == "ん" and nxt and nxt in "あいうえおやゆよ":
            r = "n'"
        out.append(r)
    return re.sub(r" {2,}", " ", "".join(out)).strip()


# ---- Korean: Revised Romanization of the written syllables (no sound changes between syllables)
_L = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]
_V = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi", "yu", "eu",
      "ui", "i"]
_T = ["", "k", "kk", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l", "m", "p", "p", "t", "t", "ng",
      "t", "t", "k", "t", "p", "t"]


def romanize_hangul(text):
    out = []
    for c in text:
        n = ord(c) - 0xAC00
        if 0 <= n < 11172:
            out.append(_L[n // 588] + _V[(n % 588) // 28] + _T[n % 28])
        else:
            out.append(c)
    return "".join(out)


KANA = re.compile(r"[ぁ-ゖァ-ヺー]+")
HANGUL = re.compile(r"[가-힣]+")
# full-width punctuation next to Latin letters reads better as its Latin form (、 -> ", ")
_PUNCT = {"、": ", ", "。": ". ", "！": "! ", "？": "? ", "：": ": ", "；": "; ", "，": ", ", "　": " ", "・": " "}


def romanize(text):
    """The text with its kana and hangul runs written in Latin letters; everything else is left as it is."""
    def run(m):   # a space only where a letter touches the run (kanji, Latin), not before punctuation or a space
        a = m.string[m.start() - 1] if m.start() else " "
        b = m.string[m.end()] if m.end() < len(m.string) else " "
        return (" " if a.isalnum() else "") + romanize_kana(m.group(0)) + (" " if b.isalnum() else "")
    text = KANA.sub(run, text)
    text = HANGUL.sub(lambda m: romanize_hangul(m.group(0)), text)
    text = "".join(_PUNCT.get(c, c) for c in text)
    return re.sub(r" {2,}", " ", text).strip()


def pinyin_of(text):
    """Pinyin of a Chinese line when the CC-CEDICT download is installed (`lenslate dict install`), else ''."""
    import dictionary
    import langs
    if not langs.HAN.search(text) or langs.KANA.search(text):
        return ""
    d = dictionary.load()
    return dictionary.pinyin_line(text, d) if d else ""


def line_reading(text):
    """How a line is read, for the study copy: Japanese by JMdict when installed (kanji get readings), else the kana
    only; Korean romanized; Chinese in pinyin when CC-CEDICT is installed; '' when there is nothing to add."""
    import dictionary
    if KANA.search(text):
        d = dictionary.load_ja()
        return dictionary.reading_line_ja(text, d) if d else romanize(text)
    if HANGUL.search(text):
        return romanize(text)
    return pinyin_of(text)


def has_reading(text):
    return bool(KANA.search(text) or HANGUL.search(text))


def japanese(text):
    """Kana, or kanji with nothing that says Chinese (戦闘): worth looking up in the Japanese dictionary."""
    import langs
    if KANA.search(text):
        return True
    return bool(langs.HAN.search(text) and not HANGUL.search(text) and not langs.chinese_only_chars(text)
                and not langs.ZH_MARKERS.search(text))


def cli(args):
    """`lenslate romanize`: kanji get their readings too when the Japanese dictionary is installed."""
    import dictionary
    import langs
    hinted = False
    for t in args:
        ja = japanese(t)
        d = dictionary.load_ja() if ja else None
        print(dictionary.reading_line_ja(t, d) if d else romanize(t))
        if ja and d is None and langs.HAN.search(t) and not hinted:
            hinted = True
            print("(kanji need the Japanese dictionary, an optional download: lenslate dict install ja)", file=sys.stderr)
    return 0 if args else 2
