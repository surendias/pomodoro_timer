#!/usr/bin/env python3
"""A small personal GTK 4 Pomodoro timer for Fedora."""

import json
import subprocess
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk
import timer_core


APP_ID = "local.suren.PomodoroTimer"
APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = Path.home() / ".config" / "pomodoro-timer" / "settings.json"
DEFAULTS = {"work": 25, "short_break": 5, "long_break": 15, "sessions_per_cycle": 4}


class PomodoroWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Pomodoro Timer")
        self.set_default_size(300, 390)
        self.set_resizable(False)
        self.settings = self.load_settings()
        self.phase = "work"
        self.completed = 0
        self.running = False
        self.remaining = self.phase_seconds()
        self.deadline = None
        self.source_id = None
        self.compact_mode = False

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        root.add_css_class("app-shell")
        root.set_margin_top(10)
        root.set_margin_bottom(10)
        root.set_margin_start(12)
        root.set_margin_end(12)
        self.set_child(root)

        header = Gtk.Box(spacing=8)
        header.set_margin_top(3)
        header.set_margin_bottom(5)
        header.set_margin_start(3)
        header.set_margin_end(3)
        mascot = Gtk.Label(label="🍅")
        mascot.add_css_class("mascot")
        header.append(mascot)
        title = Gtk.Label(label="Pomodoro")
        title.add_css_class("title-2")
        title.set_hexpand(True)
        title.set_xalign(0)
        header.append(title)
        settings_button = Gtk.Button()
        settings_icon = Gtk.Image.new_from_file(str(APP_DIR / "settings-gear.svg"))
        settings_icon.set_pixel_size(20)
        settings_button.set_child(settings_icon)
        settings_button.add_css_class("settings-button")
        settings_button.set_tooltip_text("Timer settings")
        settings_button.connect("clicked", self.open_settings)
        header.append(settings_button)
        mini_button = Gtk.Button(label="Mini")
        mini_button.add_css_class("mode-button")
        mini_button.set_tooltip_text("Show the compact timer")
        mini_button.connect("clicked", lambda _button: self.set_compact_mode(True))
        header.append(mini_button)
        root.append(header)

        timer_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        timer_card.add_css_class("timer-card")
        timer_card.set_margin_top(2)
        timer_card.set_margin_bottom(2)
        self.phase_label = Gtk.Label()
        self.phase_label.add_css_class("phase-pill")
        timer_card.append(self.phase_label)
        self.clock_label = Gtk.Label()
        self.clock_label.add_css_class("timer-clock")
        timer_card.append(self.clock_label)
        self.encouragement_label = Gtk.Label(label="One thing at a time. You’ve got this!")
        self.encouragement_label.add_css_class("encouragement")
        timer_card.append(self.encouragement_label)

        self.progress = Gtk.ProgressBar(show_text=False)
        self.progress.set_size_request(-1, 8)
        self.progress.add_css_class("timer-progress")
        timer_card.append(self.progress)
        timer_card.set_margin_top(4)
        timer_card.set_margin_bottom(4)
        root.append(timer_card)

        self.session_label = Gtk.Label()
        self.session_label.add_css_class("session-caption")
        root.append(self.session_label)

        controls = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER)
        controls.set_margin_top(4)
        self.start_button = Gtk.Button(label="Start")
        self.start_button.add_css_class("suggested-action")
        self.start_button.add_css_class("pill")
        self.start_button.add_css_class("timer-start")
        self.start_button.set_size_request(118, 38)
        self.start_button.connect("clicked", self.toggle_timer)
        controls.append(self.start_button)
        skip_button = Gtk.Button(label="Skip")
        skip_button.add_css_class("pill")
        skip_button.add_css_class("secondary-control")
        skip_button.set_size_request(56, 38)
        skip_button.connect("clicked", lambda _button: self.advance_phase())
        controls.append(skip_button)
        reset_button = Gtk.Button(label="Reset")
        reset_button.add_css_class("pill")
        reset_button.add_css_class("secondary-control")
        reset_button.set_size_request(56, 38)
        reset_button.connect("clicked", lambda _button: self.reset_phase())
        controls.append(reset_button)
        root.append(controls)

        self.history_label = Gtk.Label()
        self.history_label.set_margin_top(2)
        self.history_label.add_css_class("history-card")
        root.append(self.history_label)

        self.full_widgets = [header, timer_card, self.session_label, controls, self.history_label]
        self.compact_view = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.compact_view.add_css_class("mini-panel")
        mini_header = Gtk.Box(spacing=6)
        self.compact_phase_label = Gtk.Label()
        self.compact_phase_label.add_css_class("mini-phase")
        self.compact_phase_label.set_hexpand(True)
        self.compact_phase_label.set_xalign(0)
        mini_header.append(self.compact_phase_label)
        full_button = Gtk.Button(label="Full")
        full_button.add_css_class("mode-button")
        full_button.set_tooltip_text("Show the full timer")
        full_button.connect("clicked", lambda _button: self.set_compact_mode(False))
        mini_header.append(full_button)
        self.compact_view.append(mini_header)

        self.compact_clock_label = Gtk.Label()
        self.compact_clock_label.add_css_class("mini-clock")
        self.compact_view.append(self.compact_clock_label)
        self.compact_progress = Gtk.ProgressBar(show_text=False)
        self.compact_progress.add_css_class("mini-progress")
        self.compact_progress.set_size_request(-1, 5)
        self.compact_view.append(self.compact_progress)

        mini_controls = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        self.compact_start_button = Gtk.Button(label="Start")
        self.compact_start_button.add_css_class("pill")
        self.compact_start_button.add_css_class("timer-start")
        self.compact_start_button.set_size_request(100, 32)
        self.compact_start_button.connect("clicked", self.toggle_timer)
        mini_controls.append(self.compact_start_button)
        compact_skip = Gtk.Button(label="»")
        compact_skip.add_css_class("pill")
        compact_skip.add_css_class("secondary-control")
        compact_skip.set_size_request(34, 32)
        compact_skip.set_tooltip_text("Skip phase")
        compact_skip.connect("clicked", lambda _button: self.advance_phase())
        mini_controls.append(compact_skip)
        compact_reset = Gtk.Button(label="↻")
        compact_reset.add_css_class("pill")
        compact_reset.add_css_class("secondary-control")
        compact_reset.set_size_request(34, 32)
        compact_reset.set_tooltip_text("Reset phase")
        compact_reset.connect("clicked", lambda _button: self.reset_phase())
        mini_controls.append(compact_reset)
        self.compact_view.append(mini_controls)
        root.append(self.compact_view)
        self.compact_view.set_visible(False)

        self.apply_css()
        self.refresh()
        self.source_id = GLib.timeout_add(1000, self.on_tick)
        self.last_completion_id = self.completion_id

    @staticmethod
    def load_settings():
        try:
            loaded = json.loads(CONFIG_PATH.read_text())
            return {**DEFAULTS, **{key: int(value) for key, value in loaded.items() if key in DEFAULTS}}
        except (OSError, ValueError, TypeError):
            return DEFAULTS.copy()

    def save_settings(self):
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(self.settings, indent=2) + "\n")

    def set_compact_mode(self, compact):
        self.compact_mode = compact
        for widget in self.full_widgets:
            widget.set_visible(not compact)
        self.compact_view.set_visible(compact)
        self.set_default_size(250, 180) if compact else self.set_default_size(300, 390)

    def phase_seconds(self):
        return self.settings[self.phase] * 60

    def phase_name(self):
        return {"work": "Focus time", "short_break": "Short break", "long_break": "Long break"}[self.phase]

    def apply_css(self):
        css = b"""
        .app-shell { background: #faeef1; color: #49313b; }
        .mascot { font-size: 20px; }
        .app-shell .title-2 { color: #593744; font-weight: 800; }
        .settings-button { border-radius: 14px; background: #f4dce4; color: #593744; min-width: 38px; min-height: 38px; padding: 8px; }
        .timer-card { background: #fffafb; border: 1px solid #f2d6df; border-radius: 21px; padding: 12px 12px; }
        .phase-pill { background: #ffe2d6; color: #a8433e; border-radius: 14px; padding: 4px 10px; font-size: 13px; font-weight: 800; }
        .phase-pill-break { background: #dff3e7; color: #287857; }
        .phase-pill-long-break { background: #fff0c7; color: #8b6420; }
        .timer-clock { color: #cf5263; font-size: 54px; font-weight: 800; font-variant-numeric: tabular-nums; }
        .encouragement { color: #987782; font-size: 11px; }
        .timer-progress trough { min-height: 8px; border-radius: 7px; background: #f3e3e8; }
        .timer-progress progress { min-height: 8px; border-radius: 7px; background: #ec6877; }
        .break-progress progress { background: #57a987; }
        .session-caption { color: #875f70; font-size: 13px; font-weight: 700; }
        .timer-start { background: #db5368; color: white; font-size: 15px; font-weight: 800; }
        .timer-start:hover { background: #c94359; }
        .secondary-control { background: #f4dce4; color: #593744; font-weight: 700; }
        .history-card { background: #f6e4e9; color: #a65b70; border-radius: 14px; padding: 7px; font-size: 12px; font-weight: 700; }
        .mode-button { border-radius: 12px; background: #f4dce4; color: #593744; padding: 6px 10px; font-weight: 700; }
        .mini-panel { background: #fffafb; border: 1px solid #f2d6df; border-radius: 20px; padding: 8px 10px; }
        .mini-phase { color: #a8433e; font-size: 12px; font-weight: 800; }
        .mini-clock { color: #cf5263; font-size: 42px; font-weight: 800; font-variant-numeric: tabular-nums; }
        .mini-progress trough { min-height: 5px; border-radius: 5px; background: #f3e3e8; }
        .mini-progress progress { min-height: 5px; border-radius: 5px; background: #ec6877; }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_display(
            self.get_display(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def toggle_timer(self, _button):
        timer_core.pause() if self.running else timer_core.start()
        self.refresh()

    def on_tick(self):
        self.refresh()
        return GLib.SOURCE_CONTINUE

    def advance_phase(self):
        timer_core.skip()
        self.refresh()

    def reset_phase(self):
        timer_core.reset()
        self.refresh()

    def send_notification(self, title, body):
        notification = Gio.Notification.new(title)
        notification.set_body(body)
        notification.set_priority(Gio.NotificationPriority.URGENT)
        self.get_application().send_notification(None, notification)

    def play_completion_sound(self):
        try:
            subprocess.Popen(
                ["canberra-gtk-play", "--id=complete"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            display = Gdk.Display.get_default()
            if display:
                display.beep()

    def refresh(self):
        state = timer_core.snapshot()
        self.phase = state["phase"]
        self.completed = state["completed"]
        self.running = state["running"]
        self.remaining = state["remaining_seconds"]
        self.settings = state["settings"]
        self.completion_id = state["completion_id"]
        seconds = state["remaining_seconds"]
        if self.completion_id > getattr(self, "last_completion_id", self.completion_id):
            completed_name = {"work": "Focus time", "short_break": "Short break", "long_break": "Long break"}.get(state["last_completed_phase"], "Timer")
            self.play_completion_sound()
            self.send_notification("Timer complete", f"{completed_name} finished.")
        self.last_completion_id = self.completion_id
        self.clock_label.set_text(f"{seconds // 60:02d}:{seconds % 60:02d}")
        phase_text = {"work": "🍅  Focus time", "short_break": "🌿  Short break", "long_break": "🌼  Long break"}[self.phase]
        self.phase_label.set_text(phase_text)
        phase_classes = ["phase-pill"]
        if self.phase == "short_break":
            phase_classes.append("phase-pill-break")
            self.encouragement_label.set_text("Stretch, sip some water, take a little breather.")
        elif self.phase == "long_break":
            phase_classes.append("phase-pill-long-break")
            self.encouragement_label.set_text("You earned a proper pause. Step away for a bit!")
        else:
            self.encouragement_label.set_text("One thing at a time. You’ve got this!")
        self.phase_label.set_css_classes(phase_classes)
        compact_phase = {"work": "🍅  Focus", "short_break": "🌿  Break", "long_break": "🌼  Long break"}[self.phase]
        compact_classes = ["mini-phase"]
        if self.phase == "short_break":
            compact_classes.append("phase-pill-break")
        elif self.phase == "long_break":
            compact_classes.append("phase-pill-long-break")
        self.compact_phase_label.set_text(compact_phase)
        self.compact_phase_label.set_css_classes(compact_classes)
        self.compact_clock_label.set_text(f"{seconds // 60:02d}:{seconds % 60:02d}")
        self.set_title(f"Pomodoro · {seconds // 60:02d}:{seconds % 60:02d}")
        duration = state["total_seconds"]
        fraction = 1 - self.remaining / duration if duration else 0
        self.progress.set_fraction(fraction)
        self.progress.set_css_classes(["timer-progress"] + ([] if self.phase == "work" else ["break-progress"]))
        self.compact_progress.set_fraction(fraction)
        self.compact_progress.set_css_classes(["mini-progress"] + ([] if self.phase == "work" else ["break-progress"]))
        start_label = "Pause" if self.running else "Resume" if self.remaining < duration else "Start"
        self.start_button.set_label(start_label)
        self.compact_start_button.set_label(start_label)
        next_long = self.settings["sessions_per_cycle"] - (self.completed % self.settings["sessions_per_cycle"])
        self.session_label.set_text(f"🍅  {self.completed} focus sessions   ·   {next_long} to a long break")
        recent = min(self.completed, 8)
        dots = "🍅 " * recent + "⚪ " * (8 - recent)
        self.history_label.set_text(f"Your focus tomatoes\n{dots}")

    def open_settings(self, _button):
        dialog = Gtk.Dialog(title="Timer settings", transient_for=self, modal=True)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Save", Gtk.ResponseType.ACCEPT)
        dialog.set_default_size(340, 280)
        content = dialog.get_content_area()
        content.set_spacing(12)
        content.set_margin_top(18)
        content.set_margin_bottom(18)
        content.set_margin_start(18)
        content.set_margin_end(18)
        fields = {}
        for key, label in (("work", "Work (minutes)"), ("short_break", "Short break (minutes)"),
                           ("long_break", "Long break (minutes)"),
                           ("sessions_per_cycle", "Work sessions before long break")):
            row = Gtk.Box(spacing=12)
            row.append(Gtk.Label(label=label, xalign=0, hexpand=True))
            spin = Gtk.SpinButton.new_with_range(1, 180 if key != "sessions_per_cycle" else 12, 1)
            spin.set_value(self.settings[key])
            row.append(spin)
            content.append(row)
            fields[key] = spin
        auto_start = Gtk.CheckButton(label="Automatically start the next phase")
        auto_start.set_active(self.settings["auto_start_next_phase"])
        content.append(auto_start)

        def on_response(_dialog, response):
            if response == Gtk.ResponseType.ACCEPT:
                values = {key: spin.get_value_as_int() for key, spin in fields.items()}
                values["auto_start_next_phase"] = auto_start.get_active()
                self.settings = timer_core.update_settings(values)
                self.refresh()
            dialog.destroy()

        dialog.connect("response", on_response)
        dialog.present()


class PomodoroApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_activate(self):
        window = self.props.active_window
        if not window:
            window = PomodoroWindow(self)
        window.present()


if __name__ == "__main__":
    raise SystemExit(PomodoroApp().run())
