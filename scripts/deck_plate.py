"""Own deck background selection, generation, quiet regions and collage printing."""

import hashlib
import json
import shutil

import artifact_io as aio
from canvas import DECK_CANVAS
from deck_print import page_field, feature_quote_field
import make_textures as mt

from PIL import Image


CANVAS = (DECK_CANVAS.width, DECK_CANVAS.height)


def _generate(spec, th, media):
    meta = spec.get("meta", {})
    media.mkdir(parents=True, exist_ok=True)
    colors = meta.get("palette_hex").split(",") if meta.get("palette_hex") else mt.PALETTES[th.palette]
    ctx = mt.Ctx(*CANVAS, 2, colors)
    records = []
    fields = [page_field(spec, page, i, th.lang == "en") for i, page in enumerate(spec.get("pages", []), 1)]
    if (
        spec.get("storyboard")
        and th.lang == "en"
        and meta.get("elements", True)
        and meta.get("collage", "auto") != "off"
    ):
        feature_quote_field(spec, fields)
    for i, field in enumerate(fields, 1):
        reverse = field["reverse"]
        bg, treatment = mt.render_page(ctx, field, meta.get("seed", 1), i)
        bg_path = media / f"bg{i}.jpg"
        mt.save_img(bg, str(bg_path), "jpg", 70)
        records.append(
            {
                "page": i,
                "file": bg_path.name,
                "reversed": reverse,
                "bytes": bg_path.stat().st_size,
                "sha256": aio.sha(bg_path)[:16],
                "treatment": treatment,
                **mt.ink_stats(bg),
            }
        )
    manifest = {
        "palette": th.palette,
        "tokens": th.t,
        "scale": 2,
        "recommended_render_width": 1920,
        "pages": records,
        "total_bytes": sum(r["bytes"] for r in records),
    }
    (media / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def _original(directory, page):
    # Original prebuilt plates have their own historical extension priority.
    for ext in (".jpg", ".jpeg", ".png"):
        candidate = directory / f"bg{page}{ext}"
        if candidate.is_file():
            return candidate
    raise ValueError(f"Missing input background for page {page}: {directory}")


class DeckPlates:
    """Select originals once, then maintain the records of the actual embedded plates."""

    def __init__(self, spec, theme, media, base_dir):
        self.media = media
        self.theme = theme
        meta = spec.get("meta", {})
        self.seed = meta.get("seed", 1)
        if meta.get("media"):
            source = aio.input_path(meta["media"], base_dir, "deck media", directory=True)
        else:
            _generate(spec, theme, media)
            source = media
        self.originals = {
            n: media / _original(source, n).name for n, _ in enumerate(spec.get("pages", []), 1)
        }
        if source != media:
            shutil.copytree(source, media, dirs_exist_ok=True)
        index = (
            aio.input_path(meta["bg_manifest"], base_dir, "background manifest")
            if meta.get("bg_manifest")
            else source / "manifest.json"
        )
        if index.exists():
            self.manifest = json.loads(index.read_text(encoding="utf-8"))
        else:
            # Unindexed prebuilt art still needs a map to the final embedded bytes.
            # A previous run may have left a different extension or reversed page here.
            self.manifest = {
                "kind": "embedded-plates",
                "pages": [
                    dict(
                        page=n,
                        file=path.name,
                        reversed=False,
                        bytes=path.stat().st_size,
                        sha256=aio.sha(path)[:16],
                    )
                    for n, path in self.originals.items()
                ]
            }
        if index.exists() and index != media / "manifest.json" and index != source / "manifest.json":
            shutil.copy2(index, media / "manifest.json")
        self.reversed_pages = {
            row["page"] for row in (self.manifest or {}).get("pages", []) if row.get("reversed")
        }
        self.files = set(self.originals.values())

    def _record(self, page):
        return next((row for row in (self.manifest or {}).get("pages", []) if row["page"] == page), None)

    def _regions(self, slide, page):
        if (self._record(page) or {}).get("treatment") == "paper":
            return []
        import textmetrics

        return [r["rect"] for r in textmetrics.audit(slide)]

    def _image(self, page, regions):
        with Image.open(self.originals[page]) as source:
            image = source.convert("RGB")
        if not regions:
            return image
        color = self.theme.inkA if page in self.reversed_pages else self.theme.paper
        return mt.quiet_plate(image, regions, mt.hex2rgb(color), mt.seed_for(self.seed, page), CANVAS)

    def place(self, slide, page):
        """Protect measured text and insert the background behind all editable objects."""
        from pptx.util import Pt

        path = self.originals[page]
        regions = self._regions(slide, page)
        if regions:
            washed = self._image(page, regions)
            path = self.media / f"bg{page}-chrome.jpg"
            washed.save(path, quality=90, subsampling=0)
            self.files.add(path)
            record = self._record(page)
            if record is not None:
                record.update(
                    file=path.name,
                    bytes=path.stat().st_size,
                    sha256=aio.sha(path)[:16],
                    chrome_quiet_regions=[list(r) for r in regions],
                    **mt.ink_stats(washed),
                )
        picture = slide.shapes.add_picture(str(path), Pt(0), Pt(0), Pt(CANVAS[0]), Pt(CANVAS[1]))
        slide.shapes._spTree.insert(2, picture._element)
        return picture

    def composite(self, slide, page, picture, collage):
        # Refined pages have new text bounds. Start again from the original field.
        import deck_collage

        image = self._image(page, self._regions(slide, page))
        scale = image.width / CANVAS[0]
        plate = deck_collage.render(
            collage, tokens(self.theme, page in self.reversed_pages), self.seed * 977 + page, CANVAS, scale
        )
        layer = plate.image()
        if layer.size != image.size:
            layer = layer.resize(image.size, Image.LANCZOS)
        image.paste(layer, (0, 0), layer)
        path = self.media / f"bg{page}-collage.jpg"
        image.save(path, quality=88, subsampling=0)
        data = path.read_bytes()
        part = slide.part.related_part(picture._element.blip_rId)
        part._blob = data
        self.files.add(path)
        record = self._record(page)
        if record is not None:
            record.update(
                file=path.name,
                bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest()[:16],
                collage=[
                    dict(
                        id=p["id"],
                        role=p["role"],
                        rect=p["rect"],
                        stock=p.get("stock", "bone"),
                        rotation=p.get("rotation", 0),
                    )
                    for p in collage["pieces"]
                ],
                **mt.ink_stats(image),
            )

    def finish(self):
        if self.manifest:
            index = self.media / "manifest.json"
            self.manifest["total_bytes"] = sum(p.get("bytes", 0) for p in self.manifest["pages"])
            index.write_text(json.dumps(self.manifest), encoding="utf-8")
            self.files.add(index)
        return self.manifest


def tokens(theme, reverse=False):
    """Palette roles for the paper engine. A reversed page already floods ink A."""
    return dict(
        paper=theme.paper,
        inkA=theme.ink if reverse else theme.inkA,
        inkB=theme.inkB,
        ink=theme.ink,
        accent1=theme.accent1,
        accent2=theme.accent2,
    )
