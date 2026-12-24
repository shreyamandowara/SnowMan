import sys
import os
import random
import math
import signal
from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, QSharedMemory
from PySide6.QtWidgets import QApplication, QWidget, QSystemTrayIcon, QMenu
from PySide6.QtGui import (QPainter, QColor, QCursor, QRadialGradient,
                           QBrush, QPen, QPolygonF, QIcon, QPixmap, QAction, QActionGroup)
import ctypes
from ctypes import wintypes
import winreg

def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
GWL_EXSTYLE = -20
GW_OWNER = 4
WS_EX_TOOLWINDOW = 0x00000080

EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindow.restype = wintypes.HWND
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
dwmapi.DwmGetWindowAttribute.argtypes = [
    wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD
]

SKIP_TITLES = {"Program Manager", "SnowOverlay"}
DEBUG = False    # titles print karne ke liye, theek chalne ke baad False kar dena

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

def is_autostart():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, "SnowOverlay")
            return True
    except FileNotFoundError:
        return False

def set_autostart(on):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, "SnowOverlay", 0, winreg.REG_SZ, f'"{sys.executable}"')
        else:
            try:
                winreg.DeleteValue(k, "SnowOverlay")
            except FileNotFoundError:
                pass

def _title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _cloaked(hwnd):
    c = ctypes.c_int(0)
    dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(c), ctypes.sizeof(c))
    return c.value != 0


def _visible_rect(hwnd):
    r = wintypes.RECT()
    dwmapi.DwmGetWindowAttribute(
        hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r)
    )
    return r.left, r.top, r.right, r.bottom


def get_real_windows():
    """Sirf wahi windows jo Alt+Tab me aati hain: [(hwnd, title, x, y, w, h)]"""
    result = []

    def callback(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd) or _cloaked(hwnd):
            return True
        if user32.GetWindow(hwnd, GW_OWNER):                         # kisi aur window ki owned
            return True
        if user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:  # tool window
            return True
        title = _title(hwnd)
        if not title or title in SKIP_TITLES:
            return True
        left, top, right, bottom = _visible_rect(hwnd)
        result.append((hwnd, title, left, top, right - left, bottom - top))
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return result

def compute_segments(windows):
    """Har window ke top edge ka sirf wo hissa jo dikh raha hai: [(hwnd, x1, x2, y)]
    windows z-order me honi chahiye (sabse upar wali pehle)."""
    segments = []
    for i, (hwnd, x, y, w, h) in enumerate(windows):
        if w < 100 or h < 50 or y <= 0:        # chhoti ya maximized: snow nahi, par neeche walon ko dhakegi
            continue
        spans = [(x, x + w)]
        for (_, ax, ay, aw, ah) in windows[:i]:      # jo windows isse upar hain
            if ay <= y <= ay + ah:                   # wo top edge ki height ko cover karti hai
                new_spans = []
                for s1, s2 in spans:
                    if ax + aw <= s1 or ax >= s2:    # x me koi overlap nahi
                        new_spans.append((s1, s2))
                    else:
                        if s1 < ax:
                            new_spans.append((s1, ax))
                        if ax + aw < s2:
                            new_spans.append((ax + aw, s2))
                spans = new_spans
        for s1, s2 in spans:
            segments.append((hwnd, s1, s2, y))
    return segments

