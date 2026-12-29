"""Platform layer: Linux keeps its kernel guarantees; the others get honest equivalents.

Linux paths use openat/renameat2/flock/rlimits. Windows has no dir_fd, /proc or
POSIX rlimits, so the same contracts are kept with path checks, mandatory byte
locks and Win32 queries. macOS has dir_fd and flock but no /proc: project paths are
checked as on Windows and process queries go through compat_macos. Everything here is
import-safe on every platform.
"""

import json
import locale
import os
import sys
import time
from pathlib import Path

WINDOWS = os.name == "nt"
MACOS = sys.platform == "darwin"
# Only /proc/self/fd lets SQLite and Arrow open a file below a pinned directory.
PINNED_DIRECTORIES = not (WINDOWS or MACOS)
# The same tested PyTorch release; macOS wheels have no CUDA twin, so no "+cpu" label.
TORCH_VERSION = "2.13.0" if MACOS else "2.13.0+cpu"
# Vosk 0.3.45 was never published for macOS (packaging/macos/requirements.txt).
VOSK_VERSION = "0.3.44" if MACOS else "0.3.45"

# Flags missing on Windows become no-ops; O_BINARY stops CRT newline translation.
O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
O_BINARY = getattr(os, "O_BINARY", 0)


def read_saved_json(path):
    """JSON of a saved result, also one that an early Windows preview package wrote.

    Those packages ran without UTF-8 mode, so the text is in the system code page. The
    caller has already checked the file's hash. New files are always UTF-8.
    """
    raw = Path(path).read_bytes()
    try:
        return json.loads(raw)
    except UnicodeDecodeError:
        return json.loads(raw.decode(locale.getencoding()))


def sync_dir(path):
    """Directory fsync; Windows cannot open directories as fds, NTFS journals metadata."""
    if WINDOWS:
        return
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def fsync_file(path):
    """Flush a closed file to disk; Windows FlushFileBuffers needs write access."""
    with open(path, "r+b" if WINDOWS else "rb") as stream:
        os.fsync(stream.fileno())


def lock_exclusive(fd):
    """Non-blocking exclusive lock. BlockingIOError when another process holds it."""
    if WINDOWS:
        import msvcrt

        position = os.lseek(fd, 0, os.SEEK_CUR)
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            # Lock a byte far beyond any marker so the lock file stays readable.
            os.lseek(fd, 1 << 30, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise BlockingIOError(*error.args) from error
        finally:
            os.lseek(fd, position, os.SEEK_SET)
        return
    import fcntl

    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def unlock(fd):
    if WINDOWS:
        import msvcrt

        position = os.lseek(fd, 0, os.SEEK_CUR)
        os.lseek(fd, 1 << 30, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        finally:
            os.lseek(fd, position, os.SEEK_SET)
        return
    import fcntl

    fcntl.flock(fd, fcntl.LOCK_UN)


def visible_cpus():
    if hasattr(os, "sched_getaffinity"):
        return sorted(os.sched_getaffinity(0))
    return list(range(os.cpu_count() or 1))


def restrict_cpus(count):
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, visible_cpus()[:count])


def physical_memory_bytes():
    if hasattr(os, "sysconf"):
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    import ctypes

    class MemoryStatus(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_ulong),
            ("load", ctypes.c_ulong),
            ("total_physical", ctypes.c_ulonglong),
            ("available_physical", ctypes.c_ulonglong),
            ("total_page", ctypes.c_ulonglong),
            ("available_page", ctypes.c_ulonglong),
            ("total_virtual", ctypes.c_ulonglong),
            ("available_virtual", ctypes.c_ulonglong),
            ("available_extended", ctypes.c_ulonglong),
        ]

    status = MemoryStatus()
    status.length = ctypes.sizeof(MemoryStatus)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return 0
    return int(status.total_physical)


def _windows_process_handle(pid, access):
    import ctypes

    return ctypes.windll.kernel32.OpenProcess(access, False, int(pid))


def rss_bytes(pid):
    """Resident memory of pid; 0 when unknown."""
    if MACOS:
        from veri_ufku import compat_macos

        return compat_macos.rss_bytes(pid)
    if not WINDOWS:
        try:
            with open(f"/proc/{pid}/statm") as stream:
                return int(stream.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
        except (OSError, ValueError, IndexError):
            return 0
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    handle = _windows_process_handle(pid, 0x1000 | 0x0010)
    if not handle:
        return 0
    try:
        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            handle, ctypes.byref(counters), counters.cb
        ):
            return 0
        return int(counters.WorkingSetSize)
    except (OSError, AttributeError):
        return 0
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def peak_rss_bytes():
    if WINDOWS:
        return rss_bytes(os.getpid())
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if MACOS else peak * 1024  # bytes on macOS, KiB on Linux


def windows_process_children():
    """parent pid -> child pids, from one Toolhelp snapshot."""
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", ctypes.c_wchar * 260),
        ]

    kernel = ctypes.windll.kernel32
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snapshot = kernel.CreateToolhelp32Snapshot(0x2, 0)
    children = {}
    if not snapshot or snapshot == wintypes.HANDLE(-1).value:
        return children
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(Entry)
        ok = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            children.setdefault(int(entry.th32ParentProcessID), []).append(
                int(entry.th32ProcessID)
            )
            ok = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    return children


