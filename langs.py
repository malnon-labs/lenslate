"""Languages lenslate translates from (sources) and into (targets), and per-line language detection.

Any of them into any other (2026-12-23; before: into English, Spanish, Portuguese and Chinese only).
A line's language is recognised from its script: kana -> Japanese; Chinese characters without kana -> Chinese;
Hangul -> Korean; Cyrillic -> Russian; Latin letters -> English, or Spanish / Portuguese when that is the language
chosen (the letters are the same, so those two are never told apart from English line by line: see source_of).
Korean, Russian, Spanish and Portuguese are chosen alone, never part of Auto: the first two need a reader model of
their own (the main reader has no Hangul or Cyrillic; English on the same screen is still read), the other two the
reader for Latin letters with accents. Lone words go wrong in the small processor translators, so the seed packs
carry the menus.
"""
import re
import time

SOURCES = {"ja": "Japanese", "zh": "Chinese", "en": "English"}          # "Auto": read by the main reader
OWN_READER = {"ko": "Korean", "ru": "Russian", "uk": "Ukrainian"}                           # chosen alone: their own reader model
LATIN_ALONE = {"es": "Spanish", "pt": "Portuguese (Brazil)", "cs": "Czech", "da": "Danish", "de": "German", "fr": "French",
               "hu": "Hungarian", "id": "Indonesian", "is": "Icelandic", "it": "Italian", "lv": "Latvian",
               "pl": "Polish", "ro": "Romanian", "sv": "Swedish", "tr": "Turkish"}             # chosen alone: Latin letters, like English
ALONE = dict(OWN_READER, **LATIN_ALONE)
ALL_SOURCES = dict(SOURCES, **ALONE)
# (Vietnamese is not here: the reader loses most of its accents, 81% of the letters right, the others 94% and more)
EXPERIMENTAL_SOURCES = {"uk"} | set(LATIN_ALONE) - {"es", "pt"}
READER_OF = {"ko": "korean", "ru": "eslav", "uk": "eslav", **{c: "latin" for c in LATIN_ALONE}}   # PaddleOCR reader family per language
TARGETS = {"en": "English", "es": "Spanish", "pt": "Portuguese (Brazil)", "zh": "Chinese (Simplified)",
           "ja": "Japanese", "ko": "Korean", "ru": "Russian"}
# Experimental (2026-12-26): the other languages of PLaMo 3 Translate's model card, by its own codes, and those quickmt adds.
# No ready-made menu words; each one tried on a few lines, none read by a speaker.
EXPERIMENTAL = {
    "ar": "Arabic", "hy": "Armenian", "az": "Azerbaijani", "eu": "Basque", "be": "Belarusian", "bn": "Bengali",
    "bg": "Bulgarian", "my": "Burmese", "ca": "Catalan", "ceb": "Cebuano", "zh-hant": "Chinese (Traditional)",
    "hr": "Croatian", "cs": "Czech", "da": "Danish", "nl": "Dutch", "et": "Estonian", "fr": "French",
    "ka": "Georgian", "de": "German", "el": "Greek", "gu": "Gujarati", "he": "Hebrew", "hi": "Hindi",
    "hu": "Hungarian", "is": "Icelandic", "id": "Indonesian", "it": "Italian", "jv": "Javanese", "kk": "Kazakh",
    "km": "Khmer", "lv": "Latvian", "lt": "Lithuanian", "ms": "Malay", "ml": "Malayalam", "mr": "Marathi",
    "ne": "Nepali", "fa": "Persian", "pl": "Polish", "pa": "Punjabi", "ro": "Romanian", "sr": "Serbian",
    "si": "Sinhala", "sk": "Slovak", "sl": "Slovenian", "sw": "Swahili", "sv": "Swedish", "tl": "Tagalog",
    "ta": "Tamil", "te": "Telugu", "th": "Thai", "tr": "Turkish", "uk": "Ukrainian", "ur": "Urdu", "uz": "Uzbek",
    "vi": "Vietnamese",
}
# Those with a processor translator. quickmt also has Hindi and Bengali (its models leave vowel signs out) and Urdu
# (2 of 11 lines were nonsense), tried 2026-12-26: a language model does these three.
QUICKMT_INTO = {"ar", "cs", "da", "de", "el", "fa", "fr", "he", "hu", "id",
                "is", "it", "lv", "pl", "ro", "sv", "th", "tr", "uk", "vi"}
