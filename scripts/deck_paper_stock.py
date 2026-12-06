"""Deck plate with mounted pictures, direct ink and full-canvas strokes."""
from functools import partial

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from deck_picture import riso_print
import paper_stock as stock
from paper_stock import noise2, rgb, rng_for


render_piece = partial(stock.render_piece, picture_printer=riso_print)


def stroke(points, width_pt, color, scale, seed, size):
    """A slightly dry pencil line through points given in plate pt."""
    rng = rng_for(seed, 'stroke', len(points), round(points[0][0]))
    W, H = int(size[0] * scale), int(size[1] * scale)
    layer = Image.new('L', (W, H), 0)
    draw = ImageDraw.Draw(layer)
    pts = [(x * scale + rng.normal(0, .25 * scale), y * scale + rng.normal(0, .25 * scale)) for x, y in points]
    draw.line(pts, fill=255, width=max(1, round(width_pt * scale)), joint='curve')
    alpha = np.asarray(layer.filter(ImageFilter.GaussianBlur(.28 * scale)), np.float32) / 255
    alpha = alpha * (.82 + .18 * (noise2(H, W, 1.4 * scale, rng) > -.35))
    out = np.zeros((H, W, 4), np.float32)
    out[..., :3] = rgb(color)
    out[..., 3] = alpha
    return out


class Plate(stock.Plate):
    render_piece = staticmethod(render_piece)

    def ink(self, rect, coverage_fn, color, opacity=.9):
        """Print straight onto the plate: coverage_fn(height, width) -> [0, 1]."""
        scale = self.scale
        x0, y0, x1, y1 = rect
        w, h = int(round((x1 - x0) * scale)), int(round((y1 - y0) * scale))
        if w < 2 or h < 2:
            return
        coverage = np.clip(coverage_fn(h, w), 0, 1).astype(np.float32) * opacity
        self._over(int(round(x0 * scale)), int(round(y0 * scale)),
                   np.broadcast_to(rgb(color), (h, w, 3)), coverage, multiply=True)

    def draw(self, points, color, width=1.5):
        layer = stroke(points, width, color, self.scale, self.seed, (self.width, self.height))
        self._over(0, 0, layer[..., :3], layer[..., 3], multiply=True)

    def bounds(self):
        rows = np.flatnonzero(self.alpha.max(axis=1) > .01)
        cols = np.flatnonzero(self.alpha.max(axis=0) > .01)
        if not len(rows):
            return None
        return [cols[0] / self.scale, rows[0] / self.scale, (cols[-1] + 1) / self.scale, (rows[-1] + 1) / self.scale]
