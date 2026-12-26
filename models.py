"""Model catalog and downloader for lenslate (`lenslate models ...`, and the GUI's download buttons).

CPU translation models (quickmt, Sugoi) are downloaded file by file straight from Hugging Face into the model
folder (config [paths] models): no account, no extra programs. Downloads resume after an interruption and are
only marked installed once every file is complete.

Language models (LLMs) are pulled through Ollama when it is installed. (A built-in runner that needs no Ollama
is the next step; see README.)
"""
import hashlib
import json
import os
import shutil
import threading
import time
import urllib.error
import urllib.request

import config as cfgmod
import langs
import plat
from i18n import later

HF = "https://huggingface.co"
UA = {"User-Agent": "lenslate-model-downloader"}

# Every download is pinned to one commit of its Hugging Face repository: a repository that is changed later (new
# weights under the same file name, or something worse) cannot change what lenslate installs. To move a model to a
# newer commit: put the new id here (https://huggingface.co/api/models/<repo> -> "sha"), test it, and add a line to
# CHANGELOG.md. A repository that is not listed falls back to "main" (unpinned) - tests/test_safety.py fails then.
REVISIONS = {
    "quickmt/quickmt-ja-en": "e9ae594ff322d95254d730867c6166b25fd2c704",
    "quickmt/quickmt-zh-en": "c27cc8024e01a047733a1e34796e2ab19d74b237",
    "quickmt/quickmt-en-es": "430b78899a30bf5a867dffd407c64b028bbaebf4",
    "quickmt/quickmt-en-zh": "f48b69e53866b717607b59f94350e9aae3ed021c",
    "quickmt/quickmt-en-pt": "3b4cf7a68fa57a195486da65e112b431b54360de",
    "quickmt/quickmt-ko-en": "5d6841fc859fb40acbf9b90837b72b9becd3b577",
    "quickmt/quickmt-ru-en": "00eb1d00e3157e554c3e0571f0ebf8203befa04e",
    "quickmt/quickmt-en-ru": "c1d88c45631270d507ec1a5bf6da1a0813f85cc1",
    "quickmt/quickmt-en-ja": "c09e98b8438a239a8210060114cea19c426c0559",
    "quickmt/quickmt-en-ko": "a32fa395ebc7b722a0c021e213ca5fec4065c5df",
    "quickmt/quickmt-es-en": "56dc7a38e1929685ce12302f75cbeb153fe32709",
    "quickmt/quickmt-pt-en": "8a0cbbfe1a071a975193aad506a038b363440450",
    # the experimental languages (2026-12-26)
    "quickmt/quickmt-en-ar": "37f2b37486c29b457971295d7711b5ac1869775d",
    "quickmt/quickmt-en-bn": "89ed6abf2cf28b613b8302a164f3a45660efd39b",
    "quickmt/quickmt-en-cs": "da8d48f5a57bf942411ea9cf7b32ea6995a043c4",
    "quickmt/quickmt-en-da": "b1a33496e6b053217f8eed476f9e43a6cfe92fb7",
    "quickmt/quickmt-en-de": "3a8051ab98fd7d24480e2b3e747edb03f87152af",
    "quickmt/quickmt-en-el": "58134e7ff5c6fc09f43947caf396e28ba74054a1",
    "quickmt/quickmt-en-fa": "e6b227180baab6a3e3ca9a07e08c96debb40bbe7",
    "quickmt/quickmt-en-fr": "ca99647b9788aac9bb9026b0c5026c2ccfaebf14",
    "quickmt/quickmt-en-he": "b4c3384784a52b2407079cfc0516d934d0f65e69",
    "quickmt/quickmt-en-hi": "a14775ba7ab46154704d6ca1670dfeeae74bcf61",
    "quickmt/quickmt-en-hu": "d6bbfd5a31f28b7bd833460a67b65d0ee463f83d",
    "quickmt/quickmt-en-id": "1129dbd170e7cbd4cb812e3f1dc40b82c9796a38",
    "quickmt/quickmt-en-is": "037d005aae35ed5c1ae9edafea1aa128fd6de413",
    "quickmt/quickmt-en-it": "bf1a04b162741cf5fd66d274672f5f0b6e51348c",
    "quickmt/quickmt-en-lv": "a2709aeec13d3830316e48311b27aed2d6ecf713",
    "quickmt/quickmt-en-pl": "6209580ce1fe525214f29fc39725007b73410109",
    "quickmt/quickmt-en-ro": "df06bcd21e199694a1061295fbffcfe3b4c82b8a",
    "quickmt/quickmt-en-sv": "4eb47f59fac24997c88193460299a2599c853e24",
    "quickmt/quickmt-en-th": "a4f1466054c237018111d97074b07e8006e6e2ca",
    "quickmt/quickmt-en-tr": "32ae64a2a1373c6057dac8d641cba8e10d0549c6",
    "quickmt/quickmt-en-uk": "a73137905668a904476c3458f7556b8139fd92fc",
    "quickmt/quickmt-en-ur": "98bd94b75e6284c06b9b55c20194e3385dac97e2",
    "quickmt/quickmt-en-vi": "c4b2ec8c97b477bc27fb1084e57dc9f694e4de13",
    "quickmt/quickmt-cs-en": "0a32124c267ce58d28ff7b640445674c857ac16e",
    "quickmt/quickmt-da-en": "bcbe711e666f7b6c87c6f829eef577e7e30e33dc",
    "quickmt/quickmt-de-en": "6ace72ec968c57d0a2d0545b1f18a8f5801ae705",
    "quickmt/quickmt-fr-en": "ba92e016536cea8568e9e37d34e1d4f74836ee84",
    "quickmt/quickmt-hu-en": "70bbedf92375ea0716b5f823c21c81f6b2a89b47",
    "quickmt/quickmt-id-en": "21ef2fb7102739507fea9d5a41542353a33736fc",
    "quickmt/quickmt-is-en": "2a798e5bce17f2d22aec8abc650e47f52b4ea3e6",
    "quickmt/quickmt-it-en": "f21714952095425f37d644d66266ff57711a6108",
    "quickmt/quickmt-lv-en": "19e3faec7c864e8f88218b69ca6c7fd17d166a8d",
    "quickmt/quickmt-pl-en": "f005b2eadaa97f15c52fdb3a5b661558b78157f3",
    "quickmt/quickmt-ro-en": "e79b37f3ee3bee794a72277711e55569dc5a56a9",
    "quickmt/quickmt-sv-en": "0515b28e0fbfcd60586e2eace6ec49dc737e8a41",
    "quickmt/quickmt-tr-en": "b6635b1f14ca99098802711078e2f0966ee741d2",
    "quickmt/quickmt-uk-en": "bdaf7852b51d6287440c9f24a5a27d514e97ae6e",
    "ooeoeo/opus-mt-tc-big-en-pt-ct2-float16": "1b42ae200c9d9149b316a043b0b56874abcd62f8",
    "entai2965/sugoi-v4-ja-en-ctranslate2": "71d67eb8e73ec2f5aaefc0689e03a4eb843d3a2b",
    "unsloth/gemma-4-E2B-it-GGUF": "0314792d7f1f7e229411f620751375812bb9faf2",
    "unsloth/gemma-4-E4B-it-GGUF": "bfc15c382204943c3a8fff0c750b94ae2364d7a3",
    "HauhauCS/Qwen3.5-4B-Uncensored-HauhauCS-Aggressive": "c09cdbcdb1fefad6d335809d445621b5f5ba0c6e",
    "pfnet/plamo-3-translate-0.8b-GGUF": "1cf96ae02133958a20074bfdfab76517bb737d00",
    "pfnet/plamo-3-translate-2b-GGUF": "4f672106b847200bfdc0f6af6c321cd94eba1aed",
    "tencent/Hy-MT2-1.8B-GGUF": "a0c709d9fac510f2c807aa3af52872340dc37a4a",
    "LiquidAI/LFM2-350M-ENJP-MT-GGUF": "889c88c3d3681b4f342ae210a1d2a1369aba0e10",
    "fumetodev/PP-OCRv6_small_rec_manga_ONNX": "1ef01f78c59f6f66389c9722fd2d0ab761680ea9",     # (mangareader.py)
}


