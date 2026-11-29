"""`lenslate cache review`: find junk in a translation cache and offer to fix it.

    lenslate cache review [FILE] [--all]     list the suspicious entries (FILE: a translations-*.json; default: the
                                             cache of the current translator; --all: every cache in the cache folder)
    lenslate cache review --tidy             also rewrite entries that only need tidying (a web-page leftover is
                                             removed, a word said twice is cut), the way new translations are tidied
    lenslate cache review --delete           also delete the suspicious entries, so those lines are translated again
                                             the next time they are seen

What counts as suspicious: a translation that is still in the source script (not translated), an assistant's reply
or a rambling answer, web-page furniture ("Add to Cart", 公司简介), a word said again and again, an empty answer, a
lone stray character as the original. Lines corrected by hand (Fix translations) are never listed or touched.
Without --tidy / --delete nothing is changed.
"""
import glob
import os
import re
import sys

import config as cfgmod
import langs
import textflow as tf

_LONE = re.compile(r"^[\W_]{1,3}$|^[A-Za-z0-9]$")   # punctuation only, or a single Latin letter / digit


def target_of(path):
    """The target language code a cache file belongs to (translations-<language name>-...)."""
    m = re.match(r"translations-([a-z]+(?:-[a-z]+)*?)(?:-(?:mt|sugoi|online|[a-z0-9_.]+))?\.json$", os.path.basename(path))
    name = (m.group(1) if m else "english").replace("-", " ")
    for full, code in langs.TARGET_CODES.items():
        if re.sub(r"[^a-z]+", " ", full).strip().startswith(name.split()[0]):
            return code
    return "en"


def check(src, tr, target="en"):
    """([reasons], suggested translation or None) for one cache entry. A suggestion ("" = nothing usable) is only
    given when the problem can be repaired without asking a translator again."""
    reasons, suggest = [], None
    if not (tr or "").strip():
        return ["empty translation"], ""
    if _LONE.match(src.strip()):
        reasons.append("a lone stray character was read as text")
    # tidy() cuts repeated words to fix lone menu labels: on a sentence, or a source that repeats itself (ほらほら,
    # ゴシゴシ), "look, look" is the right translation, so only the web leftovers are looked for there
    tidy = tf.tidy(src, tr) if (len(src.strip()) <= 12 and not _SRC_AGAIN.search(src)) else _web_only(src, tr)
    if tidy == "":
        reasons.append("web-page leftover instead of a translation")
        suggest = ""
    elif _letters(tidy) != _letters(tr):   # a full stop or a heart more or less is not worth a listing
        reasons.append("needs tidying")
        suggest = tidy
    if _answer(src, tr):
        reasons.append("an answer instead of a translation")
        suggest = None
    lang = langs.source_of(src, set(langs.ALL_SOURCES)) or tf.src_lang(src)
    if lang and langs.source_left(src, tr, lang, target) > 0.5 and not reasons:
        reasons.append("not translated (still in the source language)")
    if _repeats(src, tr):
        reasons.append("a word said again and again")
        suggest = suggest if suggest else tf._REPEATS.sub(lambda m: m.group(1), tr)
    return reasons, suggest


def _web_only(src, tr):
    t = tr.strip()
    if langs.HAN.search(t) and not langs.HAN.search(src):
        return "" if tf._ZH_WEB.match(t) else tr
    if not re.search(r"[A-Za-z]{2}", src) and langs.LATIN.search(t) and tf._WEB_EN.match(t):
        return ""
    return tr


def _letters(text):
    return re.sub(r"[\W_]+", "", text).lower()


def _answer(src, tr):
    """An assistant's reply or a ramble. "I'm sorry" alone is not enough: dialogue says it (ごめんな)."""
    if len(tr) > 8 * len(src) + 40:
        return True
    m = tf.ECHO.search(tr)
    return bool(m) and m.group(0).lower().replace("\u2019", "'") != "i'm sorry"


_SRC_AGAIN = re.compile(r"(.{1,6}?)[\s、,・…]*\1")


def _repeats(src, tr):
    """The translation says a word again and again, and the original does not (ほらほら -> "look, look" is right)."""
    return bool(tf._REPEATS.search(tr)) and not _SRC_AGAIN.search(src)


def review(cache, target="en"):
    """[{"orig", "tr", "reasons", "suggest"}] for every suspicious entry of a TextCache that was not fixed by hand."""
    cache._refresh(True)
    cache._load_fixed()
    out = []
    with cache.lock:
        items = list(cache.data.items())
    for src, tr in items:
        if src in cache.fixed or not isinstance(tr, str):
            continue
        reasons, suggest = check(src, tr, target)
        if reasons:
            out.append({"orig": src, "tr": tr, "reasons": reasons, "suggest": suggest})
    return out


def apply(cache, findings, tidy=False, delete=False):
    """Fix (tidy) and/or delete what review found; returns (tidied, deleted)."""
    tidied = deleted = 0
    for f in findings:
        if tidy and f["suggest"]:
            cache.put(f["orig"], f["suggest"])
            tidied += 1
        elif (delete or (tidy and f["suggest"] == "")) and f["suggest"] != f["tr"]:
            cache.delete(f["orig"])
            deleted += 1
    cache.save()
    return tidied, deleted


def default_files(all_files=False):
    base = cfgmod.cache_path()
    if all_files:
        root = os.path.dirname(base)
        return sorted(f for f in glob.glob(os.path.join(root, "translations-*.json")))
    return [tf.cache_file(base, cfgmod.get("translator.kind"), cfgmod.get("translator.llm_model"))]


def cli(args):
    files = [a for a in args if not a.startswith("--")]
    tidy, delete = "--tidy" in args, "--delete" in args
    if not files:
        files = default_files("--all" in args)
    total = 0
    for path in files:
        if not os.path.exists(path):
            print("%s: no such cache" % path)
            continue
        cache = tf.TextCache(path)
        found = review(cache, target_of(path))
        print("%s: %d entries, %d suspicious" % (path, len(cache.data), len(found)))
        for f in found:
            sug = "" if f["suggest"] is None else ("  -> delete" if f["suggest"] == "" else "  -> %s" % f["suggest"])
            print("  %s => %s\n      %s%s" % (f["orig"][:60], f["tr"][:60], "; ".join(f["reasons"]), sug))
        if tidy or delete:
            t, d = apply(cache, found, tidy, delete)
            print("  %d tidied, %d deleted" % (t, d))
        total += len(found)
    return 0
