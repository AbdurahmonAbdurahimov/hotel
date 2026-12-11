# Tool-access checklist

These are real observations on my laptop (macOS 27.2.1, arm64), checked on 2026-12-11. "Available" means I actually used the tool, not just installed or downloaded it.

| Tool | Status | What I actually observed | Owner | Next action |
|---|---|---|---|---|
| Editor | Available | Opened, edited and saved these Markdown files. PyCharm/IDEA project files exist in the repo (`.idea/`). The `code` (VS Code) command is not installed. | Abdurahmon | None |
| Git | Available | `git --version` shows 2.54.0. This repo has a commit history from P03 to P12c. | Abdurahmon | None |
| Python | Available | `python3 --version` shows 3.12.7. Used to run the P02 lab and the hotel app. | Abdurahmon | None |
| OS tools | Available | `ps`, `lsof` and `time` work. Used them in P02 to inspect a waiting child process. | Abdurahmon | None |
| Database client | Available | `psql --version` shows PostgreSQL 17.11 (Homebrew). | Abdurahmon | None |
| Database server | **Not checked today** | Docker 29.5.2 is installed, but the Docker daemon was **not running** ("failed to connect to the docker API"). So no database connection was tested today. | Abdurahmon | Start Docker Desktop, run `docker compose up -d`, then connect once. |
| C#/.NET SDK | **Help needed** | `dotnet: command not found`. Not installed. | Abdurahmon | Confirm the class runtime with the lecturer before installing (see the ADR in the P02 worksheet). |
| Java | **Help needed** | `java -version` says "Unable to locate a Java Runtime". Not installed. | Abdurahmon | Same as above. |

Reminder: a downloaded installer, an installed tool and a working connection are three different observations.
