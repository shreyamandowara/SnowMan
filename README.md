<div align="center">

# ❄️ SnowOverlay

**A transparent snow & rain overlay for your Windows desktop. The snow actually settles on your open windows, and you can build a snowman with your mouse.**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/Qt-PySide6-41CD52?logo=qt&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?logo=windows&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

<img src="assets/demo.gif" alt="SnowOverlay demo" width="720">

</div>

---

## ✨ Features

- 🌨️ **Falling snow** over the whole screen on a transparent, always-on-top, **click-through** overlay, so you keep working as usual.
- 🏔️ **Snow settles** at the bottom of the screen and on top of your open windows. Hidden parts of windows stay clean.
- 🪟 **Drag a window** and the snow on its edge slides off and falls down.
- ⛄ **Build a snowman**: roll your cursor over the snow pile to collect snow, stop to make a ball, stack three balls and the snowman comes to life (scarf, top hat, blinking eyes, waving stick arm).
- 🌧️ **Rain mode** with splashes and ripples. The snow piles slowly melt away.
- 🎛️ **System tray controls**: pause, intensity (light / medium / heavy), rain toggle, clear snowmen, start with Windows, quit.
- 🛡️ **Single instance**, and **Pause** stops all timers so it uses no CPU.

## 📥 Download

1. Open the [latest release](https://github.com/shreyamandowara/SnowOverlay/releases/latest).
2. Download **`SnowOverlay-Setup.exe`** and run it.
3. Windows may show **"Unknown publisher"** because the installer isn't code-signed. Click **More info → Run anyway**.

> Windows 10/11 only. Primary monitor only (for now).

## 🎮 How to use

Look for the snowman icon in the system tray (it may be hidden under the **^** arrow) and right-click it.

| Menu item | What it does |
|---|---|
| **Pause** | Hides the overlay and stops all timers |
| **Intensity** | Light / Medium / Heavy amount of snow and rain |
| **Rain mode** | Switches between snow and rain |
| **Build snowman** | Turns on snowman building (see below) |
| **Clear snowmen** | Removes all snowmen |
| **Start with Windows** | Launches the overlay at login (installed `.exe` only) |
| **Quit** | Closes the app |

**Building a snowman**

1. Let some snow pile up at the bottom of the screen, then tick **Build snowman**. The pile glows light blue.
2. Move your mouse over the pile. A snowball grows under the cursor as you move.
3. Stop for a moment and the ball drops into place. Make a second and a third (each one a bit smaller).
4. When the third ball is stacked, the snowman fades in with all its details.

## 🛠️ Run from source

```bash
git clone https://github.com/shreyamandowara/SnowOverlay.git
cd SnowOverlay
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

The overlay is click-through, so stop it from the tray menu (**Quit**) or press `Ctrl+C` in the terminal.

## 📦 Build the `.exe` and installer

```bash
pip install pyinstaller pillow
python make_icon.py        # generates icon.ico
python -m PyInstaller --noconsole --noconfirm --name SnowOverlay --icon icon.ico --add-data "icon.ico;." main.py
```

The app is created in `dist/SnowOverlay/`. For a single `Setup.exe`, open `snow.iss` in [Inno Setup](https://jrsoftware.org/isinfo.php) and choose **Build → Compile**. The installer appears in `Output/`.

## 🧠 How it works

- **Overlay window:** a frameless, translucent, always-on-top Qt window with `WindowTransparentForInput`, so mouse clicks go through to the apps below.
- **Animation loop:** a `QTimer` runs about 60 times per second. `tick()` updates the simulation and `paintEvent()` draws it with `QPainter`.
- **Snow piles:** the screen (and each window top) is split into narrow columns. Each column stores a snow height, and landing flakes add snow to the nearby columns for a smooth pile.
- **Desktop awareness:** open windows are read through the Win32 API (`EnumWindows`, DWM frame bounds) with `ctypes`. Only real, visible windows are used, and windows covered by others are cut out using z-order.
- **DPI scaling:** window coordinates are divided by the screen's device pixel ratio so snow lines up with title bars.
- **Window dragging:** when a window moves sideways, the snow on its trailing edge is turned back into falling flakes.
- **Snowman builder:** the cursor is polled with `QCursor.pos()`, and a small state machine handles collecting, placing, stacking and the final fade-in.
- **Packaging:** PyInstaller for the `.exe`, Inno Setup for the installer, and `winreg` for the optional start-with-Windows entry.

## 🗂️ Project structure

```
SnowOverlay/
├── main.py              # the whole app (overlay, simulation, tray menu)
├── make_icon.py         # generates icon.ico with Pillow
├── icon.ico             # app and tray icon
├── snow.iss             # Inno Setup installer script
├── requirements.txt
├── assets/              # screenshots and demo GIF
├── LICENSE
└── README.md
```

## ⚠️ Known limitations

- Windows only (it uses the Win32 API).
- Only the primary monitor is covered.
- Fullscreen games and apps may draw over the overlay.
- The installer is unsigned, so Windows SmartScreen shows a warning.

## 🗺️ Roadmap

- [ ] Multi-monitor support
- [ ] Snowman that can stand on top of windows
- [ ] Event-based window tracking (`SetWinEventHook`) instead of polling
- [ ] Frame-rate independent animation (delta time)
- [ ] Remember settings between runs

## 🙏 Inspiration

Inspired by macOS desktop snow apps such as Festivitas.

## 📄 License

Released under the [MIT License](LICENSE).

---

<div align="center">

Made with ❄️ by **Bittu**. If you like it, give the repo a ⭐

</div>
