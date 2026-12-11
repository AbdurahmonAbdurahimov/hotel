# P02: watch a process live

An OS lab, separate from the hotel app. A parent process starts a child, the child waits for input, and the parent waits for and reaps the child.

| File | What it is |
|---|---|
| `starter/parent.py` | Supplied code, copied from the P02 brief. Starts the child with `subprocess.Popen` and waits for it. |
| `starter/child.py` | Supplied code, with the Step 8 change applied: `EXIT_CODE = 0`, `CPU_SECONDS = 1.50` (originally 7 and 0.75). |
| `starter/fork_exec_wait.py` | POSIX `fork` → `execv` → `waitpid` version. Rebuilt from the brief's description, because the lab ZIP was not available. |
| `output/child-result.txt` | Synthetic output from my own last run (the changed run). |
| `Worksheet.md` | The eight worksheet sections, with the real PIDs and measurements. |

Run it (macOS/Linux):

```bash
python3 starter/parent.py
```

```bash
python3 starter/fork_exec_wait.py
```

While the child waits for Enter, inspect it from a second terminal:

```bash
ps -o pid,ppid,state,%cpu,vsz,rss,comm -p <PID>
```
