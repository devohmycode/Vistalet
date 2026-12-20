"""Clock faces without hands, one per pack, for Moorlet's dock clock: the pack's Clock.png whose
dial (inside its ring) is emptied and filled again with its own colour, and where the hands go.
Writes <out>/<pack>/ClockFace.png, preview.png (before and after, hands drawn) and clock.json
(the `clock` entry of each pack, which build_packs.py adds to its vistalet.json). Run:

  python scripts/clock_faces.py D:/Users/.../Icones clock [pack ...]

Then check preview.png (left out of git): a ring found wrong is measured by hand (`fix`)."""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SRC = Path(sys.argv[1])  # D:/Icones
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
ONLY = set(sys.argv[3:])

# Per pack: rough dial centre (fractions of the side), the ring's colour told apart by "like"
# (near the colour sampled `probe` from the centre), "dark" or "bright", and the tolerance.
PACKS = {
    "artdeco": dict(c=(0.50, 0.50), probe=(-0.20, 0.0), mode="like", tol=90),
    "bokeh": dict(c=(0.50, 0.55), probe=(-0.27, 0.0), mode="like", tol=90),
    "captivaink": dict(c=(0.50, 0.54), probe=(-0.24, 0.05), mode="dark", tol=110),
    "clapper": dict(c=(0.48, 0.66), probe=(-0.21, 0.0), mode="like", tol=90),
    "clapper-varnish": dict(c=(0.49, 0.66), probe=(-0.21, 0.0), mode="like", tol=90),
    "dunes": dict(c=(0.49, 0.47), probe=(-0.27, 0.0), mode="like", tol=90),
    "forma": dict(c=(0.435, 0.33), probe=(-0.14, 0.0), mode="like", tol=70),
    "glitch": dict(c=(0.50, 0.47), probe=(-0.29, 0.0), mode="bright", tol=120),
    "linocut": dict(c=(0.47, 0.46), probe=(-0.24, 0.0), mode="dark", tol=90),
    "longshadow": dict(c=(0.467, 0.44), probe=(-0.215, 0.0), mode="like", tol=50),
    "lowpoly": dict(c=(0.49, 0.47), probe=(-0.26, 0.0), mode="like", tol=90),
    "mosaic": dict(c=(0.47, 0.46), probe=(-0.24, 0.0), mode="like", tol=90),
    # Its ring, thick and see-through, is measured by hand: centre, ring and inner edge.
    "origami": dict(c=(0.50, 0.50), probe=(-0.27, 0.0), mode="like", tol=45, fix=(0.50, 0.50, 0.27, 0.205)),
    "sapphire": dict(c=(0.49, 0.44), probe=(-0.25, 0.0), mode="like", tol=80),
    "vitrail": dict(c=(0.50, 0.45), probe=(-0.27, 0.0), mode="like", tol=90),
}


