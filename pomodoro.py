import tkinter as tk
from tkinter import ttk
import threading
import time
import winsound

from plyer import notification
import pystray
from PIL import Image, ImageDraw


class PomodoroApp:
    FOCUS = "Focus"
    BREAK = "Break"

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Pomodoro Timer")
        self.root.geometry("360x420")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.minimize_to_tray)

        self.running = False
        self.paused = False
        self.session_type = self.FOCUS
        self.remaining = 25 * 60
        self.standup_remaining = 45 * 60
        self.cycle_count = 0

        self.tray_icon = None

        self._build_ui()
        self._update_display()
        self._update_standup_label()

    # ── UI ────────────────────────────────────────────────────

    def _build_ui(self):
        config_frame = ttk.LabelFrame(self.root, text="Settings", padding=10)
        config_frame.pack(fill="x", padx=12, pady=(12, 0))

        ttk.Label(config_frame, text="Focus (min):").grid(row=0, column=0, sticky="w")
        self.focus_var = tk.IntVar(value=25)
        ttk.Spinbox(config_frame, from_=1, to=120, textvariable=self.focus_var,
                    width=5).grid(row=0, column=1, padx=(4, 12))

        ttk.Label(config_frame, text="Break (min):").grid(row=0, column=2, sticky="w")
        self.break_var = tk.IntVar(value=5)
        ttk.Spinbox(config_frame, from_=1, to=60, textvariable=self.break_var,
                    width=5).grid(row=0, column=3, padx=(4, 12))

        ttk.Label(config_frame, text="Stand-up (min):").grid(row=0, column=4, sticky="w")
        self.standup_var = tk.IntVar(value=45)
        ttk.Spinbox(config_frame, from_=5, to=180, textvariable=self.standup_var,
                    width=5).grid(row=0, column=5, padx=(4, 0))

        self.session_label = ttk.Label(self.root, text=self.FOCUS, font=("", 16))
        self.session_label.pack(pady=(24, 0))

        self.timer_label = ttk.Label(self.root, text="25:00", font=("Consolas", 56))
        self.timer_label.pack(pady=(0, 4))

        self.standup_label = ttk.Label(self.root, text="", foreground="gray")
        self.standup_label.pack()

        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(pady=(20, 12))

        self.start_btn = ttk.Button(btn_frame, text="Start", command=self.start)
        self.start_btn.pack(side="left", padx=4)

        self.pause_btn = ttk.Button(btn_frame, text="Pause", command=self.pause, state="disabled")
        self.pause_btn.pack(side="left", padx=4)

        ttk.Button(btn_frame, text="Reset", command=self.reset).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Skip", command=self.skip).pack(side="left", padx=4)

        self.status_label = ttk.Label(self.root, text="Ready", foreground="gray")
        self.status_label.pack(pady=(4, 0))

        self.cycle_label = ttk.Label(self.root, text="Cycles: 0", foreground="gray")
        self.cycle_label.pack()

    # ── Timer logic ───────────────────────────────────────────

    def _timer_loop(self):
        while self.running:
            if not self.paused:
                time.sleep(1)
                self.remaining -= 1
                self.standup_remaining -= 1
                self.root.after(0, self._on_tick)
            else:
                time.sleep(0.2)

    def _on_tick(self):
        self._update_display()
        self._update_standup_label()

        if self.standup_remaining <= 0:
            self._fire_standup()

        if self.remaining <= 0:
            self._fire_session_end()

    def _fire_standup(self):
        self.standup_remaining = self.standup_var.get() * 60
        self._notify("Stand Up!", "You've been sitting too long. Time to stretch!")
        winsound.MessageBeep(0xFFFFFFFF)
        self._update_standup_label()

    def _fire_session_end(self):
        if self.session_type == self.FOCUS:
            self.cycle_count += 1
            self.cycle_label.config(text=f"Cycles: {self.cycle_count}")
            self.session_type = self.BREAK
            self.remaining = self.break_var.get() * 60
            self._notify("Break Time!", "Focus session done. Take a short break.")
        else:
            self.session_type = self.FOCUS
            self.remaining = self.focus_var.get() * 60
            self._notify("Back to Work!", "Break is over. Start focusing.")

        winsound.MessageBeep(0xFFFFFFFF)
        self.session_label.config(text=self.session_type)
        self._update_display()

    # ── Controls ─────────────────────────────────────────────

    def start(self):
        if not self.running:
            self.running = True
            self.paused = False
            if self.remaining <= 0:
                self.remaining = self.focus_var.get() * 60
                self.session_type = self.FOCUS
            self.session_label.config(text=self.session_type)
            thread = threading.Thread(target=self._timer_loop, daemon=True)
            thread.start()
        elif self.paused:
            self.paused = False
        self._set_button_states(running=True, paused=False)
        self.status_label.config(text="Running")

    def pause(self):
        self.paused = True
        self._set_button_states(running=True, paused=True)
        self.status_label.config(text="Paused")

    def reset(self):
        self.running = False
        self.paused = False
        self.session_type = self.FOCUS
        self.remaining = self.focus_var.get() * 60
        self.standup_remaining = self.standup_var.get() * 60
        self.session_label.config(text=self.FOCUS)
        self._set_button_states(running=False, paused=False)
        self.status_label.config(text="Ready")
        self._update_display()
        self._update_standup_label()

    def skip(self):
        self.remaining = 0
        if not self.running:
            self.start()
        elif self.paused:
            self.start()

    # ── Helpers ──────────────────────────────────────────────

    @staticmethod
    def _fmt_mmss(seconds):
        m, s = divmod(max(seconds, 0), 60)
        return f"{m:02d}:{s:02d}"

    def _set_button_states(self, running, paused):
        self.start_btn.config(state="disabled" if running and not paused else "normal")
        self.pause_btn.config(state="normal" if running and not paused else "disabled")

    def _update_display(self):
        self.timer_label.config(text=self._fmt_mmss(self.remaining))

    def _update_standup_label(self):
        self.standup_label.config(
            text=f"Next stand-up reminder in {self._fmt_mmss(self.standup_remaining)}"
        )

    def _notify(self, title, message):
        try:
            notification.notify(title=title, message=message, app_name="Pomodoro", timeout=8)
        except Exception:
            pass

    # ── System tray ──────────────────────────────────────────

    def minimize_to_tray(self):
        self.root.withdraw()
        if self.tray_icon is None:
            threading.Thread(target=self._run_tray, daemon=True).start()

    def _run_tray(self):
        img = self._tray_image()
        menu = pystray.Menu(
            pystray.MenuItem("Show", self.restore_from_tray, default=True),
            pystray.MenuItem("Start", self._tray_start),
            pystray.MenuItem("Pause", self._tray_pause),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit", self._tray_quit),
        )
        self.tray_icon = pystray.Icon("pomodoro", img, "Pomodoro", menu)
        self.tray_icon.run()

    def _tray_image(self):
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse([4, 4, 60, 60], fill="#E74C3C", outline="#C0392B", width=3)
        draw.ellipse([22, 12, 28, 18], fill="white")
        draw.rectangle([24, 14, 26, 32], fill="white")
        draw.rectangle([24, 26, 36, 28], fill="white")
        return img

    def _tray_start(self):
        self.root.after(0, self.start)

    def _tray_pause(self):
        self.root.after(0, self.pause)

    def restore_from_tray(self):
        self.root.after(0, self._restore)

    def _restore(self):
        if self.tray_icon:
            self.tray_icon.stop()
            self.tray_icon = None
        self.root.deiconify()

    def _tray_quit(self):
        self.root.after(0, self.quit_app)

    def quit_app(self):
        self.running = False
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    PomodoroApp().run()
