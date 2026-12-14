"""Check for a newer lenslate on GitHub: opt in (`[general] check_updates`, off by default) or ask by hand.

    lenslate update-check        asks GitHub once and says whether a newer release exists

One GET to the public release list of the project and nothing else: no version, no identifier and no settings are
sent (the request carries a generic client name). With the setting on, the settings window asks at most once a day
and says so in a notice; it never downloads or installs anything. Pre-releases count (every release so far is one).
"""
import json
import os
import re
import time
import urllib.request

import config as cfgmod
import version

URL = "https://api.github.com/repos/malnon-labs/lenslate/releases?per_page=10"
STATE = os.path.join(cfgmod.CACHE_DIR, "update-check.json")
EVERY = 24 * 3600


def parse(v):
    """'v0.2.0' / '0.3.0-rc1' -> (0, 2, 0) / (0, 3, 0, -1, 1): a release candidate sorts before its release."""
    m = re.match(r"v?(\d+(?:\.\d+)*)(?:[-.]?(rc|beta|alpha|pre)\W*(\d*))?", (v or "").strip(), re.I)
    if not m:
        return None
    nums = tuple(int(x) for x in m.group(1).split("."))
    return nums + ((-1, int(m.group(3) or 0)) if m.group(2) else ())


def newest(releases):
    """(tag, page) of the highest non-draft release in GitHub's list, or None."""
    best = None
    for r in releases if isinstance(releases, list) else []:
        if not isinstance(r, dict) or r.get("draft"):
            continue
        key = parse(r.get("tag_name"))
        if key and (best is None or _pad(key) > _pad(best[0])):
            best = (key, r.get("tag_name"), r.get("html_url") or "")
    return best[1:] if best else None


def _pad(key):
    return key + (0,) * (6 - len(key))


def is_newer(latest, current=None):
    a, b = parse(latest), parse(current or version.VERSION)
    return bool(a and b and _pad(a) > _pad(b))


def fetch(opener=None):
    req = urllib.request.Request(URL, headers={"User-Agent": "lenslate-update-check", "Accept": "application/vnd.github+json"})
    with (opener or urllib.request.urlopen)(req, timeout=6) as r:
        return json.loads(r.read().decode("utf-8"))


def _load():
    try:
        with open(STATE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get("time", 0), (int, float)) else {}
    except (OSError, ValueError):
        return {}


def _save(d):
    try:
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass


def due(now=None):
    """The setting is on and the last check (successful or not) is over a day old."""
    return bool(cfgmod.get("general.check_updates")) and (now or time.time()) - _load().get("time", 0) > EVERY


def check(opener=None, now=None):
    """Ask GitHub. {"current", "latest", "url", "newer"}, or {"error": text} when the network or the answer fails.
    The time is saved either way, so an offline PC is not asked again every start."""
    now = now or time.time()
    try:
        got = newest(fetch(opener))
    except Exception as e:  # noqa: BLE001 - offline, rate limited, bad JSON: all the same to the user
        _save({"time": now, "error": str(e)[:100]})
        return {"error": str(e)}
    if not got:
        _save({"time": now})
        return {"error": "no release found"}
    tag, url = got
    out = {"current": version.VERSION, "latest": tag.lstrip("v"), "url": url, "newer": is_newer(tag)}
    _save({"time": now, "latest": out["latest"], "url": url})
    return out


def cli(_args):
    r = check()
    if "error" in r:
        print("could not check: %s" % r["error"])
        return 1
    if r["newer"]:
        print("lenslate %s is available (you have %s): %s" % (r["latest"], r["current"], r["url"]))
    else:
        print("lenslate %s is the newest release" % r["current"])
    return 0
