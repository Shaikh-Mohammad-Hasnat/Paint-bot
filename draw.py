"""Paint bot: image -> SVG line drawing -> drawn by the mouse with a slightly human hand.

Usage:  python draw.py photo.jpg
Stop anytime: just move the mouse yourself, or Ctrl+C.
"""
import ctypes
import math
import random
import sys
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

import cv2
import numpy as np

WORK_SIZE = 500      # image is shrunk so its long side is this many px (fewer pixels = faster)
MIN_STROKE = 12      # ignore edge pieces shorter than this (noise / specks)
SIMPLIFY = 1.2       # how much to straighten lines; higher = fewer points
STEP = 5             # screen px per mouse move while drawing
MOVE_DELAY = 0.003   # seconds per move; raise it if Paint skips parts of lines
JITTER = 0.6         # hand wobble in px
OFFSET = 1.5         # each stroke starts a little off target, like a real hand
TAKEOVER = 12        # real mouse this far from where we put it = user grabbed it

# Real pixels everywhere, so the selection window, the cursor and our moves all agree
ctypes.windll.shcore.SetProcessDpiAwareness(2)
user32 = ctypes.windll.user32
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND

LEFT_DOWN, LEFT_UP = 0x0002, 0x0004
MOVE_ABS = 0x0001 | 0x8000 | 0x4000  # move + absolute + whole virtual desktop (multi-monitor)
VX, VY, VW, VH = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))


class UserTookOver(Exception):
    pass


# ---------- mouse (raw Windows input) ----------

def cursor():
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def send_move(x, y):
    # A real input event, so Paint sees a drag. SetCursorPos (what pyautogui uses)
    # teleports the cursor and Paint misses most of the line.
    user32.mouse_event(MOVE_ABS, round((x - VX) * 65535 / (VW - 1)),
                       round((y - VY) * 65535 / (VH - 1)), 0, 0)


def left(flag):
    user32.mouse_event(flag, 0, 0, 0, 0)


# ---------- image -> strokes -> SVG ----------

def image_to_strokes(path):
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        sys.exit(f"Can't read image: {path}")
    scale = WORK_SIZE / max(img.shape)
    img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    img = cv2.GaussianBlur(img, (5, 5), 0)

    # Otsu picks the threshold for this image, so no manual tuning per photo
    hi, _ = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    edges = cv2.Canny(img, hi * 0.5, hi)

    # A 1-px edge's contour goes out and comes back along the same pixels.
    # `seen` makes every edge pixel get drawn once, in a single O(edge pixels) pass.
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    seen = np.zeros(edges.shape, bool)
    strokes = []

    def keep(run):
        if len(run) >= MIN_STROKE:
            pts = cv2.approxPolyDP(np.array(run, np.int32).reshape(-1, 1, 2), SIMPLIFY, False)
            strokes.append(pts.reshape(-1, 2).tolist())

    for c in contours:
        run, prev = [], None
        for x, y in c.reshape(-1, 2).tolist():
            if seen[y, x]:
                if run:
                    run.append((x, y))  # end on the old line so junctions join up
                    keep(run)
                    run = []
            else:
                if not run and prev:
                    run.append(prev)
                seen[y, x] = True
                run.append((x, y))
            prev = (x, y)
        keep(run)

    strokes.sort(key=lambda s: s[0][1])  # top to bottom, like a person would
    return strokes, (img.shape[1], img.shape[0])


def save_svg(strokes, size, out):
    w, h = size
    paths = "\n".join('<path d="M' + " L".join(f"{x},{y}" for x, y in s) + '"/>' for s in strokes)
    out.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'fill="none" stroke="black" stroke-linecap="round" stroke-linejoin="round">\n'
        f'<rect width="{w}" height="{h}" fill="white" stroke="none"/>\n{paths}\n</svg>\n'
    )


# ---------- pick the area ----------