NOT_PLAMO = {"pt", "cs", "da", "el", "is", "ro", "sv", "tr", "uk"}      # not on PLaMo 3 Translate's list
ALL_TARGETS = dict(TARGETS, **EXPERIMENTAL)
RIGHT_TO_LEFT = {"ar", "fa", "he", "ur"}
TARGET_CODES = {v.lower(): k for k, v in ALL_TARGETS.items()}
TARGET_CODES.update({"portuguese": "pt", "brazilian portuguese": "pt", "chinese": "zh", "simplified chinese": "zh"})

KANA = re.compile(r"[぀-ヿｦ-ﾟ]")
HAN = re.compile(r"[㐀-䶿一-鿿豈-﫿]")
HANGUL = re.compile(r"[가-힯ᄀ-ᇿ]")
CYRILLIC = re.compile(r"[Ѐ-ӿ]")
LATIN = re.compile(r"[A-Za-zÀ-ɏ]")
CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿豈-﫿ｦ-ﾟ가-힯]")


def detect(text):
    """'ja', 'zh', 'ko', 'ru', 'en' or None (numbers/symbols only)."""
    if KANA.search(text):
        return "ja"
    if HANGUL.search(text):
        return "ko"
    if HAN.search(text):
        return "zh"
    if CYRILLIC.search(text):
        return "ru"
    if len(LATIN.findall(text)) >= 2:
        return "en"
    return None


# Kanji-only text (戦闘, 休憩, 山札) is written the same in Japanese and Chinese, so it cannot be told apart on its
# own. Context decides: when Chinese is not translated it is Japanese; when both are, it is Japanese if Japanese
# (kana) was seen on screen recently. Without this, every kanji-only menu word of a Japanese game counted as
# Chinese and was skipped when only Japanese was enabled.
KANA_SEEN_FOR = 120.0    # seconds a sighting of kana keeps the screen "Japanese"
_last_kana = [0.0]


def note(text):
    """Remember that Japanese (kana) is on screen; call for every line read."""
    if KANA.search(text):
        _last_kana[0] = time.time()


# Clear signs of Chinese in kanji-only text: Chinese grammar words and pronouns Japanese does not use
ZH_MARKERS = re.compile("[吗呢们這这您吧么麼嗎們说說沒还让讓给給啊呀哪]|没[有人什事关能想]|還[有是沒没能在]")   # (沈没 and 帰還 are Japanese)


def chinese_only_chars(text):
    """Simplified Chinese characters (设, 读, 这, 离 ...) are not in Japanese's character set (Shift-JIS)."""
    for ch in HAN.findall(text):
        try:
            ch.encode("cp932")
        except UnicodeEncodeError:
            return True
    return False


def simplified_only(ch):
    """Is this character written like this in Simplified Chinese only? In mainland China's character set (GB2312) and not
    in Taiwan's (Big5): 设, 语, 们. One that both have (后, 里) says nothing."""
    try:
        ch.encode("gb2312")
    except UnicodeEncodeError:
        return False
    try:
        ch.encode("big5")
    except UnicodeEncodeError:
        return True
    return False


def source_of(text, enabled):
    """The source language of a line. Kanji-only text: Chinese if it shows Chinese-only characters or grammar
    words, or is a long sentence; otherwise (short words like 戦闘, 休憩) the context above decides."""
    lang = detect(text)
    if lang == "en":
        return next((c for c in LATIN_ALONE if c in enabled), lang)
    if lang == "ru" and "uk" in enabled:
        return "uk"          # (chosen alone, like Russian: the letters do not tell every line apart)
    if lang != "zh" or "ja" not in enabled:
        return lang
    if "zh" not in enabled:
        # only Japanese is turned on: kanji-only text is Japanese, whatever it looks like. (Seen in Risk of Rain 2
        # with "Translate from: Japanese": the rows 說明： - a 説 read as its old form - and 配送予定日：2058年5月4日
        # were taken for Chinese and got no card at all.)
        return "ja"
    if chinese_only_chars(text) or ZH_MARKERS.search(text):
        return "zh"
    if time.time() - _last_kana[0] < KANA_SEEN_FOR:
        return "ja"          # kana on this screen: a long kanji-only row (a date, a form entry) belongs to it too
    return "zh"


