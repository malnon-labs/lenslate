/* lenslate's own program for KDE's screenshot permission (~/.local/libexec/lenslate/lenslate-python).
 *
 * KWin lets a program capture windows when a desktop file names it. A copy of Python named there gave that permission
 * to any script run with the copy. This loads the system's libpython and runs lenslate.py, whatever it is asked:
 * every argument goes to lenslate. It does not stop a program that is set on it (LD_PRELOAD, editing lenslate's files,
 * or writing a desktop file for itself); it stops the permission being there for the taking.
 *
 * Built by build-launcher.sh, which gives LENSLATE_PYTHON, LENSLATE_SCRIPT and LENSLATE_LIBPYTHON.
 */
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    void *python = dlopen(LENSLATE_LIBPYTHON, RTLD_NOW | RTLD_GLOBAL);
    int (*run)(int, char **) = python ? (int (*)(int, char **))dlsym(python, "Py_BytesMain") : NULL;
    char **args = calloc((size_t)argc + 5, sizeof *args);
    int n = 0, i = 1;

    if (!run || !args) {
        fprintf(stderr, "lenslate: cannot start Python: %s\n", run ? "out of memory" : dlerror());
        return 127;
    }
    args[n++] = LENSLATE_PYTHON;        /* sys.executable: what lenslate starts its other scripts with */
    args[n++] = "-E";                   /* no PYTHONPATH, PYTHONSTARTUP ... */
    args[n++] = "-s";                   /* no user site-packages */
    args[n++] = LENSLATE_SCRIPT;
    if (i < argc && strcmp(argv[i], LENSLATE_SCRIPT) == 0)      /* called like a Python: lenslate-python lenslate.py */
        i++;
    while (i < argc)
        args[n++] = argv[i++];
    return run(n, args);
}