def inpaint(rgb, mask, rounds):
    """Fills the masked pixels from their neighbours, ring after ring, then smooths them."""
    img = rgb.astype(np.float32).copy()
    known = ~mask
    img[mask] = 0
    for _ in range(rounds):
        acc = np.zeros_like(img)
        cnt = np.zeros(mask.shape, np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            k = np.roll(known, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * k[..., None]
            cnt += k
        fill = mask & (cnt > 0)
        img[fill] = acc[fill] / cnt[fill][:, None]
        known = known | fill
    return img


def ring_mask(rgb, alpha, p, n):
    lum = rgb.mean(axis=2)
    cx, cy = p["c"][0] * n, p["c"][1] * n
    px, py = int(cx + p["probe"][0] * n), int(cy + p["probe"][1] * n)
    colour = rgb[py, px]
    if p["mode"] == "like":
        close = np.sqrt(((rgb - colour) ** 2).sum(axis=2)) < p["tol"]
    elif p["mode"] == "dark":
        close = lum < p["tol"]
    else:
        close = lum > 255 - p["tol"]
    return close & (alpha > 0), colour


def find_ring(close, p, n):
    """The ring: the circle (centre, radius) along which the most pixels have its colour, looked
    for near the rough centre over the lower-left half (the hands point up and right)."""
    angles = np.radians(np.arange(0, 360, 3))
    best = (-1, None)
    cx0, cy0 = p["c"][0] * n, p["c"][1] * n
    for dx in range(-24, 25, 3):
        for dy in range(-24, 25, 3):
            cx, cy = cx0 + dx, cy0 + dy
            for r in range(int(0.08 * n), int(0.34 * n), 2):
                xs = (cx + np.sin(angles) * r).astype(int)
                ys = (cy - np.cos(angles) * r).astype(int)
                ok = (xs >= 0) & (xs < n) & (ys >= 0) & (ys < n)
                score = close[ys[ok], xs[ok]].mean() if ok.any() else 0
                if score > best[0]:
                    best = (score, (cx, cy, r))
    # Refine by the pixel.
    score, (cx, cy, r) = best
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            for dr in range(-2, 3):
                xs = (cx + dx + np.sin(angles) * (r + dr)).astype(int)
                ys = (cy + dy - np.cos(angles) * (r + dr)).astype(int)
                ok = (xs >= 0) & (xs < n) & (ys >= 0) & (ys < n)
                s = close[ys[ok], xs[ok]].mean()
                if s > score:
                    score, best = s, (score, (cx + dx, cy + dy, r + dr))
    cx, cy, r = best[1]
    # The ring's inner edge: inward while most of the circle still has its colour.
    inner = r
    while inner > 4:
        xs = (cx + np.sin(angles) * (inner - 1)).astype(int)
        ys = (cy - np.cos(angles) * (inner - 1)).astype(int)
        if close[ys, xs].mean() < 0.5:
            break
        inner -= 1
    return cx, cy, r, inner, score


def hex_of(rgb):
    return "#%02X%02X%02X" % tuple(int(v) for v in rgb[:3])


entries = {}
previews = []
for name, p in PACKS.items():
    if ONLY and name not in ONLY:
        continue
    im = Image.open(SRC / name / "PNG" / "Clock.png").convert("RGBA")
    n = im.width
    a = np.asarray(im).astype(np.int32)
    rgb, alpha = a[..., :3], a[..., 3]
    close, colour = ring_mask(rgb, alpha, p, n)
    if "fix" in p:
        cx, cy, r, inner, score = p["fix"][0] * n, p["fix"][1] * n, p["fix"][2] * n, p["fix"][3] * n, 1.0
    else:
        cx, cy, r, inner, score = find_ring(close, p, n)
    yy, xx = np.mgrid[0:n, 0:n]
    dist = np.hypot(xx - cx, yy - cy)
    # The whole dial inside the ring, a pixel short of its edge, filled again from that edge.
    hole = dist < inner - 1
    # The dial's own colour, row by row (its shading kept): the median of what is not the hands
    # nor their shadow, inside the ring.
    sample = (dist < inner - 3) & ~close
    lum = rgb.mean(axis=2)
    base = np.median(lum[sample]) if sample.any() else 128
    sample &= np.abs(lum - base) < 60
    rows = np.full((n, 3), np.nan, np.float32)
    for y in range(n):
        line = sample[y]
        if line.sum() >= 3:
            rows[y] = np.median(rgb[y][line], axis=0)
    have = ~np.isnan(rows[:, 0])
    if have.any():
        idx = np.arange(n)
        for k in range(3):
            rows[:, k] = np.interp(idx, idx[have], rows[have, k])
    else:
        rows[:] = 128
    # Smoothed down the rows, so no stripe shows.
    kernel = np.ones(9) / 9
    for k in range(3):
        rows[:, k] = np.convolve(np.pad(rows[:, k], 4, mode='edge'), kernel, mode='valid')
    filled = np.broadcast_to(rows[:, None, :], (n, n, 3))
    # A soft edge against the ring.
    edge = np.clip((inner - 1 - dist) / 2.0, 0, 1)[..., None]
    out = a.astype(np.float32)
    out[..., :3] = np.where(hole[..., None], filled * edge + rgb * (1 - edge), rgb)
    face = Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGBA")
    (OUT / name).mkdir(exist_ok=True)
    face.save(OUT / name / "ClockFace.png")
    # The hands: the ring's colour, reaching most of the way to it.
    ring_colour = np.median(rgb[close & (np.abs(dist - r) < 3)], axis=0)
    reach = (inner - 1) * 0.92 / n
    entries[name] = {
        "face": "ClockFace",
        "centre": [round(cx / n, 4), round(cy / n, 4)],
        "radius": round(reach, 4),
        "hands": hex_of(ring_colour),
        "second": "#E8503A",
        "width": 0.16,
    }
    print(name, "score %.2f" % score, entries[name]["centre"], entries[name]["radius"], entries[name]["hands"])
    pv = face.copy()
    d = ImageDraw.Draw(pv)
    rr = reach * n
    hand = tuple(int(v) for v in ring_colour) + (255,)
    for ang, ln, w in ((304.25, 0.55, 0.16), (51, 0.85, 0.12)):
        t = math.radians(ang)
        d.line([(cx, cy), (cx + math.sin(t) * rr * ln, cy - math.cos(t) * rr * ln)], fill=hand, width=max(2, int(rr * w)))
    d.line([(cx, cy + rr * 0.18), (cx, cy - rr * 0.92)], fill=(232, 80, 58, 255), width=max(1, int(rr * 0.05)))
    previews.append((name, im.resize((200, 200)), pv.resize((200, 200))))

sheet = Image.new("RGBA", (5 * 420, 3 * 230), (30, 30, 30, 255))
d = ImageDraw.Draw(sheet)
for i, (name, before, after) in enumerate(previews):
    x, y = (i % 5) * 420, (i // 5) * 230
    sheet.alpha_composite(before, (x, y + 20))
    sheet.alpha_composite(after, (x + 205, y + 20))
    d.text((x + 4, y + 4), name, fill=(255, 255, 255, 255))
sheet.save(OUT / "preview.png")
old = json.loads((OUT / "clock.json").read_text(encoding="utf-8")) if (OUT / "clock.json").exists() and ONLY else {}
old.update(entries)
(OUT / "clock.json").write_text(json.dumps(old, indent=2), encoding="utf-8", newline="\n")
print("ok", len(entries))
