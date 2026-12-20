"""Builds the Vistalet theme catalogue Moorlet reads: one ZIP per theme, its previews, catalog.json.

A theme is a style folder of the icons folder:

  <style>/*.ico           one icon per application, named after it
  <style>/PNG/*.png       the same icons as 512 px pictures
  <style>/wallpapers/     its wallpapers, optional; one picture per screen size, named
                          <Name>-<width>x<height>.png (or only <width>x<height>.png)
  <style>/vistalet.json   its look, optional: {"tint": "dark" | "light" | "auto",
                          "bar": {"glass": 0-4, "blur": true}, "dock": {...}}
  <style>/NOTICE.txt      its own credits, optional: CREDITS.txt in the pack

It becomes:

  dist/<id>.zip                 all of the above, with LICENSE and NOTICE.md, for the GitHub release
  previews/<id>.png             a strip of a few of its icons
  previews/<id>-wall-<n>.jpg    a thumbnail of each of its wallpapers
  catalog.json                  every theme: name, icons, wallpapers, look, size, SHA-256, address

Folders whose name starts with "_", and "docs", are not themes. Run:

  python scripts/build_packs.py --icons D:/Users/.../Icones [--only name ...]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

from PIL import Image, ImageOps

REPOSITORY = "devohmycode/Vistalet"
TAG = "themes"
ROOT = Path(__file__).resolve().parent.parent

# The icons shown in a preview, when the theme has them; the rest come in alphabetical order.
FEATURED = ["Chrome", "VSCode", "Terminal", "Explorer", "Claude", "Steam", "Discord", "Settings",
            "Calculator", "Photos", "Music", "Calendar"]
PREVIEW_COUNT = 8
PREVIEW_ICON = 128
PREVIEW_GAP = 16
THUMB = (480, 270)
WALLPAPER_TYPES = (".png", ".jpg", ".jpeg")
SIZE = re.compile(r"^(?P<name>.*?)-?(?P<w>\d{3,5})x(?P<h>\d{3,5})$")


def styles(icons: Path) -> list[Path]:
    """The theme folders of `icons`: those holding .ico files, but not the "_" ones nor docs."""
    return sorted(
        d for d in icons.iterdir()
        if d.is_dir() and not d.name.startswith("_") and d.name != "docs" and any(d.glob("*.ico"))
    )


def display_name(folder: str) -> str:
    """"longshadow-vernis" gives "Longshadow vernis"."""
    words = folder.replace("_", "-").split("-")
    text = " ".join(w for w in words if w)
    return text[:1].upper() + text[1:]


def wallpaper_title(name: str, theme: str) -> str:
    """"AmberFox-Shaded" gives "Amber Fox Shaded"; a wallpaper named only by its size, the theme's."""
    if not name:
        return theme
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    return " ".join(spaced.replace("-", " ").replace("_", " ").split())


def wallpapers(style: Path) -> list[dict]:
    """The theme's wallpapers, each a name and its pictures by screen size, in name order."""
    folder = style / "wallpapers"
    groups: dict[str, list[tuple[Path, int, int]]] = {}
    for p in sorted(folder.glob("*")) if folder.is_dir() else []:
        if p.suffix.lower() not in WALLPAPER_TYPES:
            continue
        m = SIZE.match(p.stem)
        if m:
            name, w, h = m["name"], int(m["w"]), int(m["h"])
        else:
            with Image.open(p) as img:
                name, (w, h) = p.stem, img.size
        groups.setdefault(name, []).append((p, w, h))
    out = []
    for name in sorted(groups, key=str.lower):
        files = sorted(groups[name], key=lambda f: f[1] * f[2], reverse=True)
        out.append({"name": name, "files": files})
    return out


def pictures(style: Path) -> dict[str, Path]:
    """Each icon's best picture, by name: its PNG when there is one, else its .ico."""
    found = {p.stem: p for p in style.glob("*.ico")}
    found.update({p.stem: p for p in (style / "PNG").glob("*.png")})
    return found


def clock_of(theme: str) -> dict | None:
    """The theme's clock for Moorlet's dock (its dial without hands, where the hands go), when
    clock/ has one for it."""
    table = ROOT / "clock" / "clock.json"
    if not table.is_file() or not (ROOT / "clock" / theme / "ClockFace.png").is_file():
        return None
    return json.loads(table.read_text(encoding="utf-8")).get(theme)


