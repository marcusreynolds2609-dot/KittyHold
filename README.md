# KittyHold 🐾

A cute, lightweight **Windows** utility to toggle “holding” a keyboard key or mouse button — perfect for gaming or repetitive tasks.

## Features
- **Global toggle**: `F8` starts/stops holding from anywhere
- **Targets**: `W`, `A`, `S`, `D`, `E`, `Space`, `Shift`, `Left/Right/Middle Click`
- **Stay Awake**: Always-on-top checkbox
- **Safety**: releases immediately when toggled off or when the window closes
- **High-DPI**: enables Windows DPI awareness for crisp UI
- **Taskbar-friendly**: sets an AppUserModelID for better pinning/grouping when bundled

## Run from source

```powershell
pip install -r requirements.txt
python kittyhold.py
```

## Build an EXE (PyInstaller)

### One-folder build (recommended)

```powershell
pyinstaller --onedir --windowed --clean --noconfirm --name "KittyHold" kittyhold.py
```

Output:
- `dist\KittyHold\KittyHold.exe`

### One-file build

```powershell
pyinstaller --onefile --windowed --clean --noconfirm --name "KittyHold" kittyhold.py
```

## Pin to taskbar
Run the built EXE, then right-click its taskbar icon → **Pin to taskbar**.

