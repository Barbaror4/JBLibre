"""Tk front end. Enumerate locally, then open only on a button press."""
import queue
import threading
import tkinter as tk
from tkinter import ttk

from . import Action, FLIP7_RS, PROFILES, flip7_profile, list_ports, run
from .profiles import FLIP7_MANUAL_ATS
from .protocol import ATSEntryError


BG, CARD, FIELD = "#13131d", "#20202f", "#303044"
INK, SOFT, LILAC, GREEN, AMBER = "#f8f8ff", "#c0bfd3", "#bfa6ff", "#69e3bd", "#ffcb83"
FONT = "Segoe UI"
AUTO = "Flip 7 RS  /  Auto-detect firmware"
ANY = "Flip 7 RS  /  Any version  ·  Experimental"
DONE = {Action.CHECK: "ATS verified", Action.NORMAL: "Normal request acknowledged",
        Action.BYPASS: "Bypass request acknowledged", Action.TOGGLE: "Toggle acknowledged"}


class App:
    def __init__(self, root, port=None, profile=None, auto_ats=True, any_version=False):
        self.root = root
        root.title("JBLibre  ·  DSP control")
        root.configure(bg=BG, padx=24, pady=20)
        root.resizable(False, False)
        self.work = queue.Queue()
        self.busy = False
        self.ports = {}
        self.buttons = {}
        self.device = tk.StringVar(value=port or "")
        self.profile = tk.StringVar(value=profile.name if profile else ANY if any_version else AUTO)
        self.auto = tk.BooleanVar(value=auto_ats)
        self.models = {AUTO: None, **{p.name: p for p in PROFILES.values()}, ANY: None}
        if profile:
            self.models[profile.name] = profile
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
            style.configure("TCombobox", padding=4, foreground=INK, fieldbackground=FIELD,
                            background=FIELD, arrowcolor=SOFT, bordercolor=FIELD,
                            darkcolor=FIELD, lightcolor=FIELD, insertcolor=INK)
            style.map("TCombobox", fieldbackground=[("readonly", FIELD), ("disabled", CARD)],
                      foreground=[("disabled", SOFT), ("readonly", INK)],
                      bordercolor=[("focus", LILAC), ("active", SOFT)])
            root.option_add("*TCombobox*Listbox.background", FIELD)
            root.option_add("*TCombobox*Listbox.foreground", INK)

        def label(parent, text, color=SOFT, size=10, weight="normal", **kwargs):
            return tk.Label(parent, bg=parent["bg"], fg=color, text=text, anchor="w",
                            justify="left", font=(FONT, size, weight), **kwargs)

        def button(parent, text, fn, bg=FIELD):
            return tk.Button(parent, text=text, command=fn, bg=bg,
                             fg=INK if bg == FIELD else BG, activebackground=INK,
                             activeforeground=BG, disabledforeground="#77758b",
                             relief="flat", bd=0, highlightthickness=0, padx=14, pady=8,
                             font=(FONT, 10, "bold"), cursor="hand2")

        head = tk.Frame(root, bg=BG)
        head.pack(fill="x", pady=(0, 14))
        logo = tk.Canvas(head, width=37, height=38, bg=BG, highlightthickness=0)
        logo.pack(side="left", padx=(0, 9))
        for i, h in enumerate((4, 11, 16, 8, 4)):
            logo.create_line(4+i*7, 19-h, 4+i*7, 19+h, width=4, capstyle="round",
                             fill=LILAC if i < 3 else GREEN)
        label(head, "JBLibre", INK, 22, "bold").pack(side="left")
        label(head, "DSP CONTROL", LILAC, 10, "bold").pack(side="right")
        card = tk.Frame(root, bg=CARD, padx=16, pady=12)
        card.pack(fill="x")
        line = tk.Frame(card, bg=CARD)
        line.pack(fill="x")
        label(line, "Speaker profile", INK, 10, "bold").pack(side="left")
        self.rate = label(line, "", LILAC)
        self.rate.pack(side="right")
        self.profiles = ttk.Combobox(card, textvariable=self.profile,
                                    values=list(self.models), font=(FONT, 11))
        self.profiles.pack(fill="x", pady=(5, 12), ipady=1)
        label(card, "Serial port", INK, 10, "bold").pack(fill="x")
        row = tk.Frame(card, bg=CARD)
        row.pack(fill="x", pady=(4, 8))
        self.box = ttk.Combobox(row, textvariable=self.device, width=38, font=(FONT, 10))
        self.box.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=2)
        self.refresh_button = button(row, "Refresh", self.refresh)
        self.refresh_button.pack(side="right")
        self.auto_box = tk.Checkbutton(card, text="Auto ATS", variable=self.auto, bg=CARD,
                                       fg=INK, selectcolor=FIELD, activebackground=CARD,
                                       activeforeground=INK, font=(FONT, 10, "bold"),
                                       anchor="w", cursor="hand2", bd=0, highlightthickness=0)
        self.auto_box.pack(fill="x", pady=(3, 0))
        self.hint = label(card, "", wraplength=405, height=2)
        self.hint.pack(fill="x")
        self.buttons[Action.CHECK] = button(card, "Check connection", lambda: self.start(Action.CHECK))
        self.buttons[Action.CHECK].pack(fill="x", pady=(6, 2))

        self.status = label(root, "", INK, 13, "bold")
        self.status.pack(fill="x", pady=(14, 0))
        self.detail = label(root, "", height=3, wraplength=440)
        self.detail.pack(fill="x")
        controls = tk.Frame(root, bg=BG)
        controls.pack(fill="x", pady=(4, 11))
        controls.columnconfigure((0, 1), weight=1, uniform="action")
        for col, (action, text, color) in enumerate([
                (Action.BYPASS, "Request bypass", LILAC), (Action.NORMAL, "Restore normal", GREEN)]):
            self.buttons[action] = button(controls, text, lambda a=action: self.start(a), color)
            self.buttons[action].grid(row=0, column=col, sticky="ew", padx=(0, 4) if not col else (4, 0))
        self.buttons[Action.TOGGLE] = button(controls, "Toggle once", lambda: self.start(Action.TOGGLE))
        self.buttons[Action.TOGGLE].grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        label(root, "Pause playback and set volume to minimum first.", AMBER, 10, "bold").pack(fill="x")
        label(root, "Request bypass restores normal first. Toggle once flips the setting.\n"
                    "Replies confirm requests only. Closing the app leaves settings as is.",
              size=9).pack(fill="x", pady=(5, 0))
        for var in (self.device, self.profile, self.auto):
            var.trace_add("write", self.reset)
        self.refresh()
        root.protocol("WM_DELETE_WINDOW", self.close)

    def selected(self):
        name = self.device.get().strip()
        return self.ports.get(name, name)

    def selected_profile(self):
        name = self.profile.get().strip()
        return self.models[name] if name in self.models else flip7_profile(name)

    def show(self, title, detail, color=INK, expand=False):
        self.status.configure(text=title, fg=color)
        self.detail.configure(text=detail, height=0 if expand else 3)

    def reset(self, *_):
        if self.busy:
            return
        try:
            model = self.selected_profile()
        except ValueError:
            self.rate.configure(text="Select a build")
            self.show("Choose the exact firmware", "Select a profile or type a version such as 0.7.6.0.", AMBER)
            for btn in self.buttons.values():
                btn.configure(state="disabled")
            return
        self.rate.configure(text=f"{(model or FLIP7_RS).baud:,} baud  ·  8N1")
        self.hint.configure(height=2 if self.auto.get() else 0, text=(
            "A check can enter factory mode and clear unfinished input. Use a dedicated adapter."
            if self.auto.get() else FLIP7_MANUAL_ATS))
        if self.profile.get().strip() == ANY:
            self.show("Any version · Experimental",
                      "Unlisted builds are allowed. Check connection first. Matching replies are still required.", AMBER)
        elif model is None and self.selected():
            self.show("Ready to detect firmware",
                      "Each action checks the speaker version. I tested v5 on 0.7.0.4. Other versions are experimental.")
        elif model and model.experimental:
            self.show(f"Experimental · {model.firmware}",
                      "Only 0.7.0.4 has been tested on a speaker. Confirm your board and firmware. Try Check connection first.", AMBER)
        elif self.selected():
            self.show("Ready to check", "Confirm the port and speaker profile. Each action verifies the firmware first.")
        else:
            self.show("Choose a serial port", "Select an adapter or type a port name. Refresh only lists local ports.")
        for btn in self.buttons.values():
            btn.configure(state="normal" if self.selected() else "disabled")

    def refresh(self):
        if self.busy:
            return
        previous = self.selected()
        was_listed = self.device.get() in self.ports
        try:
            devices = list_ports()
        except OSError as exc:
            self.reset()
            self.show("Cannot list ports", str(exc), AMBER)
            return
        self.ports = {d.label: d.device for d in devices}
        self.box.configure(values=list(self.ports))
        matching = next((s for s, device in self.ports.items() if device == previous), None)
        suggested = [d.label for d in devices if d.preferred]
        if previous:
            self.device.set(matching or ("" if was_listed else previous))
        else:
            self.device.set(suggested[0] if len(suggested) == 1 else "")

    def lock(self, busy):
        self.busy = busy
        for widget in (self.box, self.auto_box, self.refresh_button, *self.buttons.values()):
            widget.configure(state="disabled" if busy else "normal")
        self.profiles.configure(state="disabled" if busy else "normal")

    def start(self, action):
        if self.busy or not self.selected():
            return
        try:
            profile = self.selected_profile()
        except ValueError:
            self.reset()
            return
        port, auto = self.selected(), self.auto.get()
        any_version = self.profile.get().strip() == ANY
        self.lock(True)
        self.show("Opening serial port", "Waiting for the speaker…")

        def worker():
            try:
                result = run(port, action, profile=profile, auto_ats=auto, any_version=any_version,
                             progress=lambda s: self.work.put((False, s, "Waiting for the speaker…", LILAC)))
                route = "Entered ATS" if result.entered_ats else "ATS verified"
                experimental = any_version or result.firmware != FLIP7_RS.firmware
                note = "  ·  Experimental" if experimental else ""
                self.work.put((True, DONE[action], f"{route}  ·  {result.firmware}{note}\n{result.replies[-1]}",
                               AMBER if experimental else GREEN))
            except ATSEntryError as exc:
                step = (f"{FLIP7_MANUAL_ATS}\nUncheck Auto ATS, then click Check connection."
                        if auto else "Check the port and wiring, then click Check connection.")
                self.work.put((True, "ATS not verified · manual entry", f"{exc}\n{step}", AMBER, True))
            except Exception as exc:
                self.work.put((True, "Stopped · state unknown", str(exc), AMBER))

        threading.Thread(target=worker).start()
        self.root.after(40, self.finish)

    def finish(self):
        while not self.work.empty():
            done, *message = self.work.get_nowait()
            self.show(*message)
            if done:
                self.root.after(500, lambda: self.lock(False))
                return
        self.root.after(40, self.finish)

    def close(self):
        if not self.busy:
            self.root.destroy()


def main(*, port=None, profile=None, auto_ats=True, any_version=False):
    root = tk.Tk()
    App(root, port, profile, auto_ats, any_version)
    root.mainloop()