def select_area():
    """Dim full-screen overlay. Drag a box over Paint's canvas; Esc cancels."""
    root = tk.Tk()
    root.attributes("-fullscreen", True)
    root.attributes("-topmost", True)
    root.attributes("-alpha", 0.35)
    cv = tk.Canvas(root, bg="black", highlightthickness=0, cursor="crosshair")
    cv.pack(fill="both", expand=True)
    cv.create_text(root.winfo_screenwidth() // 2, 60, fill="white", font=("Segoe UI", 20),
                   text="Drag a box where the drawing should go   (Esc = cancel)")
    state = {}

    def press(e):
        state["start"] = (e.x_root, e.y_root)
        state["rect"] = cv.create_rectangle(e.x, e.y, e.x, e.y, outline="red", width=3, fill="#666")
        state["xy"] = (e.x, e.y)

    def drag(e):
        if "rect" in state:
            cv.coords(state["rect"], *state["xy"], e.x, e.y)

    def release(e):
        if "start" in state:
            (ax, ay), (bx, by) = state["start"], (e.x_root, e.y_root)
            state["box"] = ((min(ax, bx), min(ay, by)), (max(ax, bx), max(ay, by)))
            root.destroy()

    cv.bind("<ButtonPress-1>", press)
    cv.bind("<B1-Motion>", drag)
    cv.bind("<ButtonRelease-1>", release)
    root.bind("<Escape>", lambda e: root.destroy())
    root.focus_force()
    root.mainloop()
    return state.get("box")


def focus_window_at(x, y):
    # Bring Paint to the front so the first stroke isn't eaten as a "focus" click
    hwnd = user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(x, y)), 2)
    user32.SetForegroundWindow(hwnd)


# ---------- draw ----------

def draw(strokes, size, box):
    (x1, y1), (x2, y2) = box
    w, h = size
    s = min((x2 - x1) / w, (y2 - y1) / h)       # fit inside the box, keep aspect ratio
    ox = x1 + ((x2 - x1) - w * s) / 2           # and centre it
    oy = y1 + ((y2 - y1) - h * s) / 2
    last = list(cursor())

    def go(x, y):
        cx, cy = cursor()
        if abs(cx - last[0]) > TAKEOVER or abs(cy - last[1]) > TAKEOVER:
            raise UserTookOver
        # clamp: the wobble can never click outside the box (toolbars etc.)
        x, y = round(min(max(x, x1), x2)), round(min(max(y, y1), y2))
        send_move(x, y)
        last[:] = x, y
        time.sleep(MOVE_DELAY * random.uniform(0.5, 1.5))

    for i, stroke in enumerate(strokes, 1):
        print(f"\r  stroke {i}/{len(strokes)}", end="", flush=True)
        dx, dy = random.gauss(0, OFFSET), random.gauss(0, OFFSET)
        wx = wy = 0.0
        pts = [(ox + x * s + dx, oy + y * s + dy) for x, y in stroke]

        go(*pts[0])
        time.sleep(0.02)  # let the jump land before pressing
        left(LEFT_DOWN)
        time.sleep(0.01)
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(bx - ax, by - ay) / STEP))
            for k in range(1, n + 1):
                # wobble = 70% of last wobble + a bit of new noise -> smooth drift, not zig-zag
                wx = 0.7 * wx + random.gauss(0, JITTER)
                wy = 0.7 * wy + random.gauss(0, JITTER)
                t = k / n
                go(ax + (bx - ax) * t + wx, ay + (by - ay) * t + wy)
        time.sleep(0.01)
        left(LEFT_UP)
        time.sleep(random.uniform(0.02, 0.06))  # pen lift; also lets Paint catch up
    print()


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: python draw.py <image>")
    path = Path(sys.argv[1])

    strokes, size = image_to_strokes(path)
    if not strokes:
        sys.exit("No lines found in that image. Try one with clearer edges.")
    svg = path.with_suffix(".svg")
    save_svg(strokes, size, svg)
    print(f"{len(strokes)} strokes, {sum(map(len, strokes))} points -> {svg}")

    input("\nOpen MS Paint and pick the Pencil, then press Enter here...")
    box = select_area()
    if not box:
        sys.exit("Cancelled.")
    (x1, y1), (x2, y2) = box
    if x2 - x1 < 20 or y2 - y1 < 20:
        sys.exit("Box too small, drag a bigger one.")

    time.sleep(0.2)  # let the overlay disappear
    focus_window_at((x1 + x2) // 2, (y1 + y2) // 2)
    print("Drawing in 2 s. To stop: just move the mouse.")
    time.sleep(2)
    try:
        draw(strokes, size, box)
        print("Done!")
    except UserTookOver:
        print("\nStopped: you moved the mouse.")
    except KeyboardInterrupt:
        print("\nStopped (Ctrl+C).")
    finally:
        left(LEFT_UP)  # never leave the button stuck down


if __name__ == "__main__":
    main()
