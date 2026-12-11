# P02 Worksheet: watch a process live

| | |
|---|---|
| Student | Abdurahmon Abdurahimov |
| System used | macOS 27.2.1 on Apple silicon (arm64), Terminal (zsh) |
| Runtime | Python 3.12.7, standard library only |
| Route | Local run. Every PID and number below comes from my own runs on 2026-12-11. |
| Roles | Operator: Abdurahmon. Observer: *partner name to add*. **To do:** swap roles for the Step 8 run in class. All runs below were done alone. |

How this worksheet labels evidence:

- **Observed**: I saw it in a terminal or a file.
- **Inferred**: my explanation of what I saw.
- **Not available**: a tool I could not use, stated as such.

---

## 1. Boundary path: from the child's memory to a saved file

The completed example traced here: the child writes `output/child-result.txt`.

```text
 USER MODE (the Python process, PID 2315)                 │  KERNEL MODE (macOS)
                                                          │
 ┌───────────────────────────────────────┐                │
 │ CPU runs the bounded loop             │                │
 │ (12,913,217 iterations, all in user   │                │
 │  mode: no kernel help needed)         │                │
 └───────────────────┬───────────────────┘                │
                     ▼                                    │
 ┌───────────────────────────────────────┐                │
 │ Working RAM: the values child_pid,    │                │
 │ parent_pid, platform, cpu_iterations  │                │
 │ live only in this process's memory    │                │
 └───────────────────┬───────────────────┘                │
                     ▼                                    │
 ┌───────────────────────────────────────┐   system call  │  ┌──────────────────────────────┐
 │ write_text(...) → Python's io layer   │ ───────────────┼─▶│ open() / write() / close():  │
 │ asks the OS to open and write a file  │                │  │ kernel checks permissions,   │
 └───────────────────────────────────────┘                │  │ filesystem service (APFS)    │
                                                          │  │ copies bytes into its cache  │
 ┌───────────────────────────────────────┐   returns      │  └──────────────┬───────────────┘
 │ write returns: Python continues and   │ ◀──────────────┼─────────────────┘
 │ prints "wrote synthetic data to ..."  │                │                 ▼ (later, on its own schedule)
 └───────────────────────────────────────┘                │  ┌──────────────────────────────┐
                                                          │  │ Stored file on the SSD:      │
                                                          │  │ output/child-result.txt      │
                                                          │  └──────────────────────────────┘
```

- **Observed:** after the child exited, `cat output/child-result.txt` showed `child_pid=2315`. The file outlived the process that wrote it.
- **Inferred:**
  - Working RAM belongs to the process. When PID 2315 exited, the kernel took that memory back, and every variable in it was gone.
  - The file belongs to the filesystem, so it can be reopened by any later process.
  - That is why saving a file is not the same as keeping process memory.
  - A successful `write` only means the kernel accepted the bytes into its cache. It does **not** prove they would survive a power cut: that would need `fsync`.

## 2. Process observation (Step 5)

The child was waiting at `CHILD: press Enter...` and the parent was waiting in `wait()`. Enter had not been pressed yet.

**Observed (Terminal B):**

```text
$ ps -o pid,ppid,state,%cpu,vsz,rss,comm -p 2315        # the child
  PID  PPID STAT  %CPU      VSZ    RSS COMM
 2315  2314 S      3.1 463788848  14544 .../Python.app/Contents/MacOS/Python

$ ps -o pid,ppid,state,%cpu,vsz,rss,comm -p 2314        # the parent
  PID  PPID STAT  %CPU      VSZ    RSS COMM
 2314  2312 S      0.0 463781936  15456 .../Python.app/Contents/MacOS/Python

$ ps -M -p 2315          → threads: 1
$ lsof -p 2315           → 4 REG, 3 PIPE, 1 DIR   (counts only; paths left out)
```

| Measurement | Child 2315 | Parent 2314 | What it means |
|---|---|---|---|
| PID / PPID | 2315 / 2314 | 2314 / 2312 | The child's PPID is the parent's PID. This matches what the child printed: `PID=2315 PPID=2314`. |
| State | `S` | `S` | Both are sleeping: neither can run until an event happens. |
| %CPU | 3.1 | 0.0 | The child's 3.1 is left over from its CPU phase. It is not using the CPU now. |
| VSZ (virtual size, KiB) | 463,788,848 | 463,781,936 | Reserved address space. On macOS this is huge for every process, so it says little about real use. |
| RSS (resident memory, KiB) | 14,544 | 15,456 | Physical RAM actually in use: about 14–15 MiB each. |
| Threads | 1 | not measured | The child has one path of execution. |
| Open resources | 4 files, 3 pipes, 1 directory | not measured | The 3 pipes are stdin, stdout and stderr. In this run they were pipes, not a TTY (see the note below). |

- **Inferred:**
  - The child is blocked on input: it is waiting for a line on stdin.
  - The parent is blocked on the child: it is waiting in `wait()`.
  - `ps` shows both as `S`, but for different reasons. `ps` alone cannot tell you which event each one is waiting for. I know it from the code.
  - A `ps` state is a snapshot: it can change right after the command runs.
- **Note on method:** I drove Terminal A from a small script, so Enter arrived through a pipe instead of a keyboard. The behaviour the lab looks for is the same, because `input()` blocks until a line arrives either way.

## 3. Process creation: portable vs POSIX (Step 6)

