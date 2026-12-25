"""Which program a window belongs to, for "Save to my games": its file and its folder, from the window's process id.

A Windows game under Wine or Proton runs as Wine's own loader, so its .exe is taken from the command line and turned
into a path of this PC (Z:\\games\\x.exe, C:\\... inside the prefix, or a name in the folder it runs in)."""
import os
import re


def _read(path):
    try:
        with open(path, "rb") as f:
            return [p.decode("utf-8", "replace") for p in f.read().split(b"\0") if p]
    except OSError:
        return []


def _host_path(arg, prefix, cwd):
    """A Windows path as a file of this PC, or None when it is not there."""
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", arg)
    rel = (m.group(2) if m else arg).replace("\\", "/")
    if not m:
        tries = [rel if rel.startswith("/") else os.path.join(cwd, rel), os.path.join(cwd, os.path.basename(rel))]
    else:
        drive = m.group(1).lower()
        tries = [os.path.join(prefix, "dosdevices", drive + ":", rel)] if prefix else []
        if drive == "z":
            tries.append("/" + rel)
        elif drive == "c" and prefix:
            tries.append(os.path.join(prefix, "drive_c", rel))
    return next((os.path.realpath(p) for p in tries if os.path.isfile(p)), None)


def of_pid(pid, proc="/proc"):
    """The game's own program (a full path), or "" when it cannot be told."""
    if not pid:
        return ""
    here = os.path.join(proc, str(pid))
    args = _read(os.path.join(here, "cmdline"))
    try:
        cwd = os.readlink(os.path.join(here, "cwd"))
    except OSError:
        cwd = "/"
    exes = [a for a in args if a.lower().endswith(".exe")]
    if exes:
        env = dict(e.split("=", 1) for e in _read(os.path.join(here, "environ")) if "=" in e)
        prefix = env.get("WINEPREFIX") or os.path.expanduser("~/.wine")
        return next((p for p in (_host_path(a, prefix, cwd) for a in exes) if p), "")
    try:
        return os.readlink(os.path.join(here, "exe")).removesuffix(" (deleted)")
    except OSError:
        return ""


def folder_of(program):
    """The game's folder: the one Steam installed, else the one its program is in ("" for a program of the system)."""
    if not program:
        return ""
    m = re.match(r"^(.*[\\/]steamapps[\\/]common[\\/][^\\/]+)[\\/]", program)
    if m:
        return m.group(1)
    folder = os.path.dirname(program)
    return "" if re.match(r"^/(usr|bin|opt|snap|app|nix)(/|$)", folder) else folder