def process_creation_time(pid):
    """Stable identity against PID reuse: creation FILETIME, or None."""
    import ctypes
    from ctypes import wintypes

    handle = _windows_process_handle(pid, 0x1000)
    if not handle:
        return None
    try:
        times = [wintypes.FILETIME() for _ in range(4)]
        if not ctypes.windll.kernel32.GetProcessTimes(
            handle, *(ctypes.byref(t) for t in times)
        ):
            return None
        return str((times[0].dwHighDateTime << 32) | times[0].dwLowDateTime)
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def kill_pid(pid):
    """Forceful termination of one process (SIGKILL / TerminateProcess)."""
    if WINDOWS:
        import ctypes

        handle = _windows_process_handle(pid, 0x0001)
        if handle:
            try:
                ctypes.windll.kernel32.TerminateProcess(handle, 1)
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        return
    import signal

    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def pid_alive(pid):
    """True for a live (or unknowable) pid. Never signals: os.kill(pid, 0) kills on Windows."""
    if WINDOWS:
        import ctypes

        handle = _windows_process_handle(pid, 0x1000)
        if not handle:
            # Access denied means it exists; invalid parameter means it is gone.
            return ctypes.GetLastError() == 5
        try:
            code = ctypes.c_ulong()
            ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            return code.value == 259  # STILL_ACTIVE
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def boot_identity():
    """Per-boot identifier used to tell a stale lock from a live one."""
    if MACOS:
        from veri_ufku import compat_macos

        return compat_macos.boot_identity()
    if not WINDOWS:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    import ctypes

    ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong
    uptime = ctypes.windll.kernel32.GetTickCount64() / 1000
    # Boot instant rounded to a minute: stable across the session, new after reboot.
    return f"win-{int((time.time() - uptime) // 60)}"


def windows_filesystem(path):
    import ctypes

    resolved = str(Path(path).resolve())
    volume = ctypes.create_unicode_buffer(261)
    if not ctypes.windll.kernel32.GetVolumePathNameW(resolved, volume, 261):
        return "unknown"
    name = ctypes.create_unicode_buffer(261)
    if not ctypes.windll.kernel32.GetVolumeInformationW(
        volume.value, None, 0, None, None, None, name, 261
    ):
        return "unknown"
    # Network shares report NTFS too; only fixed local drives are accepted.
    if ctypes.windll.kernel32.GetDriveTypeW(volume.value) != 3:
        return "remote"
    return name.value.lower()


def user_dirs():
    """config, state, cache, data roots.

    XDG on Linux, %APPDATA% on Windows, ~/Library on macOS.
    """
    home = Path.home()
    if MACOS:
        support = home / "Library" / "Application Support" / "veri_ufku"
        defaults = (
            support / "config",
            support / "state",
            home / "Library" / "Caches" / "veri_ufku",
            support / "data",
        )
    if WINDOWS:
        roaming = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
        local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
        defaults = (
            roaming / "veri_ufku",
            local / "veri_ufku" / "state",
            local / "veri_ufku" / "cache",
            local / "veri_ufku" / "data",
        )
    if WINDOWS or MACOS:
        # An explicit XDG_*_HOME still wins (isolated tests, portable setups).
        return tuple(
            Path(os.environ[name]) / "veri_ufku" if os.environ.get(name) else default
            for name, default in zip(
                (
                    "XDG_CONFIG_HOME",
                    "XDG_STATE_HOME",
                    "XDG_CACHE_HOME",
                    "XDG_DATA_HOME",
                ),
                defaults,
            )
        )
    return (
        Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "veri_ufku",
        Path(os.environ.get("XDG_STATE_HOME", home / ".local/state")) / "veri_ufku",
        Path(os.environ.get("XDG_CACHE_HOME", home / ".cache")) / "veri_ufku",
        Path(os.environ.get("XDG_DATA_HOME", home / ".local/share")) / "veri_ufku",
    )


def ensure_utf8_mode(argv=None):
    """Windows code pages corrupt Turkish text; rerun once under UTF-8 mode.

    Returns an exit code when the child ran, None when no relaunch was needed.
    """
    if not WINDOWS or sys.flags.utf8_mode or getattr(sys, "frozen", False):
        return None
    if os.environ.get("VERI_UFKU_UTF8_RELAUNCH"):
        return None
    import subprocess

    env = dict(os.environ, PYTHONUTF8="1", VERI_UFKU_UTF8_RELAUNCH="1")
    args = list(sys.argv[1:] if argv is None else argv)
    return subprocess.call(
        [sys.executable, "-X", "utf8", "-m", "veri_ufku", *args], env=env
    )


def publish_exclusive(parent, name, write):
    """Write through a private temporary file, then hard-link it as name.

    The link never replaces an existing file. Linux pins the parent with an
    O_NOFOLLOW directory fd; Windows works on the already-resolved parent path.
    write(stream) fills the file and its return value is passed through.
    """
    import uuid

    temporary = "." + uuid.uuid4().hex + ".export"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | O_NOFOLLOW | O_BINARY
    if WINDOWS:
        parent = Path(parent)
        try:
            fd = os.open(parent / temporary, flags, 0o600)
            with os.fdopen(fd, "wb") as out:
                result = write(out)
                out.flush()
                os.fsync(out.fileno())
            os.link(parent / temporary, parent / name)
            return result
        finally:
            (parent / temporary).unlink(missing_ok=True)
    directory = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(temporary, flags, 0o600, dir_fd=directory)
        with os.fdopen(fd, "wb") as out:
            result = write(out)
            out.flush()
            os.fsync(out.fileno())
        os.link(
            temporary,
            name,
            src_dir_fd=directory,
            dst_dir_fd=directory,
            follow_symlinks=False,
        )
        os.fsync(directory)
        return result
    finally:
        try:
            os.unlink(temporary, dir_fd=directory)
        except FileNotFoundError:
            pass
        os.close(directory)