| | `parent.py` (portable) | `fork_exec_wait.py` (POSIX) |
|---|---|---|
| How the child is made | `subprocess.Popen([...])`: one call that creates and starts a new program | `os.fork()` copies the running parent; the copy then calls `os.execv()` to replace itself with `child.py` |
| Observed PIDs | parent 2314 → child 2315 | parent 2348 → child 2349 (`fork()` returned 2349 in the parent) |
| Window in between | none visible | yes: between `fork()` and `execv()` the child is still running the parent's code. **Observed:** it printed `POSIX CHILD: PID=2349 PPID=2348 calling execv()` before child.py started. |
| Waiting and reaping | `child.wait()` | `os.waitpid(pid, 0)`, then `WEXITSTATUS` |
| Observed result | exit code 7 reported | exit code 7 reported |
| Runs on Windows? | yes | no: Windows has no `fork()`. `CreateProcess` creates and starts the new program in one step, like `Popen`. |

- **Inferred:** On macOS, `Popen` may use `posix_spawn` internally, so it is not "always fork". I did not trace which system call it used. That would need `dtruss`, which needs administrator rights, so I left it out.
- **About `fork_exec_wait.py`:** the lab ZIP was not available, so I rebuilt this script from the description in Step 6 and ran it myself.

## 4. Lifecycle of this run (Step 7)

```text
            Popen / fork+exec
  (new) ───────────────────────▶ runnable ⇄ running
                                       │  short CPU phase (0.75 s, user mode)
                                       │  input("press Enter...")
                                       ▼
                              waiting / blocked  ◀── ps showed STAT = S here
                                       │  Enter arrives on stdin (event)
                                       ▼
                               runnable ⇄ running
                                       │  write_text(...)  →  return EXIT_CODE (7)
                                       ▼
                                    exited  (a zombie: the exit code is kept for the parent)
                                       │  parent's wait() / waitpid() collects code 7
                                       ▼
                                reaped by parent  (the PID entry is removed)
```

- **Runnable** means able to run. **Running** means using a CPU right now. **Waiting/blocked** means it cannot continue until an event happens.
- The ⇄ arrows mean the process can switch between runnable and running many times; the scheduler decides when. The order lines appear in my terminal does not prove the exact scheduling order.
- **Reaping (POSIX):** between `exit` and `wait`, the child is a zombie. It uses no memory, but its exit status is kept so the parent can collect it. If a parent never called `wait`, zombies would pile up. This run always reaps.

## 5. Provisional runtime ADR

**Context:** the future enrollment project (lab seat reservations) will be built by a team on mixed laptops: Windows, macOS and Linux.

| | |
|---|---|
| **Decision (provisional)** | C#/.NET (LTS version) for the enrollment project, unless the lecturer agrees Java instead. |
| **Reason** | .NET runs the same code on Windows, macOS (including Apple silicon) and Linux, and the course material already uses C#/.NET and PostgreSQL as its examples. |
| **Evidence: known** | The course examples use C# with a database; the team has mixed operating systems. |
| **Evidence: still to verify** | **Observed today:** neither runtime is installed on my laptop (`dotnet: command not found`; `java`: "Unable to locate a Java Runtime"). Still to check: that the LTS SDK installs on every teammate's laptop, that the class database driver works on arm64, and that the lecturer approves. |
| **Consequence** | One language and one build command for everyone. The standard library covers processes, threads and HTTP, so the topics from P02 onward carry over directly. |
| **Trade-off** | The team must install and keep the same SDK version, and nobody has installed it yet. Java would be equally portable. Choosing .NET is a team-familiarity bet, not a technical necessity. **Reconsider if** the lecturer prefers Java or the SDK fails on any teammate's machine. |

**Supporting decision:** the parent waits for its child before reporting, because the result it reports is the child's exit code, which does not exist until the child exits. Waiting also reaps the child, so no zombie is left behind.

## 6. Changed-code result (Step 8)

| | |
|---|---|
| Change | In `starter/child.py`: `EXIT_CODE = 7` → `0`, and the extension task `CPU_SECONDS = 0.75` → `1.50` |
| Prediction (written before running) | The parent reports code 0, the "non-zero is intentional" line disappears, the CPU phase lasts about 1.5 s, and the loop count roughly doubles. |
| **Observed** | `CHILD: CPU phase for 1.5 seconds...`, 25,348,390 iterations (12,913,217 before: ×1.96), `exiting with code 0`, `PARENT: wait() returned; child exit code was 0.` `time` gave real 1.56 s and user 1.52 s. `output/child-result.txt` now says `requested_exit_code=0`. |
| Verdict | The prediction held. The iterations nearly doubled, not exactly, because loop speed depends on scheduling. |
| Kept or restored? | Kept: the teacher did not ask to restore it. The saved output file is from this changed run. |

## 7. Peer check

**Status: not done yet.** This needs a partner in class. Ask them to check:

- [ ] Platform line and Python version
- [ ] PID 2315 and PPID 2314 match the child's own printout
- [ ] VSZ and RSS are labelled with units (KiB)
- [ ] The boundary path labels both user mode and kernel mode
- [ ] The lifecycle arrows are labelled: Popen, CPU phase, input, Enter, return EXIT_CODE, wait
- [ ] The runtime decision has a reason, a trade-off and a reconsider condition

| One specific detail my partner corrected |
|---|
| *to fill in after the check* |

## 8. Exit reflection

- **What I can now explain:**
  - A process is a running program with its own PID and memory.
  - The kernel is the only one allowed to do protected work, such as writing a file.
  - Waiting for input and waiting for a child are both "blocked", even though `ps` shows the same `S` for both.
- **Link to the booking projects:** a booking request's working data lives in process memory and disappears with the process. Only what is written to storage counts as saved. This is the P01 rule "Confirmed means a saved booking" seen from the OS side. The hotel project relies on it: PostgreSQL commits the reservation, not the web process.
- **Next question:** when two processes, or two threads, both check "is the room free?" before either saves, which one wins? How does the system stop both from booking it? (Followed up in P03 Step 8 and in `docs/adr-003-booking-concurrency.md`.)
