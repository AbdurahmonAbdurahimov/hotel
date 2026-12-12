# P02: Jarayonni jonli kuzatish (OS laboratoriyasi)

**Manba:** bu papka `6e1dd56` commitida yozilgan (2026-12-11 da P02 brifi bo'yicha). Bu laboratoriya mehmonxona ilovasidan alohida.

## Maqsad
Operatsion tizim jarayonni qanday yaratishi, kutishi va tugatishini o'z ko'zimiz bilan ko'rish.

## Nima qilindi
- `starter/parent.py` bola jarayonni (`starter/child.py`) `subprocess.Popen` bilan ishga tushiradi va uni kutadi.
- `starter/fork_exec_wait.py`: xuddi shu ish Unix usulida, `fork` → `execv` → `waitpid` orqali.
- Bola jarayon jonli kuzatildi (`ps`): PID 2315, holati **S** (kutmoqda), 1 ta thread, xotirasi ~14,5 MB.
- 8-qadam o'zgarishi kiritildi: `EXIT_CODE = 0`, `CPU_SECONDS = 1.50` (avval 7 va 0.75). Natija `output/child-result.txt` ga yozildi.
- `Worksheet.md` ning 8 ta bo'limi haqiqiy PID va o'lchovlar bilan to'ldirildi: user mode va kernel mode chegarasi, system call'lar, zombie jarayon va uni yig'ib olish (reaping).

## Hali qilinishi kerak
- `Worksheet.md` dagi kuzatuvchi (sherik) ismi va darsda rollarni almashtirib qayta ishga tushirish.

---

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
