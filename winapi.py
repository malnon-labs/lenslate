"""Windows: find the game window and take its picture, global hotkeys, notifications (Win32 through ctypes, no package).

The window functions are the ones of x11.py, so lenslate.py uses either module the same way (`xb`). A window is its
HWND as a number; coordinates are physical pixels; geometry is the window's CONTENTS (without title bar and borders).
Every function returns None, False or "" when the window is gone.

Pictures: PrintWindow with PW_RENDERFULLCONTENT (the window's own picture, also when it is covered, never with cards in
it). Some games answer it with black; those are read from the screen, with lenslate's own windows left out of screen
pictures while that is needed (`exclude`). Why not something else: docs/adr/0003-windows-port.md.
"""
import ctypes
import os
import queue
import threading
import time
from ctypes import POINTER, byref, c_int, c_void_p, sizeof
from ctypes import wintypes as w

import plat

u32 = ctypes.WinDLL("user32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwm = ctypes.WinDLL("dwmapi")
sh32 = ctypes.WinDLL("shell32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDENUMPROC = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)


def _sig(fn, res, *args):
    fn.restype, fn.argtypes = res, list(args)


_sig(u32.GetForegroundWindow, w.HWND)
_sig(u32.GetAncestor, w.HWND, w.HWND, w.UINT)
_sig(u32.EnumWindows, w.BOOL, WNDENUMPROC, w.LPARAM)
_sig(u32.FindWindowExW, w.HWND, w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR)
_sig(u32.IsWindow, w.BOOL, w.HWND)
_sig(u32.IsWindowVisible, w.BOOL, w.HWND)
_sig(u32.IsIconic, w.BOOL, w.HWND)
_sig(u32.IsHungAppWindow, w.BOOL, w.HWND)
_sig(u32.GetClientRect, w.BOOL, w.HWND, POINTER(w.RECT))
_sig(u32.GetWindowRect, w.BOOL, w.HWND, POINTER(w.RECT))
_sig(u32.ClientToScreen, w.BOOL, w.HWND, POINTER(w.POINT))
_sig(u32.GetWindowTextW, c_int, w.HWND, w.LPWSTR, c_int)
_sig(u32.GetClassNameW, c_int, w.HWND, w.LPWSTR, c_int)
_sig(u32.GetWindowThreadProcessId, w.DWORD, w.HWND, POINTER(w.DWORD))
_sig(u32.GetWindowLongPtrW, LRESULT, w.HWND, c_int)
_sig(u32.SetWindowPos, w.BOOL, w.HWND, w.HWND, c_int, c_int, c_int, c_int, w.UINT)
_sig(u32.SetForegroundWindow, w.BOOL, w.HWND)
_sig(u32.GetCursorPos, w.BOOL, POINTER(w.POINT))
_sig(u32.SetWindowDisplayAffinity, w.BOOL, w.HWND, w.DWORD)
_sig(u32.PrintWindow, w.BOOL, w.HWND, w.HDC, w.UINT)
_sig(u32.GetDC, w.HDC, w.HWND)
_sig(u32.ReleaseDC, c_int, w.HWND, w.HDC)
_sig(u32.GetSystemMetrics, c_int, c_int)
_sig(u32.RegisterHotKey, w.BOOL, w.HWND, c_int, w.UINT, w.UINT)
_sig(u32.UnregisterHotKey, w.BOOL, w.HWND, c_int)
_sig(u32.DefWindowProcW, LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_sig(u32.CreateWindowExW, w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c_int, c_int, c_int, c_int, w.HWND, w.HMENU,
     w.HINSTANCE, c_void_p)
_sig(u32.PostMessageW, w.BOOL, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_sig(u32.GetMessageW, w.BOOL, POINTER(w.MSG), w.HWND, w.UINT, w.UINT)
_sig(u32.DispatchMessageW, LRESULT, POINTER(w.MSG))
_sig(u32.LoadImageW, w.HANDLE, w.HINSTANCE, w.LPCWSTR, w.UINT, c_int, c_int, w.UINT)
_sig(u32.LoadIconW, w.HANDLE, w.HINSTANCE, c_void_p)
_sig(g32.CreateCompatibleDC, w.HDC, w.HDC)
_sig(g32.CreateDIBSection, w.HBITMAP, w.HDC, c_void_p, w.UINT, POINTER(c_void_p), w.HANDLE, w.DWORD)
_sig(g32.SelectObject, w.HGDIOBJ, w.HDC, w.HGDIOBJ)
_sig(g32.DeleteObject, w.BOOL, w.HGDIOBJ)
_sig(g32.DeleteDC, w.BOOL, w.HDC)
_sig(g32.BitBlt, w.BOOL, w.HDC, c_int, c_int, c_int, c_int, w.HDC, c_int, c_int, w.DWORD)
_sig(g32.SetStretchBltMode, ctypes.c_int, w.HDC, ctypes.c_int)
_sig(g32.SetBrushOrgEx, w.BOOL, w.HDC, ctypes.c_int, ctypes.c_int, c_void_p)
_sig(g32.StretchDIBits, ctypes.c_int, w.HDC, *[ctypes.c_int] * 8, ctypes.c_char_p, c_void_p, w.UINT, w.DWORD)
_sig(u32.GetWindowDpiAwarenessContext, c_void_p, w.HWND)
_sig(u32.SetThreadDpiAwarenessContext, c_void_p, c_void_p)
_sig(k32.GetModuleHandleW, w.HMODULE, w.LPCWSTR)
_sig(dwm.DwmGetWindowAttribute, ctypes.c_long, w.HWND, w.DWORD, c_void_p, w.DWORD)

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_EX_TOPMOST, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x8, 0x20, 0x80, 0x08000000
# the desktop, the taskbar, the Start menu's and the input method's hosts: never what somebody means to translate
SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "NotifyIconOverflowWindow",
                 "TopLevelWindowForOverflowXamlIsland", "XamlExplorerHostIslandWindow", "IME", "MSCTFIME UI",
                 "ForegroundStaging", "MultitaskingViewFrame", "TaskListThumbnailWnd"}
SHELL_PROGRAMS = {"shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe", "textinputhost.exe",
                  "lockapp.exe"}
TOAST_PROGRAM = "shellexperiencehost.exe"


# ----------------------------------------------------------------------------------------------------- about a window
def _class(wid):
    buf = ctypes.create_unicode_buffer(256)
    return buf.value if u32.GetClassNameW(wid, buf, 256) else ""


def pid_of(wid):
    pid = w.DWORD()
    u32.GetWindowThreadProcessId(wid, byref(pid))
    return pid.value


_PROGRAMS = {}      # process id -> program file name (asked by every look at the window list)


def _program(wid):
    pid = pid_of(wid)
    if pid not in _PROGRAMS:
        if len(_PROGRAMS) > 500:
            _PROGRAMS.clear()
        _PROGRAMS[pid] = os.path.basename(plat.program(pid))
    return _PROGRAMS[pid]


def program(wid):
    """The full path of the program a window belongs to, or ""."""
    return plat.program(pid_of(wid)) or ""


def _cloaked(wid):
    """Windows keeps some windows "shown" but out of sight: other virtual desktops, suspended apps."""
    v = w.DWORD()
    return dwm.DwmGetWindowAttribute(wid, 14, byref(v), sizeof(v)) == 0 and v.value != 0


def _seen(wid):
    return bool(u32.IsWindowVisible(wid)) and not _cloaked(wid)


def hidden(wid):
    """Minimised, or on another virtual desktop."""
    return bool(u32.IsIconic(wid)) or not _seen(wid)


def background(wid):
    """The desktop, a taskbar, the Start menu: never the window somebody means to translate."""
    return _class(wid) in SHELL_CLASSES or _program(wid).lower() in SHELL_PROGRAMS


def _overlay(wid):
    """Something drawn over the game that is not a window to the player: lenslate's own (the bar on the cards covered the
    game for lenslate, so the cards went away, then the bar, then all came back, twice a second), and whatever clicks
    go through (a graphics driver's overlay)."""
    return wid in _OWN or bool(u32.GetWindowLongPtrW(wid, GWL_EXSTYLE) & WS_EX_TRANSPARENT)


def _windows():
    """Every top-level window, topmost first."""
    out = []

    def one(wid, _):
        out.append(wid)
        return True
    u32.EnumWindows(WNDENUMPROC(one), 0)
    return out


def stacking():
    """The windows a player can see and use, bottom to top."""
    out = []
    for wid in _windows():
        if not _seen(wid) or u32.IsIconic(wid) or _overlay(wid) or background(wid):
            continue
        g = geometry(wid)
        if g is not None and g[2] > 1 and g[3] > 1:
            out.append(wid)
    out.reverse()
    return out


def active_window():
    """The focused top-level window, or None (the desktop, the taskbar)."""
    wid = u32.GetForegroundWindow()
    if not wid:
        return None
    wid = u32.GetAncestor(wid, 2) or wid
    return None if background(wid) else wid


def exists(wid):
    """Still there, also when minimised."""
    return bool(u32.IsWindow(wid))


def geometry(wid):
    """(x, y, w, h) of the window's contents on the screen, or None if it is gone or minimised."""
    g = _client(wid)
    page = _page(wid) if g else None
    p = _client(page) if page else None
    if p:
        x, y = max(p[0], g[0]), max(p[1], g[1])
        p = x, y, min(p[0] + p[2], g[0] + g[2]) - x, min(p[1] + p[3], g[1] + g[3]) - y
        _PAGES[wid] = g[2:], (x - g[0], y - g[1], p[2], p[3])
        return p
    size, at = _PAGES.get(wid, (None, None))
    if g and size == g[2:] and _class(wid).startswith("Chrome_WidgetWin_"):
        return g[0] + at[0], g[1] + at[1], at[2], at[3]
    return g


_PAGES = {}     # window: (its size, where its page is). Chromium takes the page's window away while another one covers it


def _page(wid):
    """The page inside a Chromium window (RPG Maker MV/MZ, Electron games, browsers), or None: such a window draws its
    own title bar as part of its contents, and the game's name was read and translated all the time."""
    if not _class(wid).startswith("Chrome_WidgetWin_"):
        return None
    best, size, child = None, 0, None
    while True:
        child = u32.FindWindowExW(wid, child, "Chrome_RenderWidgetHostHWND", None)
        if not child:
            return best
        g = _client(child) if u32.IsWindowVisible(child) else None        # (a hidden one: another tab)
        if g and g[2] * g[3] > size:
            best, size = child, g[2] * g[3]


def _cut(got, x, y, width, height):
    """That part of a picture."""
    data, _w, h, line = got
    if x < 0 or y < 0 or (x + width) * 4 > line or y + height > h:
        return None
    return b"".join(data[r * line + x * 4:r * line + (x + width) * 4] for r in range(y, y + height)), width, height, width * 4


def _client(wid):
    r, p = w.RECT(), w.POINT()
    if u32.IsIconic(wid) or not u32.GetClientRect(wid, byref(r)) or not u32.ClientToScreen(wid, byref(p)):
        return None
    return p.x, p.y, r.right, r.bottom


def frame(wid):
    """(x, y, w, h) of what the window covers, title bar included, without the see-through resize borders."""
    r = w.RECT()
    if dwm.DwmGetWindowAttribute(wid, 9, byref(r), sizeof(r)) != 0 and not u32.GetWindowRect(wid, byref(r)):
        return None
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def window_class(wid):
    """The program's file name (games are told apart by it, as with Wine on Linux)."""
    return _program(wid) or _class(wid)


def title(wid):
    buf = ctypes.create_unicode_buffer(512)
    u32.GetWindowTextW(wid, buf, 512)
    return buf.value.strip()


def windows_above(wid):
    """(x, y, w, h) of what is on screen in front of a window (menus included; not the taskbar, notifications or
    click-through overlays)."""
    out = []
    for other in _windows():
        if other == wid:
            return out
        if _seen(other) and not u32.IsIconic(other) and not _overlay(other) and not background(other) \
                and pid_of(other) != 0:
            g = frame(other)
            if g is not None and g[2] > 1 and g[3] > 1:
                out.append(g)
    return []          # the window is gone


def notification_rects():
    """Windows' own notifications (toasts) on screen now."""
    out, wid = [], None
    while True:        # (EnumWindows leaves these windows out; asking for their class finds them)
        wid = u32.FindWindowExW(None, wid, "Windows.UI.Core.CoreWindow", None)
        if not wid:
            break
        if _seen(wid) and _program(wid).lower() == TOAST_PROGRAM:
            g = frame(wid)
            if g is not None and g[2] > 1 and g[3] > 1:
                out.append(g)
    return out


def pointer():
    p = w.POINT()
    return (p.x, p.y) if u32.GetCursorPos(byref(p)) else None


def compositing():
    return True        # always, since Windows 8


def raise_window(wid):
    """On top of the others again, without taking the focus."""
    u32.SetWindowPos(wid, w.HWND(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x200)   # NOSIZE NOMOVE NOACTIVATE NOOWNERZORDER


def allow_focus():
    """Let another of lenslate's processes take the focus for the window it opens now."""
    u32.AllowSetForegroundWindow(w.DWORD(0xFFFFFFFF))


def focus_window(wid):
    u32.SetForegroundWindow(wid)


# ------------------------------------------------------------------------------------------------------------ pictures
class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("w", w.LONG), ("h", w.LONG), ("planes", w.WORD), ("bits", w.WORD),
                ("compression", w.DWORD), ("image", w.DWORD), ("xppm", w.LONG), ("yppm", w.LONG), ("used", w.DWORD),
                ("important", w.DWORD), ("colors", w.DWORD * 3)]


def _draw(width, height, paint):
    """(bytes BGRX, width, height, bytes per line) of what paint(dc) draws, or None."""
    if width < 1 or height < 1:
        return None
    dc = g32.CreateCompatibleDC(None)
    if not dc:
        return None
    info = _BITMAPINFO(size=40, w=width, h=-height, planes=1, bits=32)
    bits = c_void_p()
    bmp = g32.CreateDIBSection(dc, byref(info), 0, byref(bits), None, 0)
    try:
        if not bmp:
            return None
        old = g32.SelectObject(dc, bmp)
        ok = paint(dc)
        g32.GdiFlush()
        data = ctypes.string_at(bits, width * height * 4) if ok else None
        g32.SelectObject(dc, old)
        return (data, width, height, width * 4) if data is not None else None
    finally:
        if bmp:
            g32.DeleteObject(bmp)
        g32.DeleteDC(dc)


def grab_screen(x, y, width, height):
    """What is on the screen there (lenslate's cards too, unless they are excluded)."""
    src = u32.GetDC(None)
    if not src:
        return None
    try:
        return _draw(width, height, lambda dc: g32.BitBlt(dc, 0, 0, width, height, src, x, y, 0x00CC0020 | 0x40000000))
    finally:
        u32.ReleaseDC(None, src)


def grab_root():
    """The whole desktop, all monitors."""
    m = u32.GetSystemMetrics
    return grab_screen(m(76), m(77), m(78), m(79))


def blank(got):
    """The picture is one flat colour (a game that draws past PrintWindow): looks at every 97th pixel."""
    data = got[0]
    first = data[:3]
    step = 4 * 97
    return all(data[i:i + 3] == first for i in range(0, len(data) - 3, step))


_FROM_SCREEN = {}     # (window, its process) -> only the screen has its picture (True; "refused": it gives lenslate none), or it gives its own (False)


def _own_size(wid):
    """(w, h) of the contents as the program itself counts them. A program that knows nothing of display scaling draws
    small and Windows enlarges it on the screen: PrintWindow gives the small picture."""
    before = u32.SetThreadDpiAwarenessContext(u32.GetWindowDpiAwarenessContext(wid))
    if not before:
        return None
    try:
        r = w.RECT()
        return (r.right, r.bottom) if u32.GetClientRect(wid, byref(r)) and r.right > 0 and r.bottom > 0 else None
    finally:
        u32.SetThreadDpiAwarenessContext(before)


def _stretch(got, width, height):
    """The picture in another size."""
    data, gw, gh, _line = got
    info = _BITMAPINFO(size=40, w=gw, h=-gh, planes=1, bits=32)

    def paint(dc):
        g32.SetStretchBltMode(dc, 4)      # HALFTONE
        g32.SetBrushOrgEx(dc, 0, 0, None)
        return g32.StretchDIBits(dc, 0, 0, width, height, 0, 0, gw, gh, data, byref(info), 0, 0x00CC0020)
    return _draw(width, height, paint)


_DENIED = [False]     # the last PrintWindow was refused: "access denied"


def print_window(wid):
    """The window's own picture (contents only), whatever covers it, or None."""
    _DENIED[0] = False
    g, part = _client(wid), geometry(wid)
    if g is None or part is None or u32.IsHungAppWindow(wid):       # (a hung program would hang the call too)
        return None
    own = _own_size(wid) or g[2:]

    def paint(dc):
        ctypes.set_last_error(0)
        ok = u32.PrintWindow(wid, dc, 1 | 2)            # PW_CLIENTONLY | PW_RENDERFULLCONTENT
        _DENIED[0] = not ok and ctypes.get_last_error() == 5
        return ok
    got = _draw(own[0], own[1], paint)
    if got is not None and own != g[2:]:
        got = _stretch(got, g[2], g[3])
    return got if got is None or part == g else _cut(got, part[0] - g[0], part[1] - g[1], part[2], part[3])


def needs_screen(wid):
    """This window can only be read from the screen (known after the first grab_window)."""
    return bool(_FROM_SCREEN.get((wid, pid_of(wid))))


def _remember(wid, screen):
    if len(_FROM_SCREEN) > 200:
        _FROM_SCREEN.clear()
    _FROM_SCREEN[wid, pid_of(wid)] = screen


def _in_front(wid, area):
    """Another window covers part of the area, or the window itself is not on this desktop."""
    x, y, width, height = area
    return hidden(wid) or any(ox < x + width and x < ox + ow and oy < y + height and y < oy + oh
                              for ox, oy, ow, oh in windows_above(wid))


def grab_window(wid):
    """The window's picture: its own, or for a game that gives none, its place on the screen - only while nothing is in
    front of it (else plat.Covered), and with lenslate's own windows left out. None when there is no picture."""
    known, got = _FROM_SCREEN.get((wid, pid_of(wid))), None
    if known is not True:
        got = print_window(wid)
        if got is None:
            # refused: its program runs as administrator and lenslate does not. Asked again every time (it costs little):
            # nothing says that it stays so. (A message sent to it is no test: Windows lets WM_NULL through, 2026-12-22)
            if not _DENIED[0]:
                return None
            if known is False:
                raise plat.Covered()         # it gave its picture before (the lock screen, an administrator question?)
            _remember(wid, "refused")
            known = "refused"
        elif not blank(got):
            _remember(wid, False)
            if _EXCLUDED[0]:                 # the game before this one needed it
                exclude(False)
            return got
        elif known is False:
            return got
        # empty: a loading screen that really is black, or a game that never answers? The screen knows.
    g = geometry(wid)
    if g is None:
        return None
    if _in_front(wid, g):
        if known:
            raise plat.Covered()             # it would be read as part of the game
        return got
    if _OWN and not _EXCLUDED[0]:
        exclude(True)
        time.sleep(0.05)               # the next picture of the desktop has to be composed without the cards
    seen = grab_screen(*g)
    if not known and seen is not None and not blank(seen):
        _remember(wid, True)
    if not needs_screen(wid):
        exclude(False)
    return seen


_OWN = []                  # lenslate's windows over the game (own_window)
_EXCLUDED = [False]


def own_window(wid):
    """One of lenslate's windows over the game: left out of screen pictures while a game has to be read that way."""
    if wid not in _OWN:
        _OWN.append(wid)
    u32.SetWindowDisplayAffinity(wid, 0x11 if _EXCLUDED[0] else 0)


def exclude(on):
    """Leave lenslate's windows out of every picture of the screen (Windows 10 2004+). Not always on: the player's own
    screenshots and recordings would miss the cards too. Returns True when Windows took it for all of them."""
    _EXCLUDED[0] = bool(on)
    ok = True
    for wid in list(_OWN):
        if not u32.IsWindow(wid):
            _OWN.remove(wid)
        elif not u32.SetWindowDisplayAffinity(wid, 0x11 if on else 0):      # WDA_EXCLUDEFROMCAPTURE
            ok = False
    return ok


# ------------------------------------------------------------------------------------ a hidden window with its own thread
class _NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("wnd", w.HWND), ("id", w.UINT), ("flags", w.UINT), ("message", w.UINT),
                ("icon", w.HICON), ("tip", w.WCHAR * 128), ("state", w.DWORD), ("mask", w.DWORD),
                ("info", w.WCHAR * 256), ("version", w.UINT), ("title", w.WCHAR * 64), ("info_flags", w.DWORD),
                ("guid", ctypes.c_byte * 16), ("balloon", w.HICON)]


_sig(sh32.Shell_NotifyIconW, w.BOOL, w.DWORD, POINTER(_NOTIFYICONDATA))


class _WNDCLASS(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("proc", WNDPROC), ("a", c_int), ("b", c_int), ("inst", w.HINSTANCE),
                ("icon", w.HICON), ("cursor", w.HANDLE), ("brush", w.HBRUSH), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


_sig(u32.RegisterClassW, w.ATOM, POINTER(_WNDCLASS))

WM_HOTKEY, WM_CALL = 0x312, 0x8001


class Messages:
    """A thread with a hidden window: hotkeys arrive there and notifications belong to it. Work for it goes through
    call(), because Windows ties both to the thread that asked."""

    def __init__(self):
        self.wnd = None
        self.jobs = queue.Queue()
        self.on_hotkey = None
        ready = threading.Event()
        threading.Thread(target=self._run, args=(ready,), daemon=True, name="lenslate-messages").start()
        ready.wait(5)

    def _run(self, ready):
        self._proc = WNDPROC(self._message)              # kept: Windows calls it as long as the window lives
        inst = k32.GetModuleHandleW(None)
        cls = _WNDCLASS(proc=self._proc, inst=inst, name="LenslateMessages")
        u32.RegisterClassW(byref(cls))
        self.wnd = u32.CreateWindowExW(0, "LenslateMessages", "lenslate", 0, 0, 0, 0, 0, None, None, inst, None)
        ready.set()
        msg = w.MSG()
        while u32.GetMessageW(byref(msg), None, 0, 0) > 0:
            u32.DispatchMessageW(byref(msg))

    def _message(self, wnd, msg, wp, lp):
        try:
            if msg == WM_HOTKEY and self.on_hotkey is not None:
                self.on_hotkey(int(wp))
                return 0
            if msg == WM_CALL:
                fn, done, out = self.jobs.get_nowait()
                try:
                    out.append(fn())
                finally:
                    done.set()
                return 0
        except Exception:  # noqa: BLE001 - an error must not travel into Windows' own code
            return 0
        return u32.DefWindowProcW(wnd, msg, wp, lp)

    def call(self, fn, timeout=3):
        done, out = threading.Event(), []
        self.jobs.put((fn, done, out))
        u32.PostMessageW(self.wnd, WM_CALL, 0, 0)
        done.wait(timeout)
        return out[0] if out else None


_MESSAGES = []
_MESSAGES_LOCK = threading.Lock()


def messages():
    with _MESSAGES_LOCK:
        if not _MESSAGES:
            _MESSAGES.append(Messages())
        return _MESSAGES[0]


# ------------------------------------------------------------------------------------------------------- hotkeys
_VK = {"Space": 0x20, "PgUp": 0x21, "PgDown": 0x22, "End": 0x23, "Home": 0x24, "Left": 0x25, "Up": 0x26, "Right": 0x27,
       "Down": 0x28, "Print": 0x2C, "Ins": 0x2D, "Insert": 0x2D, "Del": 0x2E, "Delete": 0x2E, "Backspace": 0x08,
       "Tab": 0x09, "Return": 0x0D, "Enter": 0x0D, "Esc": 0x1B, "Pause": 0x13, ";": 0xBA, "=": 0xBB, ",": 0xBC,
       "-": 0xBD, ".": 0xBE, "/": 0xBF, "`": 0xC0, "[": 0xDB, "\\": 0xDC, "]": 0xDD, "'": 0xDE}
_MODS = {"Alt": 1, "Ctrl": 2, "Shift": 4, "Super": 8, "Meta": 8}


def key_code(mods, key):
    """(modifier bits, virtual key) for RegisterHotKey, or None for a key Windows has no code for here."""
    if len(key) == 1 and key.upper().isascii() and key.isalnum():
        vk = ord(key.upper())
    elif key[:1] == "F" and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x6F + int(key[1:])
    else:
        vk = _VK.get(key)
    if vk is None or any(m not in _MODS for m in mods):
        return None
    return sum(_MODS[m] for m in set(mods)), vk


def key_free(mods, key):
    """No other program holds this hotkey (tried by taking it for a moment)."""
    code = key_code(mods, key)
    if code is None:
        return False

    def attempt():
        wnd = messages().wnd
        if not u32.RegisterHotKey(wnd, 0x3FFF, code[0] | 0x4000, code[1]):
            return False
        u32.UnregisterHotKey(wnd, 0x3FFF)
        return True
    return bool(messages().call(attempt))


class Hotkeys:
    """Holds global hotkeys while this process runs. want({action: (mods, key)}) replaces them; pressed(action) is called
    on another thread. A key somebody else holds (also lenslate's other process) is tried again with every want()."""

    def __init__(self, pressed):
        self.pressed = pressed
        self.have = {}           # action -> (mods, key)
        self.ids = {}            # number given to Windows -> action
        self.next = 1
        messages().on_hotkey = lambda n: self.ids.get(n) and self.pressed(self.ids[n])

    def want(self, keys):
        """Returns the actions whose key could not be taken."""
        def work():
            wnd = messages().wnd
            for n, action in list(self.ids.items()):
                if keys.get(action) != self.have.get(action):
                    u32.UnregisterHotKey(wnd, n)
                    del self.ids[n]
                    self.have.pop(action, None)
            failed = []
            for action, combo in keys.items():
                if action in self.have or not combo:
                    continue
                code = key_code(*combo)
                if code is not None and u32.RegisterHotKey(wnd, self.next, code[0] | 0x4000, code[1]):   # no repeat
                    self.ids[self.next] = action
                    self.have[action] = combo
                    self.next = self.next % 0x3000 + 1
                else:
                    failed.append(action)
            return failed
        got = messages().call(work)
        return list(keys) if got is None else got


# ------------------------------------------------------------------------------------------------- notifications
_NOTE = [0]


_ICONS = {}


def notify(text, heading="lenslate", icon=None, seconds=6):
    """A notification in the corner (a tray icon that stays only as long as its message)."""
    m = messages()

    def data():
        d = _NOTIFYICONDATA(wnd=m.wnd, id=77)
        d.size = sizeof(d)
        return d

    def show():
        d = data()
        d.flags = 0x2 | 0x4 | 0x10           # icon, tip, message
        path = icon or os.path.join(os.path.dirname(os.path.abspath(__file__)), "packaging", "lenslate.ico")
        if path not in _ICONS:               # (loaded once: each load is a handle to give back)
            _ICONS[path] = u32.LoadImageW(None, path, 1, 0, 0, 0x10 | 0x40) if os.path.exists(path) else None
        d.icon = _ICONS[path] or u32.LoadIconW(None, 32512)
        d.balloon = d.icon
        d.tip, d.title, d.info = "lenslate", heading[:63], text[:255]
        d.info_flags = 0x4 | 0x20 | 0x10     # our own icon, in the large size (refused without saying so), no sound
        return bool(sh32.Shell_NotifyIconW(1 if _NOTE[0] else 0, byref(d)) or sh32.Shell_NotifyIconW(0, byref(d)))

    def hide(mine):
        if _NOTE[0] == mine:
            sh32.Shell_NotifyIconW(2, byref(data()))
            _NOTE[0] = 0
    ok = m.call(show)
    if ok:
        _NOTE[0] = mine = time.monotonic_ns()
        t = threading.Timer(seconds, lambda: m.call(lambda: hide(mine)))
        t.daemon = True
        t.start()
    return bool(ok)


def app_id(name="malnon-labs.lenslate"):
    """Taskbar and notifications call the program lenslate, not Python."""
    try:
        sh32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(name))
    except (OSError, AttributeError):
        pass


# ------------------------------------------------------------------------------------------------- this PC's hardware
def memory_gb():
    """(total, available) in GB."""
    class Status(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("load", w.DWORD), ("total", ctypes.c_uint64), ("free", ctypes.c_uint64),
                    ("rest", ctypes.c_uint64 * 5)]
    s = Status()
    s.size = sizeof(s)
    return (s.total / 2 ** 30, s.free / 2 ** 30) if k32.GlobalMemoryStatusEx(byref(s)) else (0.0, 0.0)


def cpu_name():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except OSError:
        return None


def cpu_times():
    """(idle, total) of all processors together, for a usage meter."""
    idle, kernel, user = w.FILETIME(), w.FILETIME(), w.FILETIME()
    k32.GetSystemTimes(byref(idle), byref(kernel), byref(user))
    i, k, u = ((t.dwHighDateTime << 32) + t.dwLowDateTime for t in (idle, kernel, user))
    return i, k + u            # (the kernel time includes the idle time)


def graphics():
    """[(vendor id "0x1002", name, memory in MB)] of the graphics cards, from the drivers' registry entries."""
    import winreg
    out = []
    root = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    for n in range(20):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, "%s\\%04d" % (root, n)) as k:
                name = winreg.QueryValueEx(k, "DriverDesc")[0]
                ident = str(winreg.QueryValueEx(k, "MatchingDeviceId")[0]).lower()
                try:
                    size = winreg.QueryValueEx(k, "HardwareInformation.qwMemorySize")[0]
                except OSError:
                    size = 0
        except OSError:
            continue
        if "ven_" in ident:                  # (not remote-desktop and virtual displays)
            out.append(("0x" + ident.split("ven_", 1)[1][:4], name, int(size) // 2 ** 20))
    return list(dict.fromkeys(out))
