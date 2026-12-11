"""POSIX-only P02 comparison: fork(), then execv() in the child, then waitpid() in the parent.

Rebuilt from the P02 brief (Step 6), because the lab ZIP was not in md/. It runs the same child.py
as parent.py does, so the two creation paths can be compared on one machine.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> int:
    if not hasattr(os, "fork"):
        print("POSIX: fork() is not available on this system (Windows). Use the supplied trace.", flush=True)
        return 1

    child_path = Path(__file__).with_name("child.py")
    print(f"POSIX PARENT: PID={os.getpid()} calling fork()", flush=True)
    pid = os.fork()

    if pid == 0:
        # Child: a copy of the parent until execv() replaces its program image with child.py.
        print(f"POSIX CHILD: PID={os.getpid()} PPID={os.getppid()} calling execv()", flush=True)
        try:
            os.execv(sys.executable, [sys.executable, "-u", str(child_path)])
        except OSError as error:
            print(f"POSIX CHILD: execv() failed: {error}", file=sys.stderr, flush=True)
            os._exit(127)

    # Parent: fork() returned the child's PID here.
    print(f"POSIX PARENT: fork() returned child PID {pid}; calling waitpid()", flush=True)
    _, status = os.waitpid(pid, 0)  # reaps the child, so it does not stay a zombie
    if os.WIFEXITED(status):
        print(f"POSIX PARENT: waitpid() returned; child exit code was {os.WEXITSTATUS(status)}.", flush=True)
    else:
        print(f"POSIX PARENT: child ended abnormally, raw status {status}.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