def revision(repo):
    return REVISIONS.get(repo, "main")


def file_url(repo, path):
    return "%s/%s/resolve/%s/%s" % (HF, repo, revision(repo), path)


class Model:
    def __init__(self, name, kind, title, about, size_gb, license, repo=None, files=(), ollama=None, ram_gb=None,
                 vram_gb=None, gguf=None, style=None, experimental=False):
        self.name, self.kind, self.title, self.about = name, kind, title, about
        self.size_gb, self.license, self.repo, self.files = size_gb, license, repo, list(files)
        self.ollama, self.ram_gb, self.vram_gb = ollama, ram_gb, vram_gb
        self.gguf = gguf                  # (Hugging Face repo, file) for the built-in runner
        self.style = style                # prompt format the model needs (None = lenslate's own prompt)
        self.experimental = experimental

    @property
    def gguf_path(self):
        return os.path.join(cfgmod.models_dir(), self.name, self.gguf[1]) if self.gguf else None

    def gguf_installed(self):
        return bool(self.gguf) and os.path.exists(os.path.join(cfgmod.models_dir(), self.name, ".complete"))

    @property
    def path(self):
        return os.path.join(cfgmod.models_dir(), self.name)

    def installed(self, wait=False):
        """wait: a decision hangs on it (offering a download), so Ollama is waited for even by the window's thread."""
        if os.path.exists(os.path.join(self.path, ".complete")):
            return True
        return bool(self.ollama) and self.ollama in ollama_models(wait=wait)


