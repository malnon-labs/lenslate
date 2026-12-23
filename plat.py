"""What differs between Linux and Windows below the screen: folders, file locks, processes, opening things.

Pure standard library, imported by config.py before anything else. Windows, capture and keys are in winapi.py.
"""
import os
import subprocess
import sys
import threading
import time

WIN = sys.platform == "win32"


class Covered(Exception):
    """The game can only be read from the screen, and another window is in front of it there."""


if WIN:
    import ctypes
    import msvcrt
    from ctypes import wintypes as w

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _adv = ctypes.WinDLL("advapi32", use_last_error=True)
    _k32.OpenProcess.argtypes, _k32.OpenProcess.restype = [w.DWORD, w.BOOL, w.DWORD], w.HANDLE
    _k32.CloseHandle.argtypes = [w.HANDLE]
    _k32.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    _k32.TerminateProcess.argtypes = [w.HANDLE, w.UINT]
    _k32.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    _k32.CreateJobObjectW.argtypes, _k32.CreateJobObjectW.restype = [ctypes.c_void_p, w.LPCWSTR], w.HANDLE
    _k32.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    _k32.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    _k32.WaitNamedPipeW.argtypes = [w.LPCWSTR, w.DWORD]
    _k32.GetCurrentProcess.restype = w.HANDLE
    _adv.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    _adv.GetTokenInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
    _adv.GetLengthSid.argtypes = [ctypes.c_void_p]

    # Python programs started from here write and read UTF-8 too, whatever the console's code page is
    os.environ.setdefault("PYTHONUTF8", "1")

    # the installed copy (packaging/windows): its text-reading models are inside, and the C++ runtime beside its Python
    # is for the downloaded programs too (llama.cpp, Piper): a fresh Windows has none
    _home = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(_home, "hf")):
        os.environ["HF_HUB_CACHE"] = os.path.join(_home, "hf")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["PATH"] = os.environ.get("PATH", "") + os.pathsep + os.path.join(_home, "python")

_SYNCHRONIZE, _QUERY, _TERMINATE = 0x100000, 0x1000, 0x1


# ------------------------------------------------------------------------------------------------------- folders
def folder(kind, win=WIN):
    """lenslate's own folder for "config", "data", "cache" or "state". The XDG variables win on Windows too (tests, a
    second set-up); otherwise settings go to the roaming profile and everything big stays on this PC."""
    xdg = os.environ.get("XDG_%s_HOME" % kind.upper())
    if xdg:
        return os.path.join(xdg, "lenslate")
    home = os.path.expanduser("~")
    if win:
        roaming = os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
        local = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local"), "lenslate")
        return {"config": os.path.join(roaming, "lenslate"), "data": local, "cache": os.path.join(local, "cache"),
                "state": os.path.join(local, "state")}[kind]
    return os.path.join(home, {"config": ".config", "data": ".local/share", "cache": ".cache",
                               "state": ".local/state"}[kind], "lenslate")


def user_id():
    """Something that names this user on this PC (part of the command socket's name)."""
    if not WIN:
        return str(os.getuid())
    sid = _token_sid(_k32.GetCurrentProcess())
    return "-".join(str(b) for b in sid[-4:]) if sid else os.environ.get("USERNAME", "user")


def socket_name(runtime):
    """The command socket: a path in the user's own runtime folder; on Windows a pipe name (pipes have no folder)."""
    if WIN:     # (the tests add a mark of their own: one name for every process would be the running lenslate's)
        return "lenslate-%s%s" % (user_id(), os.environ.get("LENSLATE_PIPE_MARK", ""))
    return os.path.join(runtime, "lenslate-%s" % user_id())


def answers(sock):
    """Does something listen on the command socket? (No Qt needed.)"""
    if WIN:
        if _k32.WaitNamedPipeW("\\\\.\\pipe\\" + sock, 50):
            return True
        return ctypes.get_last_error() in (121, 231)       # it exists, but every line to it is busy right now
    import socket
    with socket.socket(socket.AF_UNIX) as s:
        try:
            s.connect(sock)
        except OSError:
            return False
    return True


# --------------------------------------------------------------------------------------------------------- files
def lock(f, wait=True):
    """Lock an open file until it is closed. wait=False: OSError when another holder has it."""
    if not WIN:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        return
    while True:
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            if not wait:
                raise
            time.sleep(0.02)


def replace(src, dst, _os=os.replace, _sleep=time.sleep):
    """os.replace that waits a moment: Windows refuses while anybody (lenslate's other window, a virus scanner) has the
    file open."""
    for left in range(40, -1, -1):
        try:
            return _os(src, dst)
        except PermissionError:
            if not left:
                raise
            _sleep(0.025)


def read(path, _open=open, _sleep=time.sleep):
    """The file's bytes. Windows refuses for the moment in which another process puts a new version in place (replace):
    taken for a broken file, that would run lenslate on its default settings."""
    for left in range(40 if WIN else 0, -1, -1):
        try:
            with _open(path, "rb") as f:
                return f.read()
        except PermissionError:
            if not left:
                raise
            _sleep(0.025)


def private_dir(path):
    """Make a folder only this user can read. The user's profile on Windows already is that, and a mode would do harm
    there: Python 3.13 turns 0o700 into "only the owner", so a folder made by a lenslate that ran as administrator
    was closed to the normal one."""
    if WIN:
        os.makedirs(path, exist_ok=True)
    else:
        os.makedirs(path, mode=0o700, exist_ok=True)
        os.chmod(path, 0o700)       # also one an older version left open to others