def build_zip(style: Path, walls: list[dict], out: Path) -> int:
    """Writes the theme's pack; the number of icons it holds."""
    icons = sorted(style.glob("*.ico"))
    pngs = sorted((style / "PNG").glob("*.png"))
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        # The license goes with every pack, with the notice on the brands' logos.
        for name in ("LICENSE", "NOTICE.md"):
            z.write(ROOT / name, name)
        # Its look, with its clock for Moorlet's dock (clock/clock.json, see clock_faces.py).
        look = style / "vistalet.json"
        settings = json.loads(look.read_text(encoding="utf-8")) if look.is_file() else {}
        clock = clock_of(style.name)
        if clock:
            settings["clock"] = clock
            z.write(ROOT / "clock" / style.name / "ClockFace.png", "PNG/ClockFace.png", compress_type=zipfile.ZIP_STORED)
        if settings:
            z.writestr("vistalet.json", json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
        # The style's own credits (scenes, emblems, marks), when it has them.
        credits = style / "NOTICE.txt"
        if credits.is_file():
            z.write(credits, "CREDITS.txt")
        for p in icons:
            z.write(p, p.name)
        # Pictures are compressed already: stored as they are.
        for p in pngs:
            z.write(p, f"PNG/{p.name}", compress_type=zipfile.ZIP_STORED)
        for wall in walls:
            for p, _, _ in wall["files"]:
                z.write(p, f"wallpapers/{p.name}", compress_type=zipfile.ZIP_STORED)
    tmp.replace(out)
    return len({p.stem for p in icons} | {p.stem for p in pngs})


def build_preview(style: Path, out: Path) -> None:
    """Writes a strip of a few icons on a transparent background, two rows of four."""
    available = pictures(style)
    chosen = [n for n in FEATURED if n in available]
    chosen += [n for n in sorted(available, key=str.lower) if n not in chosen]
    chosen = chosen[:PREVIEW_COUNT]
    cols, rows = 4, 2
    size, gap = PREVIEW_ICON, PREVIEW_GAP
    sheet = Image.new("RGBA", (cols * size + (cols - 1) * gap, rows * size + (rows - 1) * gap), (0, 0, 0, 0))
    for i, name in enumerate(chosen):
        with Image.open(available[name]) as img:
            if img.format == "ICO":
                img.size = max(img.info.get("sizes", [img.size]))
            icon = img.convert("RGBA")
            icon.thumbnail((size, size), Image.LANCZOS)
            x = (i % cols) * (size + gap) + (size - icon.width) // 2
            y = (i // cols) * (size + gap) + (size - icon.height) // 2
            sheet.alpha_composite(icon, (x, y))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=True)


def build_thumb(picture: Path, out: Path) -> None:
    """Writes a 16:9 thumbnail of a wallpaper, cropped to fill."""
    with Image.open(picture) as img:
        thumb = ImageOps.fit(img.convert("RGB"), THUMB, Image.LANCZOS)
    thumb.save(out, quality=82, optimize=True)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--icons", required=True, type=Path, help="the icons folder, one sub-folder per theme")
    parser.add_argument("--only", nargs="*", help="build these themes only (catalog.json keeps the others)")
    args = parser.parse_args()

    catalog_path = ROOT / "catalog.json"
    old = {}
    if catalog_path.exists():
        old = {p["id"]: p for p in json.loads(catalog_path.read_text(encoding="utf-8")).get("themes", [])}

    themes = dict(old) if args.only else {}
    for style in styles(args.icons):
        if args.only and style.name not in args.only:
            continue
        name = display_name(style.name)
        walls = wallpapers(style)
        zip_path = ROOT / "dist" / f"{style.name}.zip"
        count = build_zip(style, walls, zip_path)
        build_preview(style, ROOT / "previews" / f"{style.name}.png")
        entries = []
        for n, wall in enumerate(walls):
            thumb = f"previews/{style.name}-wall-{n}.jpg"
            build_thumb(wall["files"][0][0], ROOT / thumb)
            entries.append({
                "name": wall["name"],
                "title": wallpaper_title(wall["name"], name),
                "files": [{"file": f"wallpapers/{p.name}", "width": w, "height": h} for p, w, h in wall["files"]],
                "thumb": thumb,
            })
        look_file = style / "vistalet.json"
        look = json.loads(look_file.read_text(encoding="utf-8")) if look_file.is_file() else None
        themes[style.name] = {
            "id": style.name,
            "name": name,
            "icons": count,
            "wallpapers": entries,
            "look": look,
            "size": zip_path.stat().st_size,
            "sha256": sha256(zip_path),
            "url": f"https://github.com/{REPOSITORY}/releases/download/{TAG}/{style.name}.zip",
            "preview": f"previews/{style.name}.png",
        }
        print(f"{style.name}: {count} icônes, {len(entries)} fonds, {zip_path.stat().st_size / 1e6:.1f} Mo", flush=True)

    catalog = {
        "version": 2,
        "license": "CC-BY-NC-ND-4.0",
        "notice": "NOTICE.md",
        "themes": sorted(themes.values(), key=lambda p: p["name"].lower()),
    }
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"catalog.json : {len(catalog['themes'])} thèmes")


if __name__ == "__main__":
    main()
