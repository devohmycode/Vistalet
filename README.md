# Vistalet

Themes for Windows, read by [Moorlet](https://github.com/devohmycode/moorlet)'s theme catalogue. A theme brings together a series of application icons for the dock, its wallpapers, and the look of the dock and of the bar (glass, blur, tint).

- `catalog.json` lists every theme: its name, its number of icons, its wallpapers, its look, the size and SHA-256 of its pack, and where to download it.
- `previews/` holds a strip of a few icons of each theme, and a thumbnail of each wallpaper.
- Each pack, `<theme>.zip`, is attached to the `themes` release. It holds one `.ico` per application at its root, named after it (`Chrome.ico`, `VSCode.ico`), the same icons as 512 px pictures in `PNG/`, the wallpapers in `wallpapers/` (one picture per screen size: `<Name>-2560x1440.png`), the look in `vistalet.json`, and `LICENSE` with `NOTICE.md`.

## A theme's look

`vistalet.json`, beside a style's icons, sets how Moorlet's glass looks with the theme:

```json
{
  "tint": "dark",
  "bar": { "glass": 1, "blur": true },
  "dock": { "glass": 1, "blur": true }
}
```

`tint` is `dark`, `light` or `auto` (as Windows shows applications); `glass` goes from 0, the most transparent, to 4, opaque; `blur` blurs what lies behind. A theme without it leaves the look as it is.

## License

The artwork (icons and wallpapers) is © 2026 devohmycode, under [CC BY-NC-ND 4.0](LICENSE): free to use and to share unchanged with credit, not for commercial use, no modified versions. **The brand names and logos shown in the icons belong to their owners and are not covered by this license**: see [NOTICE.md](NOTICE.md). The scripts are under the [MIT license](LICENSE-CODE).

## Building the packs

```
python scripts/build_packs.py --icons <icons folder>
```

The script needs Pillow. It writes the packs to `dist/` (not kept in the repository), the previews and `catalog.json`. Then the packs are uploaded to the release:

```
gh release upload themes dist/*.zip --clobber
```