CATALOG = [
    Model("quickmt-ja-en", "mt", "quickmt Japanese → English",
          "Small translation model on the processor. Fast (~25 ms a line), literal, no GPU memory. Good for menus, "
          "weaker on casual dialogue. Installed when Japanese is one of your languages.",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-ja-en",
          files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model",
                 "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-zh-en", "mt", "quickmt Chinese → English",
          "Small translation model on the processor for Chinese (Simplified and Traditional) games. Fast, no GPU "
          "memory. Also the first step for Chinese → Spanish/Portuguese on the processor.",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-zh-en", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-ko-en", "mt", "quickmt Korean → English",
          "Small translation model on the processor for Korean games. Fast, no GPU memory, literal. Also the first "
          "step for Korean → Spanish/Portuguese/Chinese on the processor (through English).",
          0.36, "CC-BY-4.0", repo="quickmt/quickmt-ko-en", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-ru-en", "mt", "quickmt Russian → English",
          "Small translation model on the processor for Russian games. Fast, no GPU memory, literal. Also the first "
          "step for Russian → Spanish/Portuguese/Chinese on the processor (through English).",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-ru-en", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-en-es", "mt", "quickmt English → Spanish",
          "Small translation model on the processor: English games into Spanish, and the second step for "
          "Japanese/Chinese → Spanish (through English).",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-en-es", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-en-zh", "mt", "quickmt English → Chinese (Simplified)",
          "Small translation model on the processor: English games into Simplified Chinese, and the second step for "
          "Japanese → Chinese (through English).",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-en-zh", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-en-pt", "mt", "quickmt English → Portuguese",
          "Small translation model on the processor: English games into Portuguese, and the second step for "
          "Japanese/Chinese → Portuguese (through English). Writes European Portuguese (tu/tens); lenslate uses "
          "OPUS English → Portuguese (Brazil) instead for the Portuguese (Brazil) target.",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-en-pt", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-en-ru", "mt", "quickmt English → Russian",
          "Small translation model on the processor: English games into Russian, and the second step for every other language → Russian (through English).",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-en-ru", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-en-ja", "mt", "quickmt English → Japanese",
          "Small translation model on the processor: English games into Japanese, and the second step for every other language → Japanese (through English).",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-en-ja", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-en-ko", "mt", "quickmt English → Korean",
          "Small translation model on the processor: English games into Korean, and the second step for every other language → Korean (through English).",
          0.36, "CC-BY-4.0", repo="quickmt/quickmt-en-ko", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-es-en", "mt", "quickmt Spanish → English",
          "Small translation model on the processor: Spanish games, and the first step for Spanish → every other language (through English).",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-es-en", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("quickmt-pt-en", "mt", "quickmt Portuguese → English",
          "Small translation model on the processor: Portuguese games, and the first step for Portuguese → every other language (through English).",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-pt-en", files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"], ram_gb=0.5),
    Model("opus-en-ptbr", "mt", "OPUS English → Portuguese (Brazil)",
          "Translation model on the processor (Helsinki-NLP opus-mt-tc-big-en-pt) set to write Brazilian Portuguese "
          "(você, configurações). English games into Portuguese, and the second step for Japanese/Chinese → "
          "Portuguese (through English). ~0.5 GB RAM, no GPU memory.",
          0.47, "CC-BY-4.0", repo="ooeoeo/opus-mt-tc-big-en-pt-ct2-float16",
          files=["config.json", "model.bin", "shared_vocabulary.json", "source.spm", "target.spm"], ram_gb=0.6),
    Model("sugoi-v4-ja-en", "sugoi", "Sugoi v4 Japanese → English",
          "Translation model trained on visual novels, on the processor (~50 ms a line), no GPU memory. Best "
          "CPU choice for dialogue, including adult content; poor on menus (turns labels into sentences).",
          1.10, "NTT non-commercial", repo="entai2965/sugoi-v4-ja-en-ctranslate2",
          files=["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json",
                 "spm/spm.ja.nopretok.model", "spm/spm.en.nopretok.model"], ram_gb=1.1),
    Model("gemma-4-e2b", "llm", "Gemma 4 E2B (language model)",
          "Small general-purpose language model from Google. Best game translations in tests: natural wording, "
          "keeps names right, handles adult text, fixes OCR typos. ~0.15 s a line on the graphics card.",
          3.1, "Gemma terms of use", ollama="hf.co/unsloth/gemma-4-E2B-it-GGUF:Q4_K_M", vram_gb=1.7,
          gguf=("unsloth/gemma-4-E2B-it-GGUF", "gemma-4-E2B-it-Q4_K_M.gguf")),
    Model("gemma-4-e4b", "llm", "Gemma 4 E4B (language model)",
          "The larger Gemma 4: the best translations in tests (Japanese, Russian, Portuguese, menus; 2026-12-17). "
          "The Detailed quality. ~0.23 s a line on an RTX 4060, about 1 s on a GTX 1050.",
          5.0, "Gemma terms of use", ollama="hf.co/unsloth/gemma-4-E4B-it-GGUF:Q4_K_M", vram_gb=3.2, ram_gb=3.5,
          gguf=("unsloth/gemma-4-E4B-it-GGUF", "gemma-4-E4B-it-Q4_K_M.gguf")),
    Model("qwen3.5-4b-uncensored", "llm", "Qwen3.5 4B uncensored (language model)",
          "Language model without the usual content filters: never softens adult lines. Fluent, sometimes "
          "misreads meaning. ~0.3 s a line on the graphics card.",
          2.7, "Apache-2.0", ollama="hf.co/HauhauCS/Qwen3.5-4B-Uncensored-HauhauCS-Aggressive:Q4_K_M", vram_gb=3.1,
          gguf=("HauhauCS/Qwen3.5-4B-Uncensored-HauhauCS-Aggressive", "Qwen3.5-4B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf")),
    Model("plamo-3-translate-0.8b", "llm", "PLaMo 3 Translate 0.8B (translation model)",
          "Small translation-only model from Preferred Networks, strongest between Japanese and English: the most "
          "natural dialogue in tests (2026-11-11), names right, adult text kept, ~0.05 s a line and only 0.5 GB of "
          "graphics-card memory (~0.35 s a line on the processor). Uses the name lists as its glossary. Weak "
          "points: does not correct misread characters the way Gemma does, lone English menu words into Spanish "
          "or Chinese are hit and miss, and it has no Portuguese.",
          0.57, "PLaMo Community License (free for personal and non-commercial use)", vram_gb=0.6,
          gguf=("pfnet/plamo-3-translate-0.8b-GGUF", "plamo-3-translate-0.8b-Q4_K_M.gguf"), style="plamo"),
    Model("plamo-3-translate-2b", "llm", "PLaMo 3 Translate 2B (translation model)",
          "The larger PLaMo 3 Translate: a little more natural than the 0.8B on Japanese dialogue, better on "
          "Spanish and Chinese, ~0.13 s a line, 1.8 GB of graphics-card memory. Same weak points (misread "
          "characters, no Portuguese).",
          1.81, "PLaMo Community License (free for personal and non-commercial use)", vram_gb=1.8,
          gguf=("pfnet/plamo-3-translate-2b-GGUF", "plamo-3-translate-2b-Q4_K_M.gguf"), style="plamo"),
    Model("hy-mt2-1.8b", "llm", "Hy-MT2 1.8B (translation model)",
          "Tencent's language model trained only for translation, 33 languages. ~0.12 s a line on the graphics "
          "card, ~1.2 s on the processor. Decent; garbles names more than Gemma. (Experimental: still being tested.)",
          1.1, "Apache-2.0", ollama="hf.co/tencent/Hy-MT2-1.8B-GGUF:Q4_K_M", vram_gb=1.3,
          gguf=("tencent/Hy-MT2-1.8B-GGUF", "Hy-MT2-1.8B-Q4_K_M.gguf"), style="hy-mt", experimental=True),
    Model("lfm2-350m-enjp", "llm", "LFM2 350M EN-JP (translation model)",
          "Tiny English/Japanese translation model (~0.3 s a line on the processor). Made things up in tests. "
          "(Experimental: still being tested.)",
          0.23, "LFM Open License", ollama="hf.co/LiquidAI/LFM2-350M-ENJP-MT-GGUF:Q4_K_M", vram_gb=0.3,
          gguf=("LiquidAI/LFM2-350M-ENJP-MT-GGUF", "LFM2-350M-ENJP-MT-Q4_K_M.gguf"), style="lfm2-mt", experimental=True),
    Model("qwen3-vl-4b", "llm", "Qwen3-VL 4B (language + image model)",
          "lenslate's first default. Can also read screenshots (the vlm screen-reading method). Softens adult "
          "lines and gets names wrong more often than Gemma.",
          3.3, "Apache-2.0", ollama="qwen3-vl:4b-instruct", vram_gb=3.3),
]
# quickmt for the experimental languages: the pairs are all alike. Out of (x-en) only where lenslate can read the language.
_SPM = ["config.json", "model.bin", "source_vocabulary.json", "target_vocabulary.json", "src.spm.model", "tgt.spm.model"]
MORE_PAIRS = ([("en", c) for c in sorted(langs.QUICKMT_INTO)] + [(c, "en") for c in sorted(langs.EXPERIMENTAL_SOURCES)])
CATALOG += [
    Model("quickmt-%s-%s" % (a, b), "mt", "quickmt %s → %s" % (langs.ALL_TARGETS[a], langs.ALL_TARGETS[b]),
          "Experimental. Small translation model on the processor: English into this language, and the second step from every "
          "other language (through English)." if a == "en" else
          "Experimental. Small translation model on the processor: this language into English, and the first step into every "
          "other language (through English).",
          0.41, "CC-BY-4.0", repo="quickmt/quickmt-%s-%s" % (a, b), ram_gb=0.5, experimental=True,
          files=["config.json", "model.bin", "shared_vocabulary.json", "joint.spm.model"] if (a, b) == ("en", "fr") else _SPM)
    for a, b in MORE_PAIRS]
