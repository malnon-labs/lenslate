"""Run by the Windows installer before it replaces or removes files: lenslate says goodbye (the overlay saves its
cache), then whatever still runs from this installed copy is ended. Other Pythons on the PC are never touched.

    python.exe close.py [--uninstall]     --uninstall: also take back what lenslate wrote outside its folders
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))          # <install>\app
PROGRAMS = os.path.join(os.path.dirname(APP), "python")      # <install>\python: every program lenslate runs as


def ours(root, programs, me):
    """The process ids whose program is inside `root`. programs = {pid: path}. (Not the whole install folder: the
    uninstaller itself runs from there and waits for this script.)"""
    root = os.path.normcase(os.path.abspath(root)) + os.sep
    return [pid for pid, path in programs.items() if pid != me and path and os.path.normcase(path).startswith(root)]


def main(args):
    sys.path.insert(0, APP)
    import plat
    lenslate = [sys.executable, "-X", "utf8", os.path.join(APP, "lenslate.py")]
    for command in (["quit"],) + ((["native-host", "uninstall"],) if "--uninstall" in args else ()):
        try:
            subprocess.run(lenslate + command, timeout=20, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, **plat.hidden())
        except (OSError, subprocess.SubprocessError):
            pass
    for _ in range(20):
        left = ours(PROGRAMS, {pid: plat.program(pid) for pid in plat.pids()}, os.getpid())
        if not left:
            return 0
        for pid in left:
            plat.end(pid)
        time.sleep(0.25)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
