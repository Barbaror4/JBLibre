"""Tk front end. Enumerate locally, then open only on a button press."""
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from .ports import normalize_port
from .profiles import CHARGE6_NOTICE, CHARGE6_PREVIEW, ReservedModel
from .protocol import ATS_HELP, FactoryMode

from . import (FINAL_CONSENT, FINAL_HINT, FINAL_LIMIT, FINAL_TITLE, FINAL_WARNING,
               RISK_CONSENT, RISK_LIMIT, RISK_TITLE, RISK_WARNING,
               Action, BENCH_BUILDS, FLIP7_RS, PROFILES, Reception, ShellError, ToggleUnconfirmed,
               __version__, flip7_profile, list_ports, run)


BG, CARD, FIELD = "#101119", "#1b1d2b", "#2b2f43"
INK, SOFT, LILAC, GREEN, AMBER = "#f8f8ff", "#c0bfd3", "#bfa6ff", "#69e3bd", "#ffcb83"
FONT = "Segoe UI"
AUTO = "Flip 7 RS  /  Auto-detect firmware"
ANY = "Flip 7 RS  /  Any version  ·  Experimental"


def label(parent, text, color=SOFT, size=10, weight="normal", **kwargs):
    return tk.Label(parent, bg=parent["bg"], fg=color, text=text, anchor="w",
                    justify="left", font=(FONT, size, weight), **kwargs)


def button(parent, text, fn, bg=FIELD):
    return tk.Button(parent, text=text, command=fn, bg=bg,
                     fg=INK if bg == FIELD else BG, activebackground=INK,
                     activeforeground=BG, disabledforeground="#77758b",
                     relief="flat", bd=0, highlightthickness=0, padx=14, pady=5,
                     font=(FONT, 10, "bold"), cursor="hand2")