BY_NAME = {m.name: m for m in CATALOG}

# What each model translates, in one line: shown next to it in the setup window, on the Models page and in
# `lenslate models` (processor models do one language pair each; pairs not covered go through English).
_GENERAL = "Any language into any other"
CAN = {
    "quickmt-ja-en": "Japanese → English", "quickmt-zh-en": "Chinese → English",
    "quickmt-ko-en": "Korean → English", "quickmt-ru-en": "Russian → English",
    "quickmt-en-es": "English → Spanish", "quickmt-en-zh": "English → Chinese (Simplified)",
    "quickmt-en-pt": "English → Portuguese (Portugal)", "opus-en-ptbr": "English → Portuguese (Brazil)",
    "quickmt-en-ru": "English → Russian",
    "quickmt-en-ja": "English → Japanese",
    "quickmt-en-ko": "English → Korean",
    "quickmt-es-en": "Spanish → English",
    "quickmt-pt-en": "Portuguese → English",
    "sugoi-v4-ja-en": "Japanese → English (dialogue)",
    **{"quickmt-%s-%s" % (a, b): "%s → %s" % (langs.ALL_TARGETS[a], langs.ALL_TARGETS[b]) for a, b in MORE_PAIRS},
    "gemma-4-e2b": _GENERAL, "gemma-4-e4b": _GENERAL, "qwen3.5-4b-uncensored": _GENERAL, "qwen3-vl-4b": _GENERAL,
    "plamo-3-translate-0.8b": "53 languages; best at Japanese ↔ English. Not Portuguese, Romanian, Czech, Danish, Greek, Icelandic, Swedish, Turkish, Ukrainian",
    "plamo-3-translate-2b": "53 languages; best at Japanese ↔ English. Not Portuguese, Romanian, Czech, Danish, Greek, Icelandic, Swedish, Turkish, Ukrainian",
    "hy-mt2-1.8b": "33 languages, among them the seven main ones here",
    "lfm2-350m-enjp": "English ↔ Japanese",
}
for _m in CATALOG:
    _m.can = CAN.get(_m.name, "")


