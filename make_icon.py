import os
import sys
from tkinter import Image
from PIL import Image, ImageDraw

def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)

S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# background
d.rounded_rectangle((40, 40, S - 40, S - 40), radius=220, fill=(28, 52, 104, 255))

# thodi snow
for x, y, r in [(150, 170, 14), (860, 220, 18), (200, 520, 12), (830, 600, 14), (120, 800, 16), (900, 850, 12)]:
    d.ellipse((x - r, y - r, x + r, y + r), fill=(235, 243, 255, 255))

def ball(cx, cy, r):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(245, 250, 255, 255),
              outline=(190, 212, 240, 255), width=8)

ball(512, 740, 190)    # base
ball(512, 500, 140)    # beech
ball(512, 320, 100)    # sar

for y in (460, 510, 560):                                    # buttons
    d.ellipse((500, y - 12, 524, y + 12), fill=(30, 30, 35, 255))
for x in (480, 544):                                         # aankhein
    d.ellipse((x - 12, 288, x + 12, 312), fill=(30, 30, 35, 255))
d.polygon([(512, 322), (512, 346), (595, 338)], fill=(240, 125, 30, 255))      # gajar ki naak
d.rounded_rectangle((418, 405, 606, 447), radius=18, fill=(200, 40, 55, 255))  # scarf
d.rectangle((562, 430, 598, 525), fill=(200, 40, 55, 255))                     # scarf tail
d.rectangle((402, 205, 622, 238), fill=(30, 30, 35, 255))                      # hat brim
d.rectangle((442, 105, 582, 215), fill=(30, 30, 35, 255))                      # hat crown
d.rectangle((442, 180, 582, 200), fill=(200, 40, 55, 255))                     # hat band

img.save("icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icon.ico ban gaya")