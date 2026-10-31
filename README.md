<img width="797" height="1036" alt="image" src="https://github.com/user-attachments/assets/513da742-560d-43c8-82ed-962468b98d2a" />

# 🎨 Paint Bot

**Turn any image into a drawing, then watch Python draw it in MS Paint by itself, with a slightly shaky, human-looking hand.**

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![OpenCV](https://img.shields.io/badge/OpenCV-Canny%20%2B%20Contours-green)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)
![License](https://img.shields.io/badge/License-MIT-yellow)

<!-- Add your demo GIF or video link here: ![demo](examples/demo.gif) -->

## What it does

1. Takes any image (JPG, PNG, ...) as input.
2. Finds its outlines and converts them into **SVG** line art.
3. Shows a dimmed screen where **you drag a box** to choose where the drawing goes.
4. Takes over the mouse and draws it in MS Paint (or any drawing app), with small human-like mistakes.

## Quick start

```bash
git clone https://github.com/Shaikh-Mohammad-Hasnat/paint-bot.git
cd paint-bot
pip install -r requirements.txt
python draw.py path/to/your_image.jpg
```

Then:

1. A preview `your_image.svg` is saved next to the image. Open it in a browser to see what will be drawn.
2. Open **MS Paint** and pick the **Pencil** tool.
3. Press **Enter** in the terminal. The screen dims.
4. **Drag a box** over Paint's canvas where you want the drawing. (`Esc` cancels.)
5. Hands off. To stop at any time, **just move the mouse** (or press `Ctrl+C` in the terminal).

**Requirements:** Windows 10/11, Python 3.9+, and a drawing app with a pencil or pen tool.

**Tips for good results**
- Logos, cartoons, line art and portraits on a plain background work best. Busy photos turn into busy drawings.
- Use a big Paint canvas and a thin pencil. A 1 px pencil looks the best.
- Close other windows first, so nothing pops up over Paint mid-drawing.

## How it works

| Step | What happens | Function |
|---|---|---|
| 1. Edges | The image is shrunk to 500 px and blurred. **Canny edge detection** then marks sharp brightness changes, and **Otsu's method** picks the threshold automatically, so no tuning is needed per image | `image_to_strokes` |
| 2. Strokes | Edge pixels are traced into lines with `cv2.findContours`. A `seen` grid makes sure each pixel is drawn **once** (a thin edge traces "there and back", which would draw every line twice). `approxPolyDP` then simplifies hundreds of pixels into a few key points | `image_to_strokes` |
| 3. SVG | Every stroke is written as a `<path d="M x,y L x,y ...">`, so you can preview it in any browser | `save_svg` |
| 4. Pick area | A full-screen see-through **tkinter** window lets you drag a box. The drawing is scaled to fit it (aspect ratio kept) and centred | `select_area` |
| 5. Draw | The mouse moves in small steps using real Windows input events | `draw` |

### Human errors (small on purpose)

Perfect lines look robotic, so a bit of imperfection is added:

- Each stroke starts about 1.5 px off target.
- The hand **wobbles smoothly**. Each wobble is 70% of the previous one plus a little new noise, so lines drift instead of zig-zagging.
- Speed varies slightly on every move.
- The pen pauses briefly between strokes.

### Safety (it can't run away with your mouse)

- Before every move, it checks where the cursor really is. **If you touched the mouse, it stops immediately.**
- The mouse button is always released in a `finally` block, even after an error or `Ctrl+C`, so it never gets stuck pressed.
- Every point is clamped inside your chosen box, so the wobble can never click Paint's toolbar.
- A small delay per move keeps Paint from skipping parts of lines.

### Why not PyAutoGUI?

My first version used PyAutoGUI, and Paint drew broken or missing lines. The reason: PyAutoGUI moves the cursor with Windows' `SetCursorPos`, which **teleports** the cursor without creating any mouse-move events. Paint follows real input events, so it missed most of the drag. Switching to `mouse_event` (the same kind of input a physical mouse sends) fixed it. The script now uses only OpenCV, NumPy, tkinter and `ctypes`.

## Speed

Everything is linear, **O(n)**:

- Image processing is O(pixels) on a fixed 500 px image.
- Stroke tracing is O(edge pixels), in one pass.
- Drawing is O(total line length ÷ step size).

Turning an image into strokes takes about **25 ms**. The drawing itself takes a few seconds to a minute, depending on how detailed the image is.

## Settings

Tweak these constants at the top of `draw.py`:

| Constant | Default | Effect |
|---|---|---|
| `WORK_SIZE` | 500 | Image long side in px. Smaller is faster and simpler |
| `MIN_STROKE` | 12 | Raise it to drop tiny specks and get a cleaner drawing |
| `SIMPLIFY` | 1.2 | Raise it for fewer points. It draws faster, but looks blockier |
| `STEP` | 5 | Screen px per mouse move |
| `MOVE_DELAY` | 0.003 | Raise it (e.g. `0.006`) if Paint misses parts of lines |
| `JITTER` | 0.6 | Hand wobble in px. `0` = robot |
| `OFFSET` | 1.5 | How far off target each stroke starts |
| `TAKEOVER` | 12 | How far you must move the mouse to stop it. Raise it if it stops by itself |

## Troubleshooting

| Problem | Fix |
|---|---|
| Lines are broken or missing | Raise `MOVE_DELAY` to `0.006` |
| It stops on its own ("you moved the mouse") | Raise `TAKEOVER` to `25`. Also make sure nothing else is moving the cursor |
| Drawing is in the wrong place | Make sure Windows display scaling isn't the issue. The script already uses real pixels. Re-drag the box inside Paint's white canvas |
| "No lines found" | The image has weak edges. Try one with higher contrast |
| Very busy drawing | Raise `MIN_STROKE` and `SIMPLIFY`, or use a simpler image |

## Tech stack

**Python** · **OpenCV** (Canny, contours, `approxPolyDP`) · **NumPy** · **SVG** · **tkinter** · **Windows API via ctypes** (`mouse_event`, `GetCursorPos`)

## Project structure

```
paint-bot/
├── draw.py            # the whole program
├── requirements.txt
├── README.md
└── LICENSE
```

## Limitations and ideas

- Windows only, because it uses Win32 input calls.
- Outlines only (no colour or shading yet).
- Ideas: colour mode (multiple passes with Paint's colour picker), stroke-order optimisation to cut pen travel (it's a travelling-salesman problem), an image-to-sketch style for portraits, and macOS/Linux support.

## License

MIT. See [LICENSE](LICENSE).

## Author

**Shaikh Mohammad Hasnat**, BTech IT student at MGM University, Aurangabad.
[GitHub](https://github.com/Shaikh-Mohammad-Hasnat)

If you liked it, give it a ⭐
