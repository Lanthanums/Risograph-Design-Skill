"""Poster plate with bounded strokes and ordered parallel preparation."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import paper_stock as stock
from paper_stock import noise2, rgb, rng_for


def stroke(points, width_pt, color, scale, seed):
    """A slightly dry pencil line through points given in plate pt.

    Returns (rgba float array, left px, top px). Only the box around the line
    is rasterised; the plate is never touched outside it.
    """
    rng = rng_for(seed, 'stroke', len(points), round(points[0][0]))
    margin = int((width_pt + 3) * scale) + 2
    pts = [(x * scale + rng.normal(0, .25 * scale), y * scale + rng.normal(0, .25 * scale)) for x, y in points]
    left = int(min(p[0] for p in pts)) - margin
    top = int(min(p[1] for p in pts)) - margin
    W = int(max(p[0] for p in pts)) + margin - left + 1
    H = int(max(p[1] for p in pts)) + margin - top + 1
    layer = Image.new('L', (W, H), 0)
    ImageDraw.Draw(layer).line([(x - left, y - top) for x, y in pts], fill=255,
                               width=max(1, round(width_pt * scale)), joint='curve')
    alpha = np.asarray(layer.filter(ImageFilter.GaussianBlur(.28 * scale)), np.float32) / 255
    alpha = alpha * (.82 + .18 * (noise2(H, W, 1.4 * scale, rng) > -.35))
    out = np.zeros((H, W, 4), np.float32)
    out[..., :3] = rgb(color)
    out[..., 3] = alpha
    return out, left, top


class Plate(stock.Plate):
    def place_all(self, pieces, workers=4):
        """Prepare the pieces in parallel, then lay them down in order."""
        if workers > 1 and len(pieces) > 2:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=workers) as pool:
                prepared = list(pool.map(self.prepare, pieces))
        else:
            prepared = [self.prepare(piece) for piece in pieces]
        for piece, ready in zip(pieces, prepared):
            self.place(piece, ready)

    def draw(self, points, color, width=1.5):
        layer, left, top = stroke(points, width, color, self.scale, self.seed)
        self._over(left, top, layer[..., :3], layer[..., 3], multiply=True)
