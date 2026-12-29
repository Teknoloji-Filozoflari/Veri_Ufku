"""Lightweight shared RSS probe; importing it never initializes a backend.

Linux reads /proc and kills through pidfd; Windows uses Toolhelp/psapi and a
process creation time as identity against PID reuse; macOS asks libproc.
"""

import os
from pathlib import Path

from veri_ufku import compat


def rss_bytes(pid):
    return compat.rss_bytes(pid)


def _children_by_parent():
    """Children of every process, from the stat files that the strict Snap may read."""
    children = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                parent = (entry / "stat").read_text().rsplit(")", 1)[1].split()[1]
            except (OSError, IndexError):
                continue
            children.setdefault(int(parent), []).append(int(entry.name))
    return children


def process_tree(pid):
    """Owned descendants, including children created by native libraries."""
    if compat.WINDOWS:
        try:
            children = compat.windows_process_children()
        except OSError:
            return {pid}
        found, pending = set(), [pid]
        while pending:
            current = pending.pop()
            if current in found:
                continue
            found.add(current)
            pending.extend(c for c in children.get(current, ()) if c != current)
        return found
    found, pending, listed = set(), [pid], None
    while pending:
        current = pending.pop()
        if current in found:
            continue
        found.add(current)
        if listed is not None:
            pending.extend(listed.get(current, ()))
            continue
        if compat.MACOS:
            from veri_ufku.compat_macos import process_children

            pending.extend(process_children(current))
            continue
        try:
            for task in Path(f"/proc/{current}/task").iterdir():
                pending.extend(int(p) for p in (task / "children").read_text().split())
        except PermissionError:
            listed = _children_by_parent()
            pending.extend(listed.get(current, ()))
        except (OSError, ValueError):
            pass
    return found


def process_identity(pid):
    if compat.WINDOWS:
        return compat.process_creation_time(pid)
    if compat.MACOS:
        from veri_ufku import compat_macos

        return compat_macos.process_identity(pid)
    try:
        # comm may contain spaces/parentheses; fields following the final ')' are fixed.
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def terminate_identity(pid, identity):
    """Linux pidfd prevents killing a different process after PID reuse."""
    import signal

    if identity is None:
        return
    if compat.WINDOWS or compat.MACOS:
        if process_identity(pid) == identity:
            compat.kill_pid(pid)
        return
    try:
        fd = os.pidfd_open(pid)
    except ProcessLookupError:
        return
    try:
        if process_identity(pid) == identity:
            signal.pidfd_send_signal(fd, signal.SIGKILL)
    finally:
        os.close(fd)