def find(name):
    """Catalog entry by lenslate name or by its Ollama name (older configs store the Ollama name)."""
    return BY_NAME.get(name) or next((m for m in CATALOG if m.ollama and m.ollama == name), None)


# ------------------------------------------------------------------------------------------------- ollama
def _ollama_base():
    return cfgmod.get("translator.ollama_url").rsplit("/api/", 1)[0]


def ollama_running():
    try:
        urllib.request.urlopen(_ollama_base() + "/api/version", timeout=2).read()
        return True
    except (OSError, ValueError):
        return False


_OLLAMA = {}            # address -> (when asked, the models it listed)
OLLAMA_KEEP = 30        # s; the settings window asks once per listed model, on the thread that draws it


background = None       # set by a program with a window: called (from another thread) when the list changed
_ASKING = set()         # addresses being asked in the background


def ollama_models(fresh=False, wait=False):
    """The models Ollama has. With `background` set, the thread that draws the window never waits for the answer:
    it gets the last one known and is told when a newer one differs."""
    url = _ollama_base()
    got = _OLLAMA.get(url)
    if not fresh and got and time.monotonic() - got[0] < OLLAMA_KEEP:
        return got[1]
    if background is None or fresh or wait or threading.current_thread() is not threading.main_thread():
        return _ask_ollama(url)
    last = got[1] if got else set()
    if url not in _ASKING:
        _ASKING.add(url)

        def ask(told=background):
            try:
                if _ask_ollama(url) != last:
                    told()
            finally:
                _ASKING.discard(url)
        threading.Thread(target=ask, daemon=True).start()
    return last


def _ask_ollama(url):
    try:
        with urllib.request.urlopen(url + "/api/tags", timeout=1.5) as r:
            names = {m["name"] for m in json.load(r).get("models", [])}
    except (OSError, ValueError):
        names = set()
    _OLLAMA[url] = (time.monotonic(), names)
    return names


def ollama_pull(name, progress):
    req = urllib.request.Request(_ollama_base() + "/api/pull", json.dumps({"model": name, "stream": True}).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        for line in r:
            msg = json.loads(line)
            if "error" in msg:
                raise RuntimeError(msg["error"])
            progress(msg.get("completed", 0), msg.get("total", 0), msg.get("status", ""))


# ------------------------------------------------------------------------------------------- hugging face
def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url, dest, progress, done_before, total, size=0, sha=None):
    """One file with resume (Range) into dest; progress(bytes_done_overall, total, status).
    size / sha (from the Hugging Face file list): the finished file must match them, or it is not kept. Only one
    download of a file runs at a time (two at once, e.g. the settings window and the setup window, appended to the
    same .part file and could leave a corrupt model marked as installed)."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    lock = open(dest + ".lock", "w")
    try:
        plat.lock(lock, wait=False)
    except OSError:
        lock.close()
        raise RuntimeError(later("%s is already being downloaded (by another lenslate window)", os.path.basename(dest)))
    try:
        return _download_locked(url, dest, progress, done_before, total, size, sha)
    finally:
        lock.close()
        try:
            os.unlink(dest + ".lock")
        except OSError:
            pass


def _download_locked(url, dest, progress, done_before, total, size, sha):
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0
    if size and have > size:           # more than the file can be: not a piece of it, start over
        os.remove(part)
        have = 0
    if not (size and have == size):    # a part that is already whole (the run stopped before the check) is only checked
        have = _fetch(url, part, have, progress, done_before, total, os.path.basename(dest))
    if size and have != size:
        if have > size:   # not resumable: start over next time
            os.remove(part)
        raise RuntimeError(later("%s: download incomplete (%d of %d bytes); try again to resume",
                                 os.path.basename(dest), have, size))
    if sha:
        progress(done_before + have, total, later("checking %s", os.path.basename(dest)))
        if _sha256(part) != sha:
            os.remove(part)
            raise RuntimeError(later("%s: the downloaded file is damaged (checksum differs); try again",
                                     os.path.basename(dest)))
    plat.replace(part, dest)
    return have


def _fetch(url, part, have, progress, done_before, total, name):
    """Append what the server sends to `part` (from byte `have` with a Range request). A server that ignores the range
    sends the whole file again (start over); one that says 416 (the range is past the end: the part was not a piece
    of this file) gets the whole file asked for once more. Returns the size of `part` afterwards."""
    for attempt in (0, 1):
        headers = dict(UA)
        if have:
            headers["Range"] = "bytes=%d-" % have
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60)
            break
        except urllib.error.HTTPError as e:
            if e.code == 416 and have and attempt == 0:
                os.remove(part)
                have = 0
                continue
            raise
    with r:
        if have and r.status != 206:   # server ignored the range: start over
            have = 0
        os.makedirs(os.path.dirname(part), exist_ok=True)
        with open(part, "ab" if have else "wb") as f:
            last = 0.0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                have += len(chunk)
                now = time.time()
                if now - last > 0.2:
                    progress(done_before + have, total, name)
                    last = now
    return have


def _tree(repo):
    """{path: (size, sha256 or None)} of a Hugging Face repo's files (large files carry their SHA-256)."""
    url = "%s/api/models/%s/tree/%s?recursive=true" % (HF, repo, revision(repo))
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return {f["path"]: (f.get("size", 0), (f.get("lfs") or {}).get("oid"))
                for f in json.load(r) if f.get("type") == "file"}