def processor_knows(target):
    """Can the processor translators write this language?"""
    return target in TARGETS or target in QUICKMT_INTO


def plamo_knows(*codes):
    return not NOT_PLAMO & set(codes)


def target_code(language):
    return TARGET_CODES.get(language.strip().lower(), "en")


def sources(setting):
    """'ja,zh,en' -> {'ja','zh','en'} (unknown codes dropped)."""
    return {s.strip().lower() for s in setting.split(",") if s.strip().lower() in ALL_SOURCES}


def together(codes):
    """Can these languages be read at the same time? Japanese, Chinese and English in any mix; Korean or Russian
    alone or with English; Spanish and Portuguese alone."""
    codes = set(codes)
    alone = codes & set(ALONE)
    if not codes or not codes <= set(ALL_SOURCES) or len(alone) > 1:
        return False
    return not alone or codes == alone or (alone <= set(OWN_READER) and codes - alone == {"en"})


def reader_script(setting):
    """Which reader the OCR helper loads for a "Translate from" setting: "korean" / "eslav" / "latin" when a language
    that needs it is chosen (they also read English), otherwise "cjk" (Japanese, Chinese, English)."""
    enabled = sources(setting)
    return next((READER_OF[c] for c in READER_OF if c in enabled), "cjk")


def wants(text, enabled, target):
    """Should this line be translated? Its language must be an enabled source and not the target."""
    note(text)
    lang = source_of(text, enabled)
    if lang is None or lang not in enabled or lang == target:
        return False
    if lang == "en" and target != "en":
        # a Latin line in a Spanish/Portuguese game is not English: skip lines with clear Spanish/Portuguese marks
        if re.search(r"[ñáéíóúãõçâêôà¿¡]", text, re.I):
            return False
    return True


_ARABIC, _DEVANAGARI = re.compile("[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]"), re.compile("[\u0900-\u097f]")
OWN_SCRIPT = {"ja": re.compile("[\u3040-\u30ff\uff66-\uff9f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]"), "zh": HAN, "ko": HANGUL, "ru": CYRILLIC,
              # (Serbian is written in both alphabets, so it is not here)
              "zh-hant": HAN, "be": CYRILLIC, "bg": CYRILLIC, "kk": CYRILLIC, "uk": CYRILLIC, "ar": _ARABIC, "fa": _ARABIC, "ur": _ARABIC,
              "hi": _DEVANAGARI, "mr": _DEVANAGARI, "ne": _DEVANAGARI}
OWN_SCRIPT.update({code: re.compile("[%s]" % span) for code, span in {
    "el": "\u0370-\u03ff\u1f00-\u1fff", "he": "\u0590-\u05ff", "hy": "\u0530-\u058f", "bn": "\u0980-\u09ff", "pa": "\u0a00-\u0a7f", "gu": "\u0a80-\u0aff",
    "ta": "\u0b80-\u0bff", "te": "\u0c00-\u0c7f", "ml": "\u0d00-\u0d7f", "si": "\u0d80-\u0dff", "th": "\u0e00-\u0e7f",
    "my": "\u1000-\u109f", "ka": "\u10a0-\u10ff", "km": "\u1780-\u17ff"}.items()})
SAME_SCRIPT = {("zh", "zh-hant")} | {(a, b) for a in ("ru", "uk") for b in ("ru", "uk", "be", "bg", "kk", "sr") if a != b}   # the letters tell nothing here


_LATIN_WORD = re.compile("[A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f\u1e00-\u1eff]+")
NEAR = ({"es", "pt", "ca"}, {"cs", "sk"}, {"id", "ms"}, {"da", "sv"})      # they write many short lines the same