class SnowOverlay(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
            | Qt.Tool | Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setGeometry(QApplication.primaryScreen().geometry().adjusted(0,0,0,-3))

        self.t = 0   # wobble ke liye time counter
        self.flakes = []
        for _ in range(120):
            self.flakes.append({
                "x": random.uniform(0, self.width()),
                "y": random.uniform(0, self.height()),
                "speed": random.uniform(1, 3),
                "drift": random.uniform(0.3, 1.2),
                "size": random.uniform(2, 5),
                "phase": random.uniform(0, 6.3),
            })

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)  # ~60 fps

        self.setWindowTitle("SnowOverlay")   # taaki hum apne overlay ko pehchaan ke skip kar sakein

        self.windows = []   # [(hwnd, x, y, w, h), ...]
        self.segments = []
        self.win_timer = QTimer(self)
        self.win_timer.timeout.connect(self.refresh_windows)
        self.win_timer.start(50)            # har 50 ms pe windows ki list update
        self.piles = {}            # hwnd -> {"x": ..., "y": ..., "cols": [...]}
        self.MAX_WIN_PILE = 25     # window pe pile ki max height

        self.COL_W = 4          # har column 4 pixel chauda
        self.MAX_PILE = 40      # pile ki max height
        self.GAIN = 1.0         # snow kitni tezi se jamegi
        self.pile = [0.0] * (self.width() // self.COL_W + 1)

        self.build_mode = False
        self.cur_r = 0.0                 # abhi collect ho rahe snowball ka radius
        self.idle = 0.0                  # mouse kitni der se ruka hai
        self.mouse = QPointF(0, 0)
        self.last_mouse = None
        self.BASE_MAX_R = 50             # sabse bada gola kitna bada ho sakta hai
        self.MIN_R = [24, 18, 12]        # base, beech, sar ka minimum size
        self.GROW = 0.15                 # mouse ke har pixel pe radius kitna badhe
        self.IDLE_SECS = 0.6             # itni der ruko toh gola ban jaata hai
        self.snowmen = []                # complete ho chuke snowmen
        self.cur_man = self.new_man()    # jo abhi ban raha hai
        self.MIN_PILE = 3     # itni snow ho tabhi collect hoga
        self.REACH = 25       # pile ki sataha ke upar itne pixel tak mouse "pile pe" maana jaayega
        self.mode = "snow"                       # "snow" ya "rain"
        self.MELT = 0.02                         # baarish me pile kitni tezi se pighle (0 = pighle hi nahi)
        self.splashes = []
        self.drops = [self.new_drop(True) for _ in range(250)]
        self.refresh_windows()

    def refresh_windows(self):
        dpr = self.devicePixelRatioF()
        rects, titles = [], []
        for hwnd, title, x, y, w, h in get_real_windows():
            rects.append((hwnd, x / dpr, y / dpr, w / dpr, h / dpr))
            titles.append(title[:30])
        self.windows = rects
        self.segments = compute_segments(rects)

        visible = {s[0] for s in self.segments}
        for hwnd, x, y, w, h in rects:
            if hwnd not in visible:
                continue
            n = int(w // self.COL_W) + 1
            pile = self.piles.get(hwnd)
            if pile is None or len(pile["cols"]) != n:          # nayi window ya resize
                self.piles[hwnd] = {"x": x, "y": y, "cols": [0.0] * n}
                continue
            dx = x - pile["x"]
            if abs(dx) > 0.5:                                   # window side me hili
                self.shed_snow(pile, x, y, w, dx)
            pile["x"], pile["y"] = x, y                         # baaki pile window ke saath chale

        for hwnd in list(self.piles):          # band hui windows ki pile hata do
            if hwnd not in visible:
                del self.piles[hwnd]

        if DEBUG and titles != getattr(self, "_last_titles", None):
            print(titles)
            self._last_titles = titles

    def tick(self):
        if self.mode == "rain":
            self.tick_rain()
            return
        self.t += 0.03
        for f in self.flakes:
            prev_y = f["y"]                     
            f["y"] += f["speed"]
            f["x"] += math.sin(self.t + f["phase"]) * f["drift"]
            f["x"] %= self.width()

            # ---- NAYA: window ke top pe landing check ----
            landed = False
            for hwnd, x1, x2, wy in self.segments:
                if not (x1 <= f["x"] <= x2):
                    continue
                pile = self.piles.get(hwnd)
                if pile is None:
                    continue
                col = int((f["x"] - pile["x"]) // self.COL_W)
                if not (0 <= col < len(pile["cols"])):
                    continue
                surface = wy - pile["cols"][col]          # pile ki upar wali sataha
                if prev_y < wy and f["y"] >= surface:     # flake window ke upar tha aur ab surface tak pahunch gaya
                    self.add_window_snow(hwnd, col)
                    landed = True
                    break
            if landed:
                self.respawn(f)
                continue

            col = int(f["x"] // self.COL_W)
            if f["y"] >= self.height() - self.pile[col]:
                self.add_snow(col)
                self.respawn(f)

            self.flakes = [f for f in self.flakes if not f.get("dead")]
        self.update_snowman()
        self.update()

    def add_snow(self, col):
        # beech wale column me zyada, aas-paas me kam, taaki pile smooth bane
        for offset, amount in ((-2, 0.2), (-1, 0.5), (0, 1.0), (1, 0.5), (2, 0.2)):
            i = col + offset
            if 0 <= i < len(self.pile):
                self.pile[i] = min(self.pile[i] + amount * self.GAIN, self.MAX_PILE)

    def add_window_snow(self, hwnd, col):
        cols = self.piles[hwnd]["cols"]
        for offset, amount in ((-2, 0.2), (-1, 0.5), (0, 1.0), (1, 0.5), (2, 0.2)):
            i = col + offset
            if 0 <= i < len(cols):
                cols[i] = min(cols[i] + amount * self.GAIN, self.MAX_WIN_PILE)

    def respawn(self, f):
        if f.get("temp"):          # girti hui snow ke tukde: ek baar land hue toh khatam
            f["dead"] = True
        else:
            f["y"] = 0
            f["x"] = random.uniform(0, self.width())

    def new_man(self):
        return {"x": None, "balls": [], "done": False, "t": 0.0}

    def set_build_mode(self, on):
        self.build_mode = on
        self.cur_r = 0.0
        self.idle = 0.0

    def clear_snowmen(self):
        self.snowmen = []
        self.cur_man = self.new_man()
        self.cur_r = 0.0

    def man_targets(self, man):
        """Har gole ka (x, y) jahan usse hona chahiye: base zameen pe, baaki uske upar."""
        x = man["x"]
        col = max(0, min(int(x) // self.COL_W, len(self.pile) - 1))
        ground = self.height() - self.pile[col]      # tumhari bottom pile ki list
        targets, cy, prev_r = [], ground, 0
        for i, b in enumerate(man["balls"]):
            r = b["r"]
            cy = ground - r if i == 0 else cy - prev_r - r * 0.7   # thoda overlap
            targets.append((x, cy))
            prev_r = r
        return targets

    def on_pile(self):
        x, y = self.mouse.x(), self.mouse.y()
        if not (0 <= x < self.width()):
            return False
        col = min(int(x) // self.COL_W, len(self.pile) - 1)
        h = self.pile[col]
        return h >= self.MIN_PILE and y >= self.height() - h - self.REACH

    def place_ball(self, man):
        if man["x"] is None:                         # pehla gola: yahin snowman khada hoga
            man["x"] = max(70, min(self.width() - 70, self.mouse.x()))
        man["balls"].append({"x": self.mouse.x(), "y": self.mouse.y(), "r": self.cur_r})
        self.cur_r = 0.0
        self.idle = 0.0

    def update_snowman(self):
        for man in self.snowmen:
            man["t"] += 0.016

        # --- mouse ki position aur speed ---
        self.mouse = QPointF(self.mapFromGlobal(QCursor.pos()))
        if self.last_mouse is None:
            self.last_mouse = QPointF(self.mouse)
        dist = math.hypot(self.mouse.x() - self.last_mouse.x(),
                        self.mouse.y() - self.last_mouse.y())
        self.last_mouse = QPointF(self.mouse)

        # --- snow collect karo ---
        man = self.cur_man
        stage = len(man["balls"])
        if self.build_mode and stage < 3:
            max_r = self.BASE_MAX_R if stage == 0 else man["balls"][-1]["r"] * 0.8
            if self.on_pile():
                if dist > 1.0:
                    self.cur_r = min(max_r, self.cur_r + dist * self.GROW)
                    self.idle = 0.0
                else:
                    self.idle += 0.016
                if self.idle >= self.IDLE_SECS and self.cur_r >= self.MIN_R[stage]:
                    self.place_ball(man)
            else:
                self.cur_r *= 0.9              # pile se bahar gaye toh gola pighal jaata hai
                self.idle = 0.0
                if self.cur_r < 1:
                    self.cur_r = 0.0

        # --- golay apni jagah (stack) me glide karte hain ---
        for m in self.snowmen + [self.cur_man]:
            if not m["balls"]:
                continue
            for b, (tx, ty) in zip(m["balls"], self.man_targets(m)):
                b["x"] += (tx - b["x"]) * 0.15
                b["y"] += (ty - b["y"]) * 0.15

        # --- teeno gole stack ho gaye? toh snowman ban gaya ---
        man = self.cur_man
        if len(man["balls"]) == 3:
            targets = self.man_targets(man)
            if all(abs(b["x"] - tx) < 1.5 and abs(b["y"] - ty) < 1.5
                for b, (tx, ty) in zip(man["balls"], targets)):
                man["done"] = True
                man["t"] = 0.0
                self.snowmen.append(man)
                self.cur_man = self.new_man()
                if len(self.snowmen) > 4:                   # max 4 snowmen
                    self.snowmen.pop(0)

    def shed_snow(self, pile, new_x, new_y, w, dx):
        cols = pile["cols"]
        k = min(len(cols), int(abs(dx) // self.COL_W) + 1)   # kitne columns ki snow girti hai
        if dx > 0:                                           # window right gayi -> left kinara
            idx = range(0, k)
            edge_x = new_x
            side = -1
        else:                                                # window left gayi -> right kinara
            idx = range(len(cols) - k, len(cols))
            edge_x = new_x + w
            side = 1

        spawned = 0
        for i in idx:
            h = cols[i]
            cols[i] = 0.0
            for _ in range(max(1, int(h // 4)) if h > 0 else 0):
                if spawned >= 40:                            # ek baar me zyada flakes nahi
                    break
                ex = edge_x + side * random.uniform(1, 6)    # kinare se thoda bahar, taaki window pe dobara na ruke
                if not (0 <= ex < self.width()):
                    continue
                self.flakes.append({
                    "x": ex, "y": new_y - random.uniform(0, h + 1),
                    "speed": random.uniform(1.5, 3.5), "drift": 0.1,
                    "size": random.uniform(2, 4), "phase": random.uniform(0, 6.28),
                    "temp": True,
                })
                spawned += 1

    def draw_ball(self, p, cx, cy, r):
        g = QRadialGradient(cx - r * 0.35, cy - r * 0.35, r * 1.4)
        g.setColorAt(0.0, QColor(255, 255, 255))
        g.setColorAt(1.0, QColor(196, 216, 240))
        p.setPen(QPen(QColor(170, 195, 225), 1))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), r, r)

    def draw_snowmen(self, p):
        for man in self.snowmen + [self.cur_man]:
            balls = man["balls"]
            if not balls:
                continue
            p.save()
            for b in balls:
                self.draw_ball(p, b["x"], b["y"], b["r"])
            if man["done"]:
                self.draw_decor(p, man)
            p.restore()

    def draw_decor(self, p, man):
        base, mid, head = man["balls"]
        t = man["t"]
        hx, hy, hr = head["x"], head["y"], head["r"]
        mx, my, mr = mid["x"], mid["y"], mid["r"]
        x = min(1.0, t / 1.6)
        prog = x * x * (3 - 2 * x)        # smoothstep: 0 se 1 tak dheere dheere
        p.setOpacity(prog)
        coal = QColor(30, 30, 35)
        red = QColor(200, 40, 55)

        # stick arms (right wala shuru me wave karta hai)
        p.setPen(QPen(QColor(110, 70, 35), max(2.0, mr * 0.09), Qt.SolidLine, Qt.RoundCap))
        for side in (-1, 1):
            sx, sy = mx + side * mr * 1.2, my - mr * 0.2
            wave = math.sin(t * 6) * mr * 0.3 * max(0.0, 1 - t / 4) * prog if side == 1 else 0
            full_x, full_y = mx + side * mr * 1.9, my - mr * 0.8 + wave
            ex, ey = sx + (full_x - sx) * prog, sy + (full_y - sy) * prog   # haath dheere bahar aate hain
            p.drawLine(QPointF(sx, sy), QPointF(ex, ey))
            fx, fy = sx + (ex - sx) * 0.6, sy + (ey - sy) * 0.6
            p.drawLine(QPointF(fx, fy), QPointF(fx + side * mr * 0.3 * prog, fy - mr * 0.35 * prog))

        # buttons
        p.setPen(Qt.NoPen)
        p.setBrush(coal)
        for i in range(3):
            p.drawEllipse(QPointF(mx, my - mr * 0.4 + i * mr * 0.4), mr * 0.08, mr * 0.08)

        # scarf + hilta hua tail
        ny = hy + hr * 0.9
        p.setBrush(red)
        p.drawRoundedRect(QRectF(hx - hr * 0.85, ny - hr * 0.16, hr * 1.7, hr * 0.32), hr * 0.15, hr * 0.15)
        p.setBrush(QColor(255, 255, 255, 220))
        for k in (-0.45, 0.0, 0.45):                                     # safed stripes
            p.drawRect(QRectF(hx + k * hr - hr * 0.04, ny - hr * 0.16, hr * 0.08, hr * 0.32))
        sway = math.sin(t * 2.5) * hr * 0.12
        x0 = hx + hr * 0.4
        p.setBrush(red)
        p.drawPolygon(QPolygonF([QPointF(x0, ny), QPointF(x0 + hr * 0.38, ny),
                                QPointF(x0 + hr * 0.38 + sway, ny + hr), QPointF(x0 + sway, ny + hr)]))

        # aankhein (kabhi kabhi blink)
        eye_y = hy - hr * 0.18
        blink = (t % 4.0) < 0.12
        for side in (-1, 1):
            ex = hx + side * hr * 0.33
            if blink:
                p.setPen(QPen(coal, max(1.5, hr * 0.05), Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(ex - hr * 0.09, eye_y), QPointF(ex + hr * 0.09, eye_y))
                p.setPen(Qt.NoPen)
            else:
                p.setBrush(coal)
                p.drawEllipse(QPointF(ex, eye_y), hr * 0.09, hr * 0.09)

        # cheeks
        p.setBrush(QColor(255, 120, 140, 110))
        for side in (-1, 1):
            p.drawEllipse(QPointF(hx + side * hr * 0.55, hy + hr * 0.25), hr * 0.14, hr * 0.14)

        # gajar ki naak
        p.setBrush(QColor(240, 125, 30))
        p.drawPolygon(QPolygonF([QPointF(hx, hy - hr * 0.02), QPointF(hx, hy + hr * 0.18),
                                QPointF(hx + hr * 0.55, hy + hr * 0.14)]))

        # muskaan
        p.setBrush(coal)
        for k in range(-2, 3):
            p.drawEllipse(QPointF(hx + k * hr * 0.15, hy + hr * 0.55 - k * k * hr * 0.035),
                        hr * 0.04, hr * 0.04)

        # top hat
        top = hy - hr * 0.85
        p.setBrush(coal)
        p.drawRoundedRect(QRectF(hx - hr * 0.85, top - hr * 0.08, hr * 1.7, hr * 0.18), hr * 0.08, hr * 0.08)
        p.drawRoundedRect(QRectF(hx - hr * 0.5, top - hr * 0.85, hr, hr * 0.85), hr * 0.06, hr * 0.06)
        p.setBrush(red)
        p.drawRect(QRectF(hx - hr * 0.5, top - hr * 0.22, hr, hr * 0.14))

    def set_rain(self, on):
        self.mode = "rain" if on else "snow"
        self.cur_r = 0.0

    def new_drop(self, initial=False):
        speed = random.uniform(7, 17)
        return {
            "x": random.uniform(-self.height() * 0.2, self.width()),   # tirchi girne ki wajah se left se bhi shuru
            "y": random.uniform(0, self.height()) if initial else random.uniform(-150, 0),
            "vy": speed,
            "vx": speed * 0.2,                                         # thodi tirchi (hawa)
        }

    def add_splash(self, x, y):
        if len(self.splashes) > 150:                                   # bahut zyada ho jaayein toh skip
            return
        self.splashes.append({
            "x": x, "y": y, "age": 0.0,
            "bits": [(random.uniform(-40, 40), random.uniform(-110, -60)) for _ in range(3)],
        })

    def tick_rain(self):
        H, W = self.height(), self.width()
        for d in self.drops:
            prev_y = d["y"]
            d["y"] += d["vy"]
            d["x"] += d["vx"]
            surface = None

            # windows ke top pe
            for hwnd, x1, x2, wy in self.segments:
                if not (x1 <= d["x"] <= x2):
                    continue
                pile = self.piles.get(hwnd)
                h = 0.0
                if pile:
                    c = int((d["x"] - pile["x"]) // self.COL_W)
                    if 0 <= c < len(pile["cols"]):
                        h = pile["cols"][c]
                if prev_y < wy and d["y"] >= wy - h:
                    surface = wy - h
                    break

            # screen ke neeche (pile ki sataha pe)
            if surface is None:
                c = max(0, min(int(d["x"]) // self.COL_W, len(self.pile) - 1))
                if d["y"] >= H - self.pile[c]:
                    surface = H - self.pile[c]

            if surface is not None:
                if 0 <= d["x"] < W:
                    self.add_splash(d["x"], surface)
                d.update(self.new_drop())

        # splashes ki umar badhao, purane hata do
        for s in self.splashes:
            s["age"] += 0.016
        self.splashes = [s for s in self.splashes if s["age"] < 0.35]

        # baarish me piles pighalti hain
        m = self.MELT
        self.pile = [max(0.0, h - m) for h in self.pile]
        for pl in self.piles.values():
            pl["cols"] = [max(0.0, h - m) for h in pl["cols"]]

        # window drag se nikle snow ke tukde yahan bekaar hain
        self.flakes = [f for f in self.flakes if not f.get("temp")]

        self.update_snowman()
        self.update()

    def draw_rain(self, p):
        if self.mode != "rain":
            return
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(170, 200, 255, 170), 1.4, Qt.SolidLine, Qt.RoundCap))
        for d in self.drops:
            p.drawLine(QPointF(d["x"], d["y"]),
                    QPointF(d["x"] - d["vx"] * 0.9, d["y"] - d["vy"] * 0.9))
        for s in self.splashes:
            k = s["age"] / 0.35
            alpha = int(200 * (1 - k))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(190, 215, 255, alpha), 1))
            rx = 2 + k * 10
            p.drawEllipse(QPointF(s["x"], s["y"]), rx, rx * 0.35)        # ripple
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(190, 215, 255, alpha))
            for vx, vy in s["bits"]:                                     # chhote chheente
                a = s["age"]
                p.drawEllipse(QPointF(s["x"] + vx * a, s["y"] + vy * a + 350 * a * a), 1.2, 1.2)
        p.setPen(Qt.NoPen)

    def make_flake(self):
        return {
            "x": random.uniform(0, self.width()),
            "y": random.uniform(-self.height(), 0),
            "speed": random.uniform(1, 3),
            "drift": random.uniform(0.3, 1.2),
            "size": random.uniform(2, 5),
            "phase": random.uniform(0, 6.3),
        }

    def set_snow_amount(self, n):
        normal = [f for f in self.flakes if not f.get("temp")]
        temp = [f for f in self.flakes if f.get("temp")]      # girte hue snow ke tukde chhedna nahi
        while len(normal) < n:
            normal.append(self.make_flake())
        self.flakes = normal[:n] + temp

    def set_rain_amount(self, n):
        while len(self.drops) < n:
            self.drops.append(self.new_drop(True))
        self.drops = self.drops[:n]

    def set_intensity(self, snow, rain):
        self.set_snow_amount(snow)
        self.set_rain_amount(rain)

    def set_paused(self, on):
        if on:
            self.timer.stop()
            self.win_timer.stop()
            self.hide()
        else:
            self.show()
            self.timer.start()          # pehle wala interval hi use hoga
            self.win_timer.start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 220))

        p.setBrush(QColor(255, 255, 255, 235))
        for i, h in enumerate(self.pile):
            if h > 0:
                p.drawRect(i * self.COL_W, int(self.height() - h), self.COL_W, int(h) + 1)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 235))
        for hwnd, x1, x2, wy in self.segments:
            pile = self.piles.get(hwnd)
            if not pile:
                continue
            for i, h in enumerate(pile["cols"]):
                cx = pile["x"] + i * self.COL_W
                if h > 0 and cx + self.COL_W > x1 and cx < x2:   # sirf visible hissa
                    p.drawRect(int(cx), int(wy - h), self.COL_W, int(h) + 1)

        if self.build_mode and len(self.cur_man["balls"]) < 3:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(140, 205, 255, 90))          # pile pe halka neela glow
            for i, h in enumerate(self.pile):
                if h >= self.MIN_PILE:
                    p.drawRect(i * self.COL_W, int(self.height() - h), self.COL_W, int(h) + 1)
        if self.mode == "snow":
            for f in self.flakes:
                p.drawEllipse(QPointF(f["x"], f["y"]), f["size"], f["size"])

        self.draw_rain(p)
        self.draw_snowmen(p)
        if self.build_mode and self.cur_r > 2:
            self.draw_ball(p, self.mouse.x(), self.mouse.y(), self.cur_r)

app = QApplication(sys.argv)

lock = QSharedMemory("SnowOverlaySingleInstance")
if not lock.create(1):          # pehle se chal raha hai
    sys.exit(0)
w = SnowOverlay()
w.show()

tray = QSystemTrayIcon(QIcon(resource_path("icon.ico")), app)
tray.setToolTip("SnowOverlay")

menu = QMenu()
build_action = QAction("Build snowman ⛄")
build_action.setCheckable(True)
build_action.toggled.connect(w.set_build_mode)
menu.addAction(build_action)

clear_action = QAction("Clear snowmen")
clear_action.triggered.connect(w.clear_snowmen)
menu.addAction(clear_action)

rain_action = QAction("Rain mode 🌧️")
rain_action.setCheckable(True)
rain_action.toggled.connect(w.set_rain)
menu.addAction(rain_action)

pause_action = QAction("Pause ⏸️")
pause_action.setCheckable(True)
pause_action.toggled.connect(w.set_paused)
menu.addAction(pause_action)

intensity_menu = menu.addMenu("Intensity")
group = QActionGroup(intensity_menu)
group.setExclusive(True)
for label, snow, rain in (("Light", 60, 100), ("Medium", 120, 250), ("Heavy", 250, 450)):
    act = QAction(label, intensity_menu)
    act.setCheckable(True)
    act.triggered.connect(lambda checked=False, s=snow, r=rain: w.set_intensity(s, r))
    group.addAction(act)
    intensity_menu.addAction(act)
    if label == "Medium":
        act.setChecked(True)

if getattr(sys, "frozen", False):          # sirf .exe me dikhega
    auto_action = QAction("Start with Windows")
    auto_action.setCheckable(True)
    auto_action.setChecked(is_autostart())
    auto_action.toggled.connect(set_autostart)
    menu.addAction(auto_action)

quit_action = QAction("Quit")
quit_action.triggered.connect(app.quit)
menu.addAction(quit_action)
tray.setContextMenu(menu)
tray.show()
signal.signal(signal.SIGINT, signal.SIG_DFL)
sys.exit(app.exec())