def _sizes_of(tree):
    return {p: v[0] for p, v in tree.items()}


def download(name, progress=None):
    """Install a model from the catalog. progress(done_bytes, total_bytes, status) is called as it goes."""
    _OLLAMA.clear()      # what Ollama lists may be different after this
    m = BY_NAME[name]
    progress = progress or (lambda *a: None)
    builtin = m.kind == "llm" and m.gguf and cfgmod.get("translator.llm_backend") != "ollama"
    if (m.gguf_installed() if builtin else m.installed()):
        progress(1, 1, later("already installed"))
        return m
    if m.kind == "llm":
        if cfgmod.get("translator.llm_backend") == "ollama" or not m.gguf:
            if not ollama_running():
                raise RuntimeError(later("Ollama is not running (needed for %s).", later(m.title)))
            ollama_pull(m.ollama, progress)
            _OLLAMA.clear()
            return m
        return _download_gguf(m, progress)
    tree = _tree(m.repo)
    sizes = _sizes_of(tree)
    total = sum(sizes.get(f, 0) for f in m.files)
    done = 0
    for f in m.files:
        dest = os.path.join(m.path, f)
        if os.path.exists(dest) and os.path.getsize(dest) == sizes.get(f, -1):
            done += sizes[f]
            continue
        url = file_url(m.repo, f)
        size, sha = tree.get(f, (0, None))
        _download(url, dest, progress, done, total, size=size, sha=sha)
        done += sizes.get(f, 0)
    with open(os.path.join(m.path, ".complete"), "w") as f:
        f.write(json.dumps({"repo": m.repo, "revision": revision(m.repo), "files": m.files}))
    progress(total, total, later("done"))
    return m


# ------------------------------------------------------------------------------------------- offline packs
# An offline pack is one .tar file of processor translators, for PCs without internet and for the offline AppImage:
#   lenslate-pack.json        {"format": 1, "models": {name: {"repo", "revision", "files": {path: [size, sha256]}}}}
#   models/<name>/<file>      the model files
# Importing checks every file against the manifest's SHA-256 and the manifest against the catalog (the model must be
# one lenslate knows, from the commit lenslate pins), so a pack cannot install anything else.
PACK_MANIFEST = "lenslate-pack.json"
PACK_MODELS = ("quickmt-ja-en", "quickmt-zh-en", "quickmt-ko-en", "quickmt-ru-en", "quickmt-en-es", "quickmt-en-zh",
               "quickmt-en-ru", "quickmt-en-ja", "quickmt-en-ko", "quickmt-es-en", "quickmt-pt-en", "opus-en-ptbr")   # every processor translator lenslate uses (quickmt-en-pt is not: it writes pt-PT)


def make_pack(out, names=None, progress=None):
    """Write the installed processor translators `names` (default: all of PACK_MODELS) into one pack file."""
    import tarfile
    names = list(names or PACK_MODELS)
    progress = progress or (lambda *a: None)
    manifest = {"format": 1, "models": {}}
    for n in names:
        m = BY_NAME.get(n)
        if m is None or m.kind not in ("mt", "sugoi") or not m.installed():
            raise RuntimeError("%s is not an installed processor translator (lenslate models get %s)" % (n, n))
        files = {}
        for f in m.files:
            p = os.path.join(m.path, f)
            progress(0, 0, "checking " + n + "/" + f)
            files[f] = [os.path.getsize(p), _sha256(p)]
        manifest["models"][n] = {"repo": m.repo, "revision": revision(m.repo), "files": files}
    tmp = out + ".part"
    with tarfile.open(tmp, "w") as tar:
        data = json.dumps(manifest, indent=1).encode()
        info = tarfile.TarInfo(PACK_MANIFEST)
        info.size, info.mtime = len(data), int(time.time())
        import io
        tar.addfile(info, io.BytesIO(data))
        for n in names:
            for f in manifest["models"][n]["files"]:
                progress(0, 0, "adding " + n + "/" + f)
                tar.add(os.path.join(BY_NAME[n].path, f), arcname="models/%s/%s" % (n, f))
    plat.replace(tmp, out)
    return names


