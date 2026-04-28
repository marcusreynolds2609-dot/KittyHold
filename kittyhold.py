"""
KittyHold 🐾 — a polished Windows key/button hold toggle utility.

Features
  - Cute Cat aesthetic (dark UI + soft accent colors)
  - Target dropdown: W, A, S, D, E, Space, Shift, Left/Right/Middle Click
  - Global hotkey: F8 toggles hold from anywhere
  - Always-on-top toggle
  - Safety: releases all held inputs on toggle-off and on exit

Dependencies
  pip install customtkinter pynput

Windows DPI
  Uses `ctypes.windll.shcore.SetProcessDpiAwareness(1)` to keep the UI crisp on
  high-DPI displays (ignored on non-Windows or if unavailable).

Taskbar identity
  Uses `SetCurrentProcessExplicitAppUserModelID` so Windows treats this as a
  standalone app (better pinning/grouping/icon behavior when bundled).
"""

from __future__ import annotations

import ctypes
import threading
from dataclasses import dataclass

import customtkinter as ctk
from pynput import keyboard, mouse


HOTKEY = keyboard.Key.f8

# Theme colors (requested)
SOFT_PINK = "#FFB6C1"
TABBY_ORANGE = "#FFB347"
DIM_GREY = "#9AA0A6"

APP_ID = "KittyHold.KittyHold.App"


def _enable_windows_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
    except Exception:
        # Best-effort; safe to ignore on unsupported systems.
        pass


def _set_windows_app_user_model_id(app_id: str) -> None:
    """
    Force a stable taskbar identity on Windows.

    This helps Windows treat the process as a standalone app, enabling pinning
    and consistent grouping/icon behavior when bundled (e.g., via PyInstaller).
    """
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)  # type: ignore[attr-defined]
    except Exception:
        # Best-effort; safe to ignore on unsupported systems.
        pass


def _key_label(k: object) -> str:
    if isinstance(k, keyboard.Key):
        return k.name.upper()
    if isinstance(k, keyboard.KeyCode):
        return (k.char or "").upper() or "?"
    return str(k)


@dataclass(frozen=True)
class Target:
    kind: str  # "keyboard" | "mouse"
    value: object