def open_path(path):
    """Show a file or folder with the desktop's own program for it."""
    if WIN:
        try:
            os.startfile(path)  # noqa: S606
        except OSError:                     # no program is set for this kind of file (.toml on a new PC)
            subprocess.Popen(["notepad.exe", path])
    else:
        subprocess.Popen(["xdg-open", path])


# ----------------------------------------------------------------------------------------------------- processes
def hidden():
    """Popen / run arguments for a background program: Windows would open a console window for each."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if WIN else {}


def detached():
    """Popen arguments for a program that goes on when this one ends."""
    if WIN:
        return {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def _open(pid, access):
    return _k32.OpenProcess(access, False, int(pid))


def alive(pid):
    """Does this process exist? (os.kill(pid, 0) only asks on Linux; on Windows it can end the process.)"""
    if not WIN:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            pass                 # it exists and is somebody else's
        return True
    h = _open(pid, _SYNCHRONIZE)
    if not h:
        return ctypes.get_last_error() == 5        # access denied: it exists and is somebody else's
    try:
        return _k32.WaitForSingleObject(h, 0) == 258      # WAIT_TIMEOUT: still running
    finally:
        _k32.CloseHandle(h)


def program(pid):
    """Windows: full path of a process's program, or ""."""
    if not WIN:
        return ""
    h = _open(pid, _QUERY)
    if not h:
        return ""
    try:
        n = w.DWORD(32768)
        buf = ctypes.create_unicode_buffer(n.value)
        return buf.value if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        _k32.CloseHandle(h)


def end(pid):
    """Ask a process to end (Windows has no asking for a program without windows: it is ended)."""
    if not WIN:
        os.kill(pid, 15)
        return
    h = _open(pid, _TERMINATE)
    if h:
        _k32.TerminateProcess(h, 1)
        _k32.CloseHandle(h)


_JOB = []
_JOB_LOCK = threading.Lock()


def tie(proc):
    """Windows: end this child when lenslate ends, however it ends (a job object the system closes with the process;
    on Linux the helpers see their input close, and the model runner has a watchdog)."""
    if not WIN:
        return
    with _JOB_LOCK:
        if not _JOB:
            class Basic(ctypes.Structure):
                _fields_ = [("t1", ctypes.c_int64), ("t2", ctypes.c_int64), ("flags", w.DWORD), ("a", ctypes.c_size_t),
                            ("b", ctypes.c_size_t), ("c", w.DWORD), ("d", ctypes.c_size_t), ("e", w.DWORD),
                            ("f", w.DWORD)]

            class Extended(ctypes.Structure):
                _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]
            job = _k32.CreateJobObjectW(None, None)
            info = Extended()
            info.basic.flags = 0x2000        # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            _k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
            _JOB.append(job)
        _k32.AssignProcessToJobObject(_JOB[0], int(proc._handle))


def _token_sid(process):
    """The user (SID bytes) a process runs as, or None."""
    token = w.HANDLE()
    if not _adv.OpenProcessToken(process, 8, ctypes.byref(token)):
        return None
    try:
        n = w.DWORD()
        _adv.GetTokenInformation(token, 1, None, 0, ctypes.byref(n))
        buf = ctypes.create_string_buffer(n.value)
        if not _adv.GetTokenInformation(token, 1, buf, n, ctypes.byref(n)):
            return None
        sid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
        return ctypes.string_at(sid, _adv.GetLengthSid(sid))
    finally:
        _k32.CloseHandle(token)


def mine(pid):
    """Windows: does this process run as the same user?"""
    h = _open(pid, _QUERY)
    if not h:
        return False
    try:
        sid = _token_sid(h)
        return sid is not None and sid == _token_sid(_k32.GetCurrentProcess())
    finally:
        _k32.CloseHandle(h)


def pids():
    """Windows: every process id."""
    psapi = ctypes.WinDLL("psapi")
    buf, n = (w.DWORD * 8192)(), w.DWORD()
    psapi.EnumProcesses(buf, ctypes.sizeof(buf), ctypes.byref(n))
    return [p for p in buf[:n.value // 4] if p]


def port_pid(port):
    """Windows: the process listening on a local TCP port (IPv4 or IPv6), or None."""
    ip = ctypes.WinDLL("iphlpapi")
    for family, width, at_port, at_pid in ((2, 6, 2, 5), (23, 14, 5, 13)):
        n = w.DWORD(0)
        ip.GetExtendedTcpTable(None, ctypes.byref(n), False, family, 3, 0)      # 3 = listening, with the owner
        for _ in range(4):                                                     # (the table can grow in between)
            buf = ctypes.create_string_buffer(n.value + 1024)
            n = w.DWORD(len(buf))
            if ip.GetExtendedTcpTable(buf, ctypes.byref(n), False, family, 3, 0) == 0:
                break
        else:
            continue
        cells = ctypes.cast(buf, ctypes.POINTER(w.DWORD))
        for row in range(cells[0]):
            at = 1 + row * width
            raw = cells[at + at_port] & 0xFFFF
            if ((raw & 0xFF) << 8 | raw >> 8) == port:
                return int(cells[at + at_pid])
    return None


def console():
    """Text output that cannot fail: a Russian or Japanese console has no arrow or emoji in its code page."""
    if WIN:
        for s in (sys.stdout, sys.stderr):
            if s is not None and hasattr(s, "reconfigure"):
                s.reconfigure(errors="replace")


def python(windowed=False):
    """The Python to start lenslate's own parts with: pythonw.exe has no console window."""
    if not WIN:
        return sys.executable
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe" if windowed else "python.exe")
    return exe if os.path.exists(exe) else sys.executable