def read_pack(path):
    """The manifest of a pack file (raises RuntimeError when it is not one)."""
    import tarfile
    try:
        with tarfile.open(path, "r:*") as tar:
            f = tar.extractfile(PACK_MANIFEST)
            manifest = json.load(f)
    except (OSError, KeyError, ValueError, tarfile.TarError) as e:
        raise RuntimeError(later("%s is not a lenslate offline pack (%s)", os.path.basename(path), e)) from None
    if manifest.get("format") != 1:
        raise RuntimeError(later("this offline pack is from a newer lenslate (format %r)", manifest.get("format")))
    return manifest


def import_pack(path, progress=None, only_missing=True):
    """Install the models of a pack file. Returns (installed, skipped) model names."""
    import tarfile
    progress = progress or (lambda *a: None)
    manifest = read_pack(path)
    plan = {}
    for n, info in manifest["models"].items():
        m = BY_NAME.get(n)
        if m is None or m.kind not in ("mt", "sugoi"):
            raise RuntimeError(later("the pack holds %r, which is not one of lenslate's processor translators", n))
        if info.get("repo") != m.repo or info.get("revision") != revision(m.repo):
            raise RuntimeError(later("the pack's %s is from another version of the model (%s@%s); this lenslate uses %s@%s",
                                     n, info.get("repo"), str(info.get("revision"))[:10], m.repo, revision(m.repo)[:10]))
        if set(info.get("files", {})) != set(m.files):
            raise RuntimeError(later("the pack's %s does not hold the expected files", n))
        plan[n] = info
    installed, skipped = [], []
    total = sum(sz for info in plan.values() for sz, _sha in info["files"].values())
    done = 0
    with tarfile.open(path, "r:*") as tar:
        for n, info in plan.items():
            m = BY_NAME[n]
            if only_missing and m.installed():
                skipped.append(n)
                done += sum(sz for sz, _sha in info["files"].values())
                continue
            os.makedirs(m.path, exist_ok=True)
            for f, (size, sha) in info["files"].items():
                member = tar.getmember("models/%s/%s" % (n, f))
                if not member.isfile() or member.size != size:
                    raise RuntimeError(later("the pack's %s/%s is damaged (size differs)", n, f))
                dest = os.path.join(m.path, f)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                part = dest + ".part"
                h = hashlib.sha256()
                src = tar.extractfile(member)
                with open(part, "wb") as out:
                    while True:
                        chunk = src.read(1 << 22)
                        if not chunk:
                            break
                        h.update(chunk)
                        out.write(chunk)
                        done += len(chunk)
                        progress(done, total, "%s/%s" % (n, f))
                if h.hexdigest() != sha:
                    os.remove(part)
                    raise RuntimeError(later("the pack's %s/%s is damaged (checksum differs)", n, f))
                plat.replace(part, dest)
            with open(os.path.join(m.path, ".complete"), "w") as f:
                f.write(json.dumps({"repo": m.repo, "revision": revision(m.repo), "files": m.files,
                                    "from_pack": os.path.basename(path)}))
            installed.append(n)
    progress(total, total, later("done"))
    return installed, skipped


def _ollama_blob(name):
    """Path of the GGUF file Ollama already has for this model, or None."""
    if not name or not shutil.which("ollama") or name not in ollama_models():
        return None
    try:
        import subprocess
        out = subprocess.run(["ollama", "show", "--modelfile", name], capture_output=True, text=True, timeout=20,
                             **plat.hidden()).stdout
    except (OSError, ValueError):
        return None
    for line in out.splitlines():   # first FROM is the model, later ones are projectors (images)
        if line.startswith("FROM /") and os.path.isfile(line[5:].strip()):
            return line[5:].strip()
    return None


def _download_gguf(m, progress):
    import llm
    if not llm.server_binary():
        llm.install_runtime(progress)
    repo, fname = m.gguf
    dest = m.gguf_path
    os.makedirs(m.path, exist_ok=True)
    blob = _ollama_blob(m.ollama)
    tree = {}
    try:
        tree = _tree(repo)
    except (OSError, ValueError):
        pass
    sizes = _sizes_of(tree)
    size, sha = tree.get(fname, (0, None))
    if not sha:     # several GB taken on trust, and marked complete: no
        raise RuntimeError(later("could not get the checksum of %s from Hugging Face (busy or offline): try again later",
                                 fname))
    same = (os.path.basename(blob).replace("sha256-", "").replace("sha256:", "") == sha) if (blob and sha) else \
        (blob and (not sizes.get(fname) or os.path.getsize(blob) == sizes[fname]))
    if blob and same:
        # Ollama already has this exact file: link to it instead of downloading it again
        if os.path.lexists(dest):
            os.remove(dest)
        os.symlink(blob, dest)
        progress(1, 1, later("reused Ollama's copy"))
    else:
        url = file_url(repo, fname)
        _download(url, dest, progress, 0, size, size=size, sha=sha)
    with open(os.path.join(m.path, ".complete"), "w") as f:
        json.dump({"repo": repo, "revision": revision(repo), "file": fname, "linked": bool(blob)}, f)
    return m


