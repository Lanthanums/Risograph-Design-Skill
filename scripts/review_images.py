"""Visual evidence shared by both review workflows."""
from pathlib import Path
from PIL import Image, ImageFilter
from artifact_io import sha


def review_images(png, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with Image.open(png) as source:
        im = source.convert('RGB')
    size = tuple(max(1, round(side * .1)) for side in im.size)
    thumb = im.resize(size, Image.Resampling.LANCZOS)
    thumb.save(out / 'thumbnail-10pct.png')
    thumb.filter(ImageFilter.GaussianBlur(3)).save(out / 'blur.png')
    return dict(render_sha256=sha(png), render_size=list(im.size), thumbnail_size=list(thumb.size))
