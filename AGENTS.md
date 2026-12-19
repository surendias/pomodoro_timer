# Agent workflow

## Project context

Read `README.md` before changing behavior. This is a personal Fedora desktop Pomodoro app with a GTK 4 interface and a PIN-protected Flask/Waitress phone page. `timer_core.py` owns the shared timer state; `app.py` and `web/index.html` are clients of that state. Keep settings and timer behavior consistent across both clients.

## Approval sequence

1. Inspect the relevant code and report the requested outcome, current behavior, and any important constraints. Inspection is read-only.
2. Propose one concrete implementation stage. Name the files, behavior, and verification you expect to need. Wait for explicit approval before editing.
3. Make only the approved changes. If another implementation stage is needed, report what is complete and ask for approval for that next stage before continuing. Approval covers only the stage described in the request.
4. Before running tests, builds, GUI launches, network checks, or other verification, list the exact checks and ask for approval. Do not add or run tests without that approval.
5. Report the diff and results. Ask separately before installing dependencies, changing system or firewall configuration, starting or enabling services, committing, publishing, or deploying. Never infer approval for these actions from approval of code edits.

If inspection shows that the approved scope or plan needs to change, pause and ask before making the additional change. Do not bundle separate approval stages into one request.

## App-specific practices

- Keep timer transitions in `timer_core.py`; both the GTK client and phone API must observe the same phase, remaining time, settings, and completed-session count.
- Use the project virtual environment for web dependencies. Keep access PINs and tokens in the user configuration directory, not in source files.
- Keep phone access on the trusted home network. Do not expose a public listener or add router port forwarding without a separately approved plan.
- Preserve the documented local launch and service commands in `README.md` when changing setup behavior.