def remove(name):
    _OLLAMA.clear()      # what Ollama lists may be different after this
    m = BY_NAME[name]
    if os.path.isdir(m.path):            # lenslate's own copy (or link)
        shutil.rmtree(m.path)
    elif m.ollama:
        req = urllib.request.Request(_ollama_base() + "/api/delete", json.dumps({"model": m.ollama}).encode(),
                                     {"Content-Type": "application/json"}, method="DELETE")
        urllib.request.urlopen(req, timeout=30).read()


def cli(args):
    if not args or args[0] == "list":
        ol = ollama_running()
        print("models (folder %s; Ollama %s):" % (cfgmod.models_dir(), "running" if ol else "not running"))
        for m in CATALOG:
            if os.path.exists(os.path.join(m.path, ".complete")):
                state = "installed"
            elif m.ollama and ol and m.ollama in ollama_models():
                state = "in Ollama"
            else:
                state = "-"
            mem = ("%.1f GB GPU" % m.vram_gb) if m.vram_gb else ("%.1f GB RAM" % m.ram_gb)
            print("  %-24s %-5s %5.1f GB download, %-11s %-12s %s" % (m.name, m.kind, m.size_gb, mem, state, m.title))
            if m.can:
                print("  %-24s can translate: %s" % ("", m.can))
        import llm
        info = llm.runtime_info()
        print("built-in runner: %s" % ("llama.cpp %s (%s)" % (info["build"], info["flavor"]) if info else
                                       "not installed (installed with the first language model, or: lenslate models runtime)"))
        print("usage: lenslate models get NAME | models get --needed | models pick | models use NAME | models remove NAME | models runtime\n"
              "       lenslate models pack OUT.tar [NAME ...] | models import PACK.tar   (offline packs)")
        return 0
    if args[0] in ("get", "download") and args[1:] == ["--needed"]:
        # the processor translators the chosen languages need (the installer's base when no setup window opens)
        import hwcheck
        need = [n for n in hwcheck.language_models() if n and not BY_NAME[n].installed()]
        if not need:
            print("the processor translators for your languages are installed")
        for n in need:
            if cli(["get", n]):
                return 1
        return 0
    if args[0] == "pick":   # the language model for the configured languages (PLaMo for Japanese -> English)
        import hwcheck
        print(hwcheck.pick_llm()[0])
        return 0
    if args[0] == "use" and len(args) > 1:   # the language model to use (config.toml; no daemon needed)
        if args[1] not in BY_NAME or BY_NAME[args[1]].kind != "llm":
            print("not a language model: %r; see: lenslate models" % args[1])
            return 1
        cfgmod.set("translator.llm_model", args[1])
        print("language model: %s" % args[1])
        return 0
    if args[0] in ("get", "download") and len(args) > 1:
        if args[1] not in BY_NAME:
            print("unknown model %r; see: lenslate models" % args[1])
            return 1
        t0 = [time.time()]

        def show(done, total, status):
            if total:
                print("\r  %5.1f%%  %6.0f / %.0f MB  %-30s" % (100 * done / total, done / 1e6, total / 1e6, status[:30]),
                      end="", flush=True)
        download(args[1], show)
        print("\n%s installed (%.0f s)" % (args[1], time.time() - t0[0]))
        return 0
    if args[0] == "pack" and len(args) > 1:     # lenslate models pack OUT.tar [NAME ...]
        names = args[2:] or [n for n in PACK_MODELS if BY_NAME[n].installed()]
        make_pack(args[1], names, lambda d, t, s: print("\r  %-60s" % s[:60], end="", flush=True))
        print("\noffline pack written: %s (%s)" % (args[1], ", ".join(names)))
        return 0
    if args[0] == "import" and len(args) > 1:   # lenslate models import PACK.tar
        try:
            done, skipped = import_pack(args[1], lambda d, t, s: t and print(
                "\r  %5.1f%%  %-40s" % (100 * d / t, s[:40]), end="", flush=True))
        except RuntimeError as e:
            print("\nnothing installed: %s" % e)
            return 1
        print("\ninstalled: %s%s" % (", ".join(done) or "nothing new",
                                    ("; already there: " + ", ".join(skipped)) if skipped else ""))
        return 0
    if args[0] == "runtime":
        import llm
        info = llm.runtime_info()
        if info and "--reinstall" not in args:
            print("built-in runner installed: llama.cpp %s (%s) in %s" % (info["build"], info["flavor"], llm.RUNTIME_DIR))
            return 0
        flavor = llm.install_runtime(lambda d, t, s: t and print("\r  %5.1f%%  %s" % (100 * d / t, s), end="", flush=True))
        print("\nbuilt-in runner installed (%s)" % flavor)
        return 0
    if args[0] == "remove" and len(args) > 1:
        remove(args[1])
        print("%s removed" % args[1])
        return 0
    print("usage: lenslate models [list] | models get NAME | models remove NAME")
    return 1


def adopt_existing():
    """Models downloaded before the catalog existed (same folder names) count as installed."""
    for m in CATALOG:
        if m.ollama or m.installed() or not m.files:     # no file list (a GGUF-only model): nothing to recognise
            continue
        if all(os.path.exists(os.path.join(m.path, f)) for f in m.files):
            open(os.path.join(m.path, ".complete"), "w").write(json.dumps({"repo": m.repo, "adopted": True}))