class RiskDialog(tk.Toplevel):
    """No serial access. Only an explicit, checked confirmation can resume a toggle."""

    def __init__(self, owner, port, done):
        super().__init__(owner)
        self.withdraw()
        self.transient(owner)
        self.title("JBLibre  ·  Confirm DSP toggle")
        self.resizable(False, False)
        self.configure(bg=BG)
        self.done = done
        self.port = port
        self.consent = tk.BooleanVar(self, value=False)
        self.ready = tk.BooleanVar(self, value=False)
        self.final_step = False
        body = tk.Frame(self, bg=BG, padx=22, pady=18)
        body.pack(fill="both", expand=True)
        self.step = label(body, "WARNING   ·   1 OF 2", AMBER, 10, "bold")
        self.step.pack(fill="x")
        self.heading = label(body, RISK_TITLE, INK, 15, "bold", wraplength=468)
        self.heading.pack(fill="x", pady=(1, 10))
        self.message = label(body, RISK_WARNING, SOFT, wraplength=468)
        self.message.pack(fill="x")
        self.limit = label(body, RISK_LIMIT, AMBER, 10, "bold", wraplength=468)
        self.limit.pack(fill="x", pady=(9, 14))

        self.checkbox = tk.Checkbutton(
            body, variable=self.consent, text=RISK_CONSENT, command=self.sync,
            font=(FONT, 10), fg=INK, bg=CARD, activeforeground=INK, activebackground=FIELD,
            selectcolor=LILAC, anchor="w", justify="left", wraplength=410,
            highlightbackground=CARD, highlightcolor=LILAC, highlightthickness=2,
            borderwidth=0, padx=10, pady=12, cursor="hand2")
        self.checkbox.pack(fill="x")
        self.hint = label(body, "Continue to the final check. No command will be sent yet.",
                          SOFT, 9, wraplength=468)
        self.hint.pack(fill="x", pady=(12, 14))
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x")
        self.cancel = button(row, "Cancel", self.dismiss)
        self.cancel.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.confirm = button(row, "Continue to final check", self.accept, LILAC)
        self.confirm.pack(side="right", fill="x", expand=True, padx=(5, 0))
        self.sync()
        self.bind("<Escape>", self.dismiss)
        self.protocol("WM_DELETE_WINDOW", self.dismiss)
        self.center()
        if owner.winfo_viewable():
            self.deiconify()
            self.lift()
            self.grab_set()
            self.cancel.focus_set()

    def center(self):
        owner = self.master
        self.update_idletasks()
        x = owner.winfo_rootx() + (owner.winfo_width() - self.winfo_reqwidth()) // 2
        y = owner.winfo_rooty() + (owner.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{x}+{y}")

    def sync(self):
        enabled = self.consent.get() and (not self.final_step or self.ready.get())
        color = "#ff9d8f" if self.final_step else LILAC
        self.checkbox.configure(selectcolor="#7550bf" if enabled else "#f2f0fa")
        self.confirm.configure(state="normal" if enabled else "disabled",
                               bg=color if enabled else FIELD, cursor="hand2" if enabled else "arrow",
                               disabledforeground=SOFT)

    def accept(self):
        if self.done is None or not self.consent.get():
            return
        if self.final_step:
            if self.ready.get():
                self.finish(True)
            return

        # A repeated click or an Enter key cannot confirm the second step.
        self.final_step = True
        self.ready.set(False)
        self.step.configure(text=f"FINAL CHECK   ·   2 OF 2   ·   {self.port}", fg="#ff9d8f", wraplength=468)
        self.heading.configure(text=FINAL_TITLE)
        self.message.configure(text=FINAL_WARNING)
        self.limit.configure(text=FINAL_LIMIT)
        self.checkbox.configure(variable=self.ready, text=FINAL_CONSENT)
        self.hint.configure(text=FINAL_HINT)
        self.confirm.configure(text="Yes, toggle DSP bypass once")
        self.sync()
        self.cancel.focus_set()
        self.center()

    def dismiss(self, event=None):
        self.finish(False)

    def finish(self, accepted):
        if self.done is None:
            return
        done, self.done = self.done, None
        self.destroy()
        done(accepted)


class App:
    def __init__(self, root, port=None, profile=None, any_version=False, capture_dir=None):
        self.root = root
        root.title(f"JBLibre {__version__}  ·  DSP control")
        root.configure(bg=BG, padx=20, pady=12)
        root.resizable(True, False)
        self.capture_dir = capture_dir
        self.log_status = ""
        self.work = queue.Queue()
        self.busy = False
        self.ports = {}
        self.source = None
        self.risk_accepted = False
        self.warning = None
        self.ats_ports = set()
        self.last_firmware = None
        self.buttons = {}
        self.device = tk.StringVar(value=port or "")
        self.profile = tk.StringVar(value=profile.name if profile else ANY if any_version else AUTO)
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

        head = tk.Frame(root, bg=BG)
        head.pack(fill="x", pady=(0, 9))
        logo = tk.Canvas(head, width=38, height=38, bg=BG, highlightthickness=0)
        logo.pack(side="left", padx=(0, 8))
        for i, h in enumerate((5, 11, 17, 9, 4)):
            logo.create_line(3+i*8, 19-h, 3+i*8, 19+h, width=5, capstyle="round",
                             fill=LILAC if i < 3 else GREEN)
        label(head, "JBLibre", INK, 21, "bold").pack(side="left")
        label(head, f"v{__version__}", SOFT, 10).pack(side="left", padx=10, pady=(7,0))
        self.model_label = label(head, "FLIP 7 RS", LILAC, 10, "bold")
        self.model_label.pack(side="right")
        card = tk.Frame(root, bg=CARD, padx=16, pady=10)
        card.pack(fill="x")
        line = tk.Frame(card, bg=CARD)
        line.pack(fill="x")
        label(line, "Serial port", INK, 10, "bold").pack(side="left")
        self.rate = label(line, "3,000,000 baud  ·  8N1", SOFT, 9)
        self.rate.pack(side="right")
        row = tk.Frame(card, bg=CARD)
        row.pack(fill="x", pady=(4, 8))
        self.box = ttk.Combobox(row, textvariable=self.device, width=42, font=(FONT, 10))
        self.box.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.refresh_button = button(row, "Refresh", self.refresh)
        self.refresh_button.pack(side="right")
        label(card, "Firmware profile", INK, 10, "bold").pack(fill="x")
        self.profiles = ttk.Combobox(card, textvariable=self.profile,
                                    values=[*self.models, CHARGE6_PREVIEW], font=(FONT, 10))
        self.profiles.pack(fill="x", pady=(4, 8), ipady=2)
        tools = tk.Frame(card, bg=CARD)
        tools.pack(fill="x")
        tools.columnconfigure((0,1,2), weight=1, uniform="tools")
        for i,(action,title) in enumerate(((Action.LISTEN,"Listen 5 s"),(Action.CHECK,"Check firmware"),
                                           (Action.ATS_CHECK,"Check ATS…"))):
            self.buttons[action] = button(tools, title, lambda a=action:self.start(a))
            self.buttons[action].grid(row=0,column=i,sticky="ew",padx=(4 if i else 0,4 if i<2 else 0))
        self.hint = label(card, "Listen is receive-only. Check firmware tests both wires.", SOFT, 9)
        self.hint.pack(fill="x",pady=(7,0))

        panel = tk.Frame(root, bg=CARD)
        panel.pack(fill="x", pady=(9,0))
        self.accent = tk.Frame(panel, bg=LILAC, width=4)
        self.accent.pack(side="left",fill="y")
        report = tk.Frame(panel, bg=CARD, padx=13, pady=11)
        report.pack(fill="both",expand=True)
        self.status = label(report, "", INK, 14, "bold")
        self.status.pack(fill="x")
        self.detail = label(report, "", height=2, wraplength=455)
        self.detail.pack(fill="x",pady=(3,8))
        tk.Frame(report,bg=FIELD,height=1).pack(fill="x")
        last = tk.Frame(report,bg=CARD)
        last.pack(fill="x",pady=(7,0))
        label(last, "Last toggle", SOFT, 10, "bold").pack(side="left")
        self.history = label(last, "", INK, 10, "bold")
        self.history.pack(side="right")
        self.buttons[Action.TOGGLE] = button(root,"Toggle DSP bypass once",
                                             lambda:self.start(Action.TOGGLE),LILAC)
        self.buttons[Action.TOGGLE].pack(fill="x",pady=(9,6),ipady=2)
        label(root,"Pause playback and set volume to minimum first.", AMBER,10,"bold").pack(fill="x")
        label(root,"Bypass can permanently damage your speaker. If the result is unclear, "
                   "keep playback paused and don’t toggle again.",
              size=9,wraplength=495).pack(fill="x",pady=(3,9))
        foot = tk.Frame(root,bg=BG)
        foot.pack(fill="x")
        self.capture_button = button(foot,"",self.choose_capture)
        self.capture_button.pack(side="left",padx=(0,10))
        self.capture_label = label(foot,"",SOFT,9,wraplength=295)
        self.capture_label.pack(side="left",fill="x",expand=True)
        self.capture_hint()
        for var in (self.device, self.profile):
            var.trace_add("write", self.reset)
        self.refresh()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), 1)

    def capture_hint(self):
        self.capture_button.configure(text="Stop saving" if self.capture_dir else "Save logs…")
        self.capture_label.configure(text=self.log_status or (
            "Saving in " + str(self.capture_dir) if self.capture_dir else
            "Optional local capture. Raw UART logs can include device identifiers."))

    def choose_capture(self):
        if self.busy:
            return
        self.capture_dir = None if self.capture_dir else filedialog.askdirectory(
            parent=self.root, title="Choose a folder for private UART logs") or None
        self.log_status = ""
        self.capture_hint()

    def selected(self):
        name = self.device.get().strip()
        device = self.ports.get(name, name)
        # Keep the ATS latch on the same COM port across spelling changes.
        if device.upper().startswith(("COM", "\\\\.\\COM")):
            try:
                return normalize_port(device)
            except ValueError:
                pass  # Still editing the port field.
        return device

    def selected_profile(self):
        name = self.profile.get().strip()
        if name == CHARGE6_PREVIEW:
            raise ReservedModel(CHARGE6_NOTICE)
        return self.models[name] if name in self.models else flip7_profile(name)

    def show(self, title, detail, color=INK, expand=False):
        self.accent.configure(bg=color if color != INK else LILAC)
        self.status.configure(text=title, fg=color, wraplength=455)
        self.detail.configure(text=detail, height=0 if expand else 2)

    def reset(self, *_):
        if self.busy:
            return
        source = (self.selected(), self.profile.get())
        if source != self.source:
            self.source = source
            self.risk_accepted = False
            self.last_firmware = None
            self.history.configure(text="No request recorded", fg=SOFT)
        self.model_label.configure(text="FLIP 7 RS", fg=LILAC)
        self.hint.configure(text="Listen is receive-only. Check firmware tests both wires.")
        try:
            model = self.selected_profile()
        except ValueError as exc:
            if isinstance(exc, ReservedModel):
                self.model_label.configure(text="CHARGE 6 GG-AQ", fg=AMBER)
                self.hint.configure(text="Preview only. All serial actions are disabled.")
                self.rate.configure(text="UART unverified")
                self.show("Charge 6  ·  Locked", CHARGE6_NOTICE, AMBER, True)
            else:
                self.rate.configure(text="Select a build")
                self.show("Choose the exact firmware", "Select a profile or type a version such as 0.7.6.0.", AMBER)
            for btn in self.buttons.values():
                btn.configure(state="disabled")
            return
        self.rate.configure(text=f"{(model or FLIP7_RS).baud:,} baud  ·  8N1")
        if self.selected() in self.ats_ports:
            self.show("ATS factory mode", ATS_HELP, AMBER, True)
        elif self.profile.get().strip() == ANY:
            self.show("Any version · Experimental",
                      "Unlisted builds allowed. Check firmware first. Matching replies are still required.", AMBER)
        elif model is None and self.selected():
            self.show("Ready to detect firmware",
                      "Toggle verifies firmware automatically. Use Listen to test wiring without sending a command.")
        elif model and model.experimental:
            self.show(f"Experimental · {model.firmware}",
                      "UART tested on 0.7.0.4 and 0.7.6.0. Check this build first.", AMBER)
        elif self.selected():
            self.show("Ready to check", "Toggle checks firmware first. Listen only receives.")
        else:
            self.show("Choose a serial port", "Select an adapter or type a port name. Refresh only lists local ports.")
        for btn in self.buttons.values():
            btn.configure(state="normal" if self.selected() else "disabled")
        if self.selected() in self.ats_ports:
            self.buttons[Action.TOGGLE].configure(state="disabled")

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
        for widget in (self.box, self.refresh_button, self.capture_button, *self.buttons.values()):
            widget.configure(state="disabled" if busy else "normal")
        self.profiles.configure(state="disabled" if busy else "normal")
        if not busy and self.selected() in self.ats_ports:
            self.buttons[Action.TOGGLE].configure(state="disabled")

    def start(self, action):
        if self.busy or self.warning is not None or not self.selected():
            return
        try:
            profile = self.selected_profile()
        except ValueError:
            self.reset()
            return
        port = self.selected()
        if action == Action.TOGGLE and port in self.ats_ports:
            self.show("ATS factory mode", ATS_HELP, AMBER, True)
            return
        if action == Action.ATS_CHECK:
            if not messagebox.askokcancel(
                    "Check an already running ATS session?",
                    f"Use only with a Flip 7 RS on {port}. Pause playback and disconnect other transmitters.\n\n"
                    "This sends TL_DUT_SW_VER once, even on a silent port. It sends no Enter, "
                    "mode change or DSP command. In normal mode the text may remain on the line. "
                    "Restart the speaker normally afterward.",
                    parent=self.root, default=messagebox.CANCEL, icon=messagebox.WARNING):
                return
            self.risk_accepted = False
        if action == Action.TOGGLE and not self.risk_accepted:
            source = self.source

            def resume(accepted):
                self.warning = None
                if accepted and self.source == source:
                    self.risk_accepted = True
                    self.start(Action.TOGGLE)

            self.warning = RiskDialog(self.root, port, resume)
            return
        any_version = self.profile.get().strip() == ANY
        folder = self.capture_dir
        self.log_status = ""
        self.capture_hint()
        self.lock(True)
        self.show("Opening serial port", "Waiting for the speaker…")

        def worker():
            try:
                result = run(port, action, profile=profile, any_version=any_version, capture_dir=folder,
                             progress=lambda s: self.work.put(("progress", s)))
                self.work.put(("done", result))
            except Exception as exc:
                self.work.put(("error", exc))

        threading.Thread(target=worker).start()
        self.root.after(35, self.finish, action, port, any_version)

    def finish(self, action, port, any_version):
        while not self.work.empty():
            kind, value = self.work.get_nowait()
            if kind == "progress":
                if value.startswith("Capture saved in "):
                    self.log_status = "Saved  ·  " + Path(value.removeprefix("Capture saved in ")).name
                    self.capture_hint()
                elif value.startswith("Capture incomplete"):
                    self.log_status = value
                    self.capture_hint()
                else:
                    self.show(value, f"{port}  ·  Waiting for the speaker…", LILAC)
                continue
            stamp = time.strftime("%H:%M:%S")
            if (isinstance(value, FactoryMode) or isinstance(getattr(value, "__cause__", None), FactoryMode)
                    or (isinstance(value, Reception) and value.warning == ATS_HELP)):
                self.ats_ports.add(port)
                self.risk_accepted = False
            if kind == "error":
                if isinstance(value, FactoryMode):
                    title = "ATS factory mode  ·  No toggle sent"
                elif action == Action.ATS_CHECK:
                    title = "ATS check stopped"
                elif action == Action.LISTEN:
                    title = "Listen stopped"
                elif action == Action.CHECK:
                    title = "Connection check stopped"
                elif isinstance(value, ShellError):
                    title = "No toggle sent"
                else:
                    title = "Toggle unconfirmed" if isinstance(value, ToggleUnconfirmed) else "Result unknown"
                    self.risk_accepted = False
                    self.history.configure(text=f"Unconfirmed  ·  {stamp}", fg=AMBER)
                detail = str(value)
                if port in self.ats_ports and not isinstance(value, (FactoryMode, ToggleUnconfirmed)):
                    detail += " Toggle locked until Check firmware succeeds."
                self.show(title, detail, AMBER, True)
            elif isinstance(value, Reception):
                good = value.recognized and not value.warning and not value.non_text
                hint = value.warning or ("RX only. A firmware check tests both wires." if good else
                                         "Check ground, plug orientation and RXD wiring.")
                self.show(value.title, value.summary + "\n" + hint, GREEN if good else AMBER, True)
            elif action == Action.ATS_CHECK:
                self.ats_ports.add(port)
                self.risk_accepted = False
                self.show("ATS confirmed  ·  " + value.firmware,
                          "Unplug the lead, restart normally without holding buttons, reconnect and "
                          "use Check firmware to unlock Toggle.", AMBER, True)
            else:
                if action == Action.CHECK:
                    self.ats_ports.discard(port)
                mode = value.requested_mode
                experiment = any_version or value.firmware not in BENCH_BUILDS
                note = "  ·  Experimental" if experiment else ""
                if self.last_firmware and value.firmware != self.last_firmware:
                    self.risk_accepted = False
                    self.history.configure(text="No request recorded", fg=SOFT)
                self.last_firmware = value.firmware
                if mode:
                    name = "Bypass" if mode == "bypass" else "Normal processing"
                    color = LILAC if mode == "bypass" else GREEN
                    self.history.configure(text=f"{name}  ·  {stamp}", fg=color)
                    title = name + " requested"
                    detail = "Event 63  ·  Path 1" if mode == "bypass" else "Event 62  ·  Path 0"
                    if value.dsp_ack:
                        detail += "  ·  DSP communication OK"
                else:
                    title, detail, color = "Firmware verified", "Check complete. No audio command sent.", GREEN
                self.show(title, f"{value.firmware}{note}  ·  {port}\n{detail}", AMBER if experiment else color)
            self.root.after(500, lambda: self.lock(False))
            return
        self.root.after(35, self.finish, action, port, any_version)

    def close(self):
        if not self.busy:
            self.root.destroy()


def main(*, port=None, profile=None, any_version=False, capture_dir=None):
    root = tk.Tk()
    App(root, port, profile, any_version, capture_dir)
    root.mainloop()
