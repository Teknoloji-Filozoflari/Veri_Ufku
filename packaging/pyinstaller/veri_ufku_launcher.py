"""PyInstaller (Windows and Linux) entry point for Veri_Ufku.

The frozen executable also stands in for "python": spawn workers re-enter via
freeze_support, and the code-cell kernel calls `<exe> -I -u -c SOURCE ARGS`.
"""

import multiprocessing
import sys


def _python_c():
    """Emulate `python -I -u -c SOURCE ...` for the disposable code kernel."""
    args = sys.argv[1:]
    while args and args[0] in ("-I", "-u"):
        args.pop(0)
    if len(args) < 2 or args[0] != "-c":
        return False
    source = args[1]
    sys.argv = ["-c", *args[2:]]
    if sys.stdout is not None:
        sys.stdout.reconfigure(line_buffering=True)
    exec(compile(source, "<string>", "exec"), {"__name__": "__main__"})
    return True


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if "-c" in sys.argv[1:4] and _python_c():
        sys.exit(0)
    from veri_ufku.app import main

    sys.exit(main())