def source_left(text, tr, lang, target="en"):
    """Share of the translation still in the source language's script (0..1): a sign the model did not translate."""
    letters = [c for c in tr if c.isalpha()]
    count = max(1, len(letters))
    same = tr.strip().lower() == text.strip().lower()
    script, latin = OWN_SCRIPT.get(target), lang == "en" or lang in LATIN_ALONE
    if script is not None and not same and tr.strip() and re.fullmatch(r"[\W\d_]*(?:[A-Z]{1,4}[\W\d_]*)?", tr):
        return 0.0       # a number, or a short term every language writes like this (확인 -> OK, 体力 -> HP)
    if target == "ja" and not KANA.search(tr) and chinese_only_chars(tr):
        return 1.0       # Chinese instead of Japanese (Settings -> 设置). With kana it is a sentence with a rare 頰 or a name
    if target == "zh-hant":              # Simplified instead; a line that was Traditional already may stay as it is
        left = sum(1 for c in HAN.findall(tr) if simplified_only(c))
        if left and (same or left / count >= 0.2):
            return 1.0
    if (lang, target) in SAME_SCRIPT and (script is None or script.search(tr)):
        # short lines may rightly stay the same (Меню); a longer one that did was not translated
        return 1.0 if lang != "zh" and same and len(letters) > 20 else 0.0
    if script is not None:
        if not script.search(tr) and (not latin or re.search(r"\b[a-z]{3,}", text)):
            return 1.0   # nothing in the target's script (a model answered in English) - a lone name may stay
        if latin:
            if not script.search(tr) and same and re.search(r"[a-z]", text):
                return 1.0   # the English came back unchanged ("Inventory" -> "Inventory"): not translated
            # Latin left over counts, except short game terms kept as they are (HP, MP, EXP, OK) and names written
            # the same in the original
            keep = {w for w in _LATIN_WORD.findall(text) if (w.isupper() and len(w) <= 4) or w[:1].isupper()}
            return sum(len(w) for w in _LATIN_WORD.findall(tr) if w not in keep) / count
        if lang == "ja" and target in ("zh", "zh-hant"):       # Chinese characters are both languages': only kana left over counts
            return sum(1 for c in letters if KANA.match(c)) / count
        if (lang, target) == ("zh", "ja"):       # (戦闘 may stay as it is; a sentence, or a character Japanese lacks, not)
            left = len(HAN.findall(tr)) > 4 and not KANA.search(tr) and (same or bool(ZH_MARKERS.search(tr)))
            return 1.0 if left else 0.0
    if lang in OWN_SCRIPT:
        return sum(1 for c in letters if OWN_SCRIPT[lang].match(c)) / count
    if latin:   # Latin -> Latin: unchanged text means not translated
        # except a single word, which may rightly stay the same in Spanish/Portuguese (Menu, Hotel, Normal, a name):
        # before, these were rejected and asked again on every refresh. Two words ("Load Game") are not let through.
        if any({lang, target} <= near for near in NEAR) and len(text.split()) <= 3:
            return 0.0       # they write many short lines the same (Modo normal, Barra de vida)
        return 1.0 if same and len(text) > 3 and len(text.split()) > 1 else 0.0
    return 0.0


def client_regex(enabled):
    """JavaScript/Python character class for hooks: the scripts that can hold text to translate."""
    parts = []
    if "ja" in enabled or "zh" in enabled:
        parts.append("\\u3040-\\u30ff\\u3400-\\u9fff")
    if "ko" in enabled:
        parts.append("\\uac00-\\ud7af")
    if enabled & {"ru", "uk"}:
        parts.append("\\u0400-\\u04ff")
    if "en" in enabled or enabled & set(LATIN_ALONE):
        parts.append("A-Za-z")
    if enabled & set(LATIN_ALONE):
        parts.append("\\u00c0-\\u024f\\u1e00-\\u1eff")
    return "[" + "".join(parts) + "]" if parts else "[\\u3040-\\u30ff\\u3400-\\u9fff]"


# Latin letters that look like Cyrillic ones. The Cyrillic reader mixes them up inside Russian words ("ЖypHал",
# "НOВИНКА": seen in Risk of Rain 2, 2026-11-12), and a word spelled in two alphabets is translated as nonsense.
_LOOKALIKE = str.maketrans("ABCEHKMOPTXaceopxy", "АВСЕНКМОРТХасеорху")
_CYR = re.compile(r"[Ѐ-ӿ]")
_LAT = re.compile(r"[A-Za-z]")
_WORD = re.compile(r"[^\W\d_]+")


