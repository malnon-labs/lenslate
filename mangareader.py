"""The manga reader: an optional second reader for vertical Japanese (a manga-trained PP-OCRv6 small, 21 MB, Downloads page).

Once it is downloaded, the OCR helper (ocr_server.py) reads every vertical column with both readers and `choose` takes one
of the two. Rows are never read with it: on lenslate's horizontal test screens it was worse than the usual reader.
Measured on 18 manga pages (2026-12-25), the 49 columns that the two read differently: exactly right 4 with the usual
reader, 21 with this one. Most of the gain is marks at the end (!!, ……, ー); it also mixes up some kanji that the usual
reader gets right (救う, 永禄), so neither is used alone.
"""
import os

REPO = "fumetodev/PP-OCRv6_small_rec_manga_ONNX"
FILE = "ppocr-rec-v6-small-manga.onnx"
SIZE = 21143614
SHA256 = "c5cc5038a98c3df3e2d37de5716f603e2b0bcd3536c74078fdd91876a48a25ef"
LICENCE = "PP-OCRv6 small manga fine-tune, by fumetodev, Apache-2.0 (https://huggingface.co/%s)" % REPO

_MARKS = str.maketrans("", "", "!?！？…‥・.。ー―—-~〜～ 　")


def path():
    import config as cfgmod       # (not at the top: the OCR helper only needs choose)
    return os.path.join(cfgmod.DATA_DIR, "ocr", FILE)


def installed():
    return os.path.exists(path())


def install(progress=None):
    """Download it, pinned to one commit and checked against its SHA-256."""
    import models
    if not installed():
        models._download(models.file_url(REPO, FILE), path(), progress or (lambda *a: None), 0, SIZE, size=SIZE, sha=SHA256)
    return path()


def remove():
    if installed():
        os.remove(path())


def for_sources(setting):
    """The model's path when it is downloaded and Japanese is one of the languages to translate from, else ""."""
    import langs
    return path() if "ja" in langs.sources(setting) and langs.reader_script(setting) == "cjk" and installed() else ""


FULLER = 0.6       # the score at which a reading with more letters wins over a surer one ...
FULLER_GAP = 0.3   # ... that is surer by no more than this


def _part_of(a, b):
    """Is b the text a with more letters in between?"""
    rest = iter(b)
    return len(a) < len(b) and all(c in rest for c in a)


def choose(usual, manga):
    """One of two readings (text, score) of a column. The same letters: the one with more marks (the usual reader drops
    them). One has letters that the other lacks (お盆だね, おだね): the fuller one. Different letters: the surer one."""
    if not manga[0] or not usual[0]:
        return usual if usual[0] else manga
    a, b = usual[0].translate(_MARKS), manga[0].translate(_MARKS)
    if a == b:
        return manga if len(manga[0]) > len(usual[0]) else usual
    # (not one that lost marks the other has: 遅違いぞ for 遅いぞ！！)
    more = len(manga[0]) - len(b) - (len(usual[0]) - len(a))
    if _part_of(a, b) and manga[1] >= max(FULLER, usual[1] - FULLER_GAP) and more >= 0:
        return manga
    if _part_of(b, a) and usual[1] >= max(FULLER, manga[1] - FULLER_GAP) and more <= 0:
        return usual
    return usual if usual[1] >= manga[1] else manga