class HoldToggleApp:
    def __init__(self) -> None:
        _enable_windows_dpi_awareness()

        # App-wide look
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.root = ctk.CTk()
        self.root.title("KittyHold 🐾")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # State
        self._active = False
        self._lock = threading.RLock()
        self._held: Target | None = None

        # Controllers
        self._kbd = keyboard.Controller()
        self._mouse = mouse.Controller()

        # UI vars
        self.always_on_top_var = ctk.BooleanVar(value=True)
        self.target_var = ctk.StringVar()

        # Build UI
        self._build_ui()
        self._apply_always_on_top()
        self._set_kitty_status(False)

        # Global listener (runs in background thread)
        self._listener = keyboard.Listener(on_press=self._on_global_key_press)
        self._listener.daemon = True
        self._listener.start()

    # ---------------- UI ----------------
    def _build_ui(self) -> None:
        pad = 12
        frm = ctk.CTkFrame(self.root, corner_radius=14)
        frm.grid(row=0, column=0, padx=pad, pady=pad, sticky="nsew")

        frm.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            frm,
            text="KittyHold 🐾",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TABBY_ORANGE,
        )
        title.grid(row=0, column=0, sticky="w", pady=(2, 8))

        # Dropdown
        self._targets = self._make_targets()
        options = list(self._targets.keys())
        self.target_var.set(options[0])

        target_row = ctk.CTkFrame(frm, fg_color="transparent")
        target_row.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        target_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(target_row, text="Target").grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.target_menu = ctk.CTkOptionMenu(
            target_row,
            values=options,
            variable=self.target_var,
            width=210,
            fg_color="#2b2b2b",
            button_color=SOFT_PINK,
            button_hover_color=TABBY_ORANGE,
            dropdown_fg_color="#1f1f1f",
            dropdown_hover_color="#2a2a2a",
        )
        self.target_menu.grid(row=0, column=1, sticky="ew")

        # Kitty status label (main indicator)
        self.kitty_status_label = ctk.CTkLabel(
            frm,
            text="",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
        )
        self.kitty_status_label.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        # Always on top (stay awake)
        self.on_top_chk = ctk.CTkCheckBox(
            frm,
            text="Stay Awake (Always on Top)",
            variable=self.always_on_top_var,
            command=self._apply_always_on_top,
            fg_color=SOFT_PINK,
            hover_color=TABBY_ORANGE,
        )
        self.on_top_chk.grid(row=3, column=0, sticky="w", pady=(0, 8))

        # Footer
        footer = ctk.CTkLabel(
            frm,
            text=f"Global toggle: {_key_label(HOTKEY)}",
            font=ctk.CTkFont(size=12),
            text_color=DIM_GREY,
            anchor="w",
        )
        footer.grid(row=4, column=0, sticky="w")

        # Important: do NOT set "-toolwindow" on Windows if you want a normal
        # taskbar button/pinnable app behavior.

    def _apply_always_on_top(self) -> None:
        self.root.attributes("-topmost", bool(self.always_on_top_var.get()))

    def _set_kitty_status(self, active: bool) -> None:
        self._active = active
        if active:
            self.kitty_status_label.configure(
                text="🐾 Kitty Status: Pouncing! (Active)",
                text_color=SOFT_PINK,
                font=ctk.CTkFont(size=14, weight="bold"),
            )
        else:
            self.kitty_status_label.configure(
                text="💤 Kitty Status: Napping... (Inactive)",
                text_color=DIM_GREY,
                font=ctk.CTkFont(size=14, weight="bold"),
            )

    # ---------------- Targets ----------------
    def _make_targets(self) -> dict[str, Target]:
        # Label -> Target(kind, value)
        return {
            # Keyboard
            "W": Target("keyboard", keyboard.KeyCode.from_char("w")),
            "A": Target("keyboard", keyboard.KeyCode.from_char("a")),
            "S": Target("keyboard", keyboard.KeyCode.from_char("s")),
            "D": Target("keyboard", keyboard.KeyCode.from_char("d")),
            "E": Target("keyboard", keyboard.KeyCode.from_char("e")),
            "Space": Target("keyboard", keyboard.Key.space),
            "Shift": Target("keyboard", keyboard.Key.shift),
            # Mouse
            "Left Click": Target("mouse", mouse.Button.left),
            "Right Click": Target("mouse", mouse.Button.right),
            "Middle Click": Target("mouse", mouse.Button.middle),
        }

    def _selected_target(self) -> Target:
        label = self.target_var.get()
        return self._targets[label]

    # ---------------- Hold logic ----------------
    def toggle(self) -> None:
        with self._lock:
            if self._active:
                self._stop_holding_locked()
                self._ui_call(lambda: self._set_kitty_status(False))
            else:
                target = self._selected_target()
                self._start_holding_locked(target)
                self._ui_call(lambda: self._set_kitty_status(True))

    def _start_holding_locked(self, target: Target) -> None:
        self._release_all_locked()
        self._held = target
        if target.kind == "keyboard":
            self._kbd.press(target.value)  # type: ignore[arg-type]
        elif target.kind == "mouse":
            self._mouse.press(target.value)  # type: ignore[arg-type]
        else:
            self._held = None
            raise ValueError(f"Unknown target kind: {target.kind}")

    def _stop_holding_locked(self) -> None:
        self._release_all_locked()

    def _release_all_locked(self) -> None:
        held = self._held
        self._held = None
        try:
            if held and held.kind == "keyboard":
                self._kbd.release(held.value)  # type: ignore[arg-type]
            elif held and held.kind == "mouse":
                self._mouse.release(held.value)  # type: ignore[arg-type]
        finally:
            self._active = False

    # ---------------- Global hotkey ----------------
    def _on_global_key_press(self, key: object) -> None:
        # Listener thread; never touch UI directly here.
        if key == HOTKEY:
            self.toggle()

    def _ui_call(self, fn) -> None:
        try:
            self.root.after(0, fn)
        except Exception:
            # App is closing; ignore.
            pass

    # ---------------- Shutdown ----------------
    def _on_close(self) -> None:
        with self._lock:
            self._release_all_locked()
        try:
            self._listener.stop()
        except Exception:
            pass
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    _set_windows_app_user_model_id(APP_ID)
    app = HoldToggleApp()
    app.run()


if __name__ == "__main__":
    main()

