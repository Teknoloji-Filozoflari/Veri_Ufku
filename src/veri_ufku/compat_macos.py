"""macOS equivalents of the Linux /proc, mountinfo and renameat2 queries.

Only ``compat`` and the modules it serves call this, and only on macOS. Every
function uses the public libSystem/libproc interface through ctypes, so nothing
extra has to be installed.
"""

import ctypes
import errno
import os

RENAME_EXCL = 0x4
MNT_LOCAL = 0x1000


class _StatFs(ctypes.Structure):
    _fields_ = [
        ("f_bsize", ctypes.c_uint32),
        ("f_iosize", ctypes.c_int32),
        ("f_blocks", ctypes.c_uint64),
        ("f_bfree", ctypes.c_uint64),
        ("f_bavail", ctypes.c_uint64),
        ("f_files", ctypes.c_uint64),
        ("f_ffree", ctypes.c_uint64),
        ("f_fsid", ctypes.c_int32 * 2),
        ("f_owner", ctypes.c_uint32),
        ("f_type", ctypes.c_uint32),
        ("f_flags", ctypes.c_uint32),
        ("f_fssubtype", ctypes.c_uint32),
        ("f_fstypename", ctypes.c_char * 16),
        ("f_mntonname", ctypes.c_char * 1024),
        ("f_mntfromname", ctypes.c_char * 1024),
        ("f_flags_ext", ctypes.c_uint32),
        ("f_reserved", ctypes.c_uint32 * 7),
    ]


class _RusageInfo(ctypes.Structure):
    _fields_ = [
        ("uuid", ctypes.c_uint8 * 16),
        ("user_time", ctypes.c_uint64),
        ("system_time", ctypes.c_uint64),
        ("package_idle_wakeups", ctypes.c_uint64),
        ("interrupt_wakeups", ctypes.c_uint64),
        ("pageins", ctypes.c_uint64),
        ("wired_size", ctypes.c_uint64),
        ("resident_size", ctypes.c_uint64),
        ("physical_footprint", ctypes.c_uint64),
        ("start_time", ctypes.c_uint64),
        ("exit_time", ctypes.c_uint64),
    ]


def _system():
    return ctypes.CDLL(None, use_errno=True)


def filesystem(path):
    """Type of the local volume that holds path, "remote" for a network share."""
    information = _StatFs()
    if _system().statfs(os.fsencode(path), ctypes.byref(information)) != 0:
        return "unknown"
    if not information.f_flags & MNT_LOCAL:
        return "remote"
    return information.f_fstypename.decode("ascii", "replace").lower()


def rename_exclusive(parent_fd, source, destination):
    """Atomic rename inside one directory that never replaces an existing name."""
    rename = _system().renameatx_np
    rename.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]
    rename.restype = ctypes.c_int
    names = (os.fsencode(source), os.fsencode(destination))
    if rename(parent_fd, names[0], parent_fd, names[1], RENAME_EXCL) != 0:
        return ctypes.get_errno() or errno.EIO
    return 0


def _usage(pid):
    information = _RusageInfo()
    library = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    if library.proc_pid_rusage(int(pid), 0, ctypes.byref(information)) != 0:
        return None
    return information


def rss_bytes(pid):
    information = _usage(pid)
    return int(information.resident_size) if information else 0


def process_identity(pid):
    """Start time in kernel ticks: differs when a pid is used again."""
    information = _usage(pid)
    return str(information.start_time) if information else None


def process_children(pid):
    library = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    size = 256
    while True:
        pids = (ctypes.c_int * size)()
        count = library.proc_listchildpids(int(pid), pids, ctypes.sizeof(pids))
        if count < size:
            return [int(value) for value in pids[: max(count, 0)] if value > 0]
        size *= 4


def boot_identity():
    name = b"kern.bootsessionuuid"
    value = ctypes.create_string_buffer(64)
    size = ctypes.c_size_t(len(value))
    if _system().sysctlbyname(name, value, ctypes.byref(size), None, 0) != 0:
        raise OSError(ctypes.get_errno(), "kern.bootsessionuuid")
    return "mac-" + value.value.decode("ascii")
