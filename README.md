# Pomodoro Timer

A visual Pomodoro timer for personal use on this Fedora laptop. It is a local desktop app, not a distribution project.

## Decisions so far

- **Platform:** Fedora Linux on this laptop.
- **Toolkit:** Python with GTK 4. This keeps the app close to the native Linux desktop without introducing a web runtime or a cross-platform packaging setup.
- **Main experience:** a large visual countdown, clear work/break phase, session progress, and direct timer controls.
- **Customization:** work, short-break, long-break durations, and the number of work sessions before a long break.
- **Timing:** the shared timer uses an absolute deadline so it stays synchronized between the desktop and phone and survives app restarts.
- **Local data:** settings are saved under `~/.config/pomodoro-timer/`.
- **Phone access:** an optional PIN-protected web page shares the timer over your home Wi-Fi; the laptop is the timer host.
- **No distribution plan:** run directly from this folder; no Flatpak, RPM, signing, or publishing setup.

## Included

- Start, pause/resume, skip, and reset controls.
- **Mini / Full** view toggle: Mini shows the phase, countdown, progress, and compact controls; Full restores the complete layout.
- Compact visual countdown and progress bar, with different colors for work and break phases.
- Editable work/short break/long break lengths and long-break cadence.
- Auto-start next phase is enabled by default; turn it off to pause after each work or break phase.
- Completion sound and urgent desktop notification at the end of each phase.
- Settings persistence and a short work-session history.
- Live countdown in the window title. KDE's task manager can display this title in the minimized-window hover tooltip.
- A phone-friendly web page with shared timer controls and settings.
- A top-of-page completion popup and short chime while the phone timer page is open.

## Run on Fedora

Install the GTK 4 Python bindings if they are not already present:

```bash
sudo dnf install python3-gobject gtk4
```

Run from this folder:

```bash
./run-pomodoro
```

On Fedora KDE, notifications are provided by Plasma. The desktop launcher starts the local timer service too.

## Run tests

Install the development dependencies in the project virtual environment, then run the unit and phone-browser tests:

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The browser test uses the installed Google Chrome and starts an isolated server on loopback with temporary settings and timer data. It does not use the live phone service or your saved timer state.

## Use it from your phone on home Wi-Fi

Install the local web service and its Python dependencies once:

```bash
./install-service.sh
```

The service starts when your user session starts and keeps the desktop and phone timer state in sync. The installer prints the phone URL and an 8-digit pairing PIN. You can print them again at any time with:

```bash
./show-phone-access
```

Open the URL on your phone while it is connected to the same Wi-Fi as the laptop, enter the PIN, and use the timer in the browser. You can save the page as a bookmark. The desktop app also starts the web service when it opens.

The service has no cloud hosting charge; it runs on this laptop. The laptop must remain awake and connected to Wi-Fi for the phone page to work. Keep it on your home network and do not configure router port forwarding. The web controls require the pairing PIN; the page is served over plain HTTP, so use it only on a trusted home network.

When the desktop app is open, each completed phase plays Fedora's `complete` sound and sends an urgent Plasma notification. To keep notification popups above other windows, open **System Settings → Notifications** and enable **Critical notifications: Always keep on top**. If Plasma is in Do Not Disturb mode, also enable **Show critical notifications**. Plasma controls notification popups; on Wayland the app cannot force its own window to the front. [KDE notification settings](https://docs.kde.org/stable_kf6/en/plasma-workspace/kcontrol/notifications/notifications.pdf)

When the phone page is open, a completion shows a banner at the top of the page and plays a short chime. The browser must have been paired or used with a timer control to enable audio; mobile browsers may silence web audio while the page is in the background.

Manage the service with `systemctl --user status pomodoro-web`, `systemctl --user stop pomodoro-web`, or `systemctl --user start pomodoro-web`. Its output, including the URL and PIN at startup, is available with `journalctl --user -u pomodoro-web`.

### Keep it above other windows

KDE Plasma on Wayland manages always-on-top behavior at the window-manager level. To pin this timer:

1. Right-click the app's title bar.
2. Choose **More Actions → Keep Above Others**.

To make that choice stick every time the app opens, choose **More Actions → Configure Special Window Settings…**, match the Pomodoro window, then set **Keep above** to **Apply Initially: Yes**. KDE documents this under [KWin window-specific settings](https://docs.kde.org/stable_kf6/en/kwin/kcontrol/windowspecific/attributes.html).

When minimized, the timer keeps running. Its window title updates with the remaining time (for example, `Pomodoro · 24:59`), which KDE can show in the minimized task's hover tooltip.

## Use

Choose **Settings** to change durations, long-break cadence, and whether the next phase starts automatically. Auto-start is on by default, so a completed work session starts its break and a completed break starts the next work session. Turn it off to pause at each phase boundary. Skip advances to the next phase; Reset returns the current phase to its full duration.

## Next ideas

Potential additions after using the starter: sound preferences, keyboard shortcuts, daily and weekly focus summaries, and a label for the task you are working on.

## Visual iterations

The compact layout was reviewed with local screenshots: [initial](design-iterations/01-initial.png), [compact pass](design-iterations/02-compact.png), and [final pass](design-iterations/03-final.png). The final size is 300 × 390 logical pixels. [Countdown in the title](design-iterations/04-countdown-in-title.png) shows the minimized-task tooltip text source.