# Kanji that look like katakana. Between two katakana letters they are a misread ("ブ口グ" -> ブログ); so is a
# two-letter word of one katakana and one of them ("モ力" -> モカ, Risk of Rain 2's "Mocha" came out as "Mo-ryoku").
# At the end of a longer katakana word the kanji can be real (コミュ力), so that is left alone.
_KATA_LIKE = {"力": "カ", "口": "ロ", "工": "エ", "二": "ニ", "夕": "タ", "卜": "ト", "八": "ハ", "一": "ー"}
_KATA = re.compile(r"[\u30A1-\u30FA\u30FC]")
_KATA_MID = re.compile(r"(?<=[\u30A1-\u30FA\u30FC])[力口工二夕卜八一](?=[\u30A1-\u30FA\u30FC])")
# ... and the long-vowel mark ー read as a hyphen (セ-ブ -> セーブ, "Seb" instead of "Save"). Not after another ー, a
# ン or a ッ: no ー follows those, there it separates two words (オン-オフ)
_KATA_HYPHEN = re.compile(r"(?<=[\u30A1-\u30C2\u30C4-\u30F2\u30F4-\u30FA])[-－](?=[\u30A1-\u30FA])")
_KATA_PAIR = re.compile(r"^(?:[\u30A1-\u30FA][力口工二夕卜八]|[力口工二夕卜八][\u30A1-\u30FA])$")


_CYR_BANG = re.compile(r"(?<=[А-ЯЁ]{3})[ІIl](?![\w])")

# The long-vowel mark ー read for the kanji 一 ("one"): ー only ever follows a kana (or a Latin letter, "ゲームー"),
# so one that opens a line or follows a kanji or punctuation, and is followed by a kanji, is 一 (ー緒 -> 一緒,
# ー人 -> 一人, 第ー章 -> 第一章). Seen 2026-11-18 in a Japanese RPG and in Sintel's subtitles: PLaMo invented
# names for them ("Oho", "Huntero"). A full-width minus read in that spot is the same misread; the dashes ― and ‐
# only between two kanji (a line opening with "―私は" is a novel's dialogue dash, and "――" stays a pause).
_HAN_CLS = "\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF"
_ICHI = re.compile(r"(?<![\u3041-\u309F\u30A1-\u30FA\u30FC\uFF66-\uFF9FA-Za-z0-9ー－―‐])[ー－](?=[%s])" % _HAN_CLS)
_ICHI_DASH = re.compile(r"(?<=[%s])[―‐](?=[%s])" % (_HAN_CLS, _HAN_CLS))


def fix_lookalikes(text, ukrainian=False):
    """Repairs of letters read as their look-alikes from another script. Russian: words that mix Cyrillic and
    Latin letters get their Latin look-alikes turned into Cyrillic - only when every Latin letter of the word is
    such a look-alike (so "USB-кабель" or "Wi-Fi" next to Russian text is not touched). Japanese: see _KATA_LIKE."""
    if HAN.search(text):
        text = _ICHI_DASH.sub("一", _ICHI.sub("一", text))
    if _KATA.search(text):
        text = _KATA_HYPHEN.sub("ー", text)
        text = _KATA_MID.sub(lambda m: _KATA_LIKE[m.group(0)], text)
        if _KATA_PAIR.match(text.strip()):
            text = "".join(_KATA_LIKE.get(c, c) for c in text)
    if _CYR.search(text):
        # "І" (not a Russian letter) or a Latin I / l after a Russian word in capitals is its exclamation mark
        if not ukrainian:         # (there і is a letter: КЛЮЧІ)
            text = _CYR_BANG.sub("!", text)
    if not _CYR.search(text) or not _LAT.search(text):
        return text

    def one(m):
        w = m.group(0)
        if not _CYR.search(w) or not _LAT.search(w):
            return w
        fixed = (w.replace("I", "І").replace("i", "і") if ukrainian else w).translate(_LOOKALIKE)
        return fixed if not _LAT.search(fixed) else w
    return _WORD.sub(one, text)
