"""Build step: read which DLLs every .dll / .pyd / .exe of the bundle asks for, and fail when one is neither in the
bundle nor part of Windows itself (a fresh PC has no C++ runtime: it works on the build PC and nowhere else).
usage: imports.py FOLDER"""
import os
import struct
import sys

# in System32 of every Windows 10 and 11
WINDOWS = set("""advapi32 authz avicap32 avrt bcrypt bcryptprimitives cfgmgr32 combase comctl32 comdlg32 crypt32 cryptbase d2d1 d3d10 d3d10_1
d3d11 d3d12 d3d9 d3dcompiler_47 dbgeng dbghelp dcomp dnsapi dwmapi dwrite dxcore dxgi dxva2 evr gdi32 gdiplus hid icuuc imagehlp imm32 iphlpapi
kernel32 ksuser mscms mf mfplat mfreadwrite mpr msi msimg32 msvcrt mswsock ncrypt netapi32 normaliz ntdll ole32 oleacc oleaut32 odbc32
opengl32 pdh powrprof propsys psapi rpcrt4 rstrtmgr secur32 setupapi shcore shell32 shlwapi synchronization
uiautomationcore user32 userenv usp10 uxtheme version winhttp wininet winmm winspool.drv wintrust wldap32 ws2_32
wsock32 wtsapi32 ucrtbase directml vulkan-1""".split())


def imports(path):
    """The DLL names in a program's import table (not the delayed ones: those may be missing)."""
    with open(path, "rb") as f:
        b = f.read()
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    if b[:2] != b"MZ" or b[pe:pe + 4] != b"PE\0\0":
        return []
    count, opt_size = struct.unpack_from("<H", b, pe + 6)[0], struct.unpack_from("<H", b, pe + 20)[0]
    opt = pe + 24
    plus = struct.unpack_from("<H", b, opt)[0] == 0x20B
    table = struct.unpack_from("<I", b, opt + (112 if plus else 96) + 8)[0]
    sections = [struct.unpack_from("<IIII", b, opt + opt_size + 40 * i + 8) for i in range(count)]

    def at(rva):
        for size, start, raw, where in sections:
            if start <= rva < start + max(size, raw):
                return where + rva - start
        return None
    out, p = [], at(table) if table else None
    while p is not None:
        name = struct.unpack_from("<I", b, p + 12)[0]
        if not name:
            break
        n = at(name)
        out.append(b[n:b.index(b"\0", n)].decode("ascii", "replace").lower())
        p += 20
    return out


def missing(root):
    files = [os.path.join(d, f) for d, _s, names in os.walk(root) for f in names if f.lower().endswith((".dll", ".pyd", ".exe"))]
    have = {os.path.basename(f).lower() for f in files}
    beside = {f.lower() for f in os.listdir(root)}
    out = {}
    for f in files:
        near = {n.lower() for n in os.listdir(os.path.dirname(f))} | beside
        for dll in imports(f):
            stem = dll[:-4] if dll.endswith(".dll") else dll
            if stem in WINDOWS or stem.startswith(("api-ms-win-", "ext-ms-")) or dll in near:
                continue
            # packages with a "<name>.libs" folder add it to the search themselves; Qt's plugins find PySide6's folder.
            # The C++ runtime must be beside the file or beside python.exe: any other copy is not looked for
            if dll in have and not dll.startswith(("msvcp140.", "msvcp140_", "vcruntime140")):
                continue
            out.setdefault(dll, []).append(os.path.relpath(f, root))
    return out


if __name__ == "__main__":
    bad = missing(sys.argv[1])
    for dll, users in sorted(bad.items()):
        print("missing %s, needed by %s%s" % (dll, ", ".join(users[:3]), " and %d more" % (len(users) - 3) if len(users) > 3 else ""))
    print("%d missing" % len(bad))
    sys.exit(bool(bad))
