"""Seeded construction of layered paper pieces. Route composers own placement and inks."""
from hashlib import sha256
import random

def inflate(r, dx, dy=None):
    dy = dx if dy is None else dy
    return [r[0] - dx, r[1] - dy, r[2] + dx, r[3] + dy]


def meets(a, b, gap=0.0):
    return a[0] < b[2] + gap and a[2] > b[0] - gap and a[1] < b[3] + gap and a[3] > b[1] - gap


def union(rects):
    rects = list(rects)
    return [min(r[0] for r in rects), min(r[1] for r in rects),
            max(r[2] for r in rects), max(r[3] for r in rects)]


EDGE_SETS = (
    ('cut', 'cut', 'torn', 'cut'), ('cut', 'torn', 'cut', 'cut'), ('deckle', 'cut', 'torn', 'cut'),
    ('cut', 'cut', 'torn', 'deckle'), ('torn', 'cut', 'cut', 'cut'), ('cut', 'deckle', 'torn', 'cut'),
)


def _family(name):
    return name.split('-')[0]


def add_marks(piece, ink, rects, opacity=1.0, rough=False):
    if rects:
        piece['print'] = list(piece.get('print', ())) + [
            dict(kind='marks', ink=ink, rects=[[round(v, 2) for v in r] for r in rects],
                 opacity=opacity, rough=rough)]


class PaperLayers:
    """One ordered layer set per page. Composers supply tape, pencil marks and treatments."""

    def __init__(self, seed_key, variant, frame, keepout, *, treatment, fields, slivers):
        digest = sha256(seed_key.encode()).hexdigest()
        self.rng = random.Random(int(digest[:16], 16))
        self.variant = variant
        self.keepout = [list(r) for r in keepout]
        self.frame = frame
        self.under, self.faces, self.over, self.strokes = [], [], [], []
        self.count = 0
        self._treatment = treatment
        self._fields = fields
        self._slivers = slivers

    def _id(self, role):
        self.count += 1
        return f'collage-{role}-{self.count}'

    def sheet(self, layer, role, rect, treatment=None, edges=None, rotation=0.0, **extra):
        piece = dict(id=self._id(role), role=role, rect=[round(v, 2) for v in rect], rotation=round(rotation, 2),
                     edges=edges or self.rng.choice(EDGE_SETS), treatment=treatment or 'bone')
        piece.update(self._treatment(treatment, self.rng) if treatment else dict(stock='bone'))
        piece.update(extra)
        layer.append(piece)
        return piece

    def disc(self, cx, cy, radius, treatment='spot', layer=None):
        return self.sheet(self.over if layer is None else layer, 'disc',
                          [cx - radius, cy - radius, cx + radius, cy + radius], treatment,
                          shape='disc', lift=.6)

    def field_name(self, shift=0):
        return self._fields[(self.variant + shift) % len(self._fields)]

    def sliver_name(self, shift=0, avoid=()):
        taken = {_family(a) for a in avoid}
        for step in range(len(self._slivers)):
            name = self._slivers[(self.variant * 3 + shift + step) % len(self._slivers)]
            if _family(name) not in taken:
                return name
        return self._slivers[shift % len(self._slivers)]

    def _pair(self):
        first, second = self.field_name(2), self.field_name(4)
        if _family(first) == _family(second):
            second = 'kraft' if _family(first) != 'kraft' else 'duotone'
        return first, second

    def stack(self, rect):
        """A fanned pile of offcuts with a spot on its corner."""
        rng = self.rng
        x0, y0, x1, y1 = rect
        w, h = x1 - x0, y1 - y0
        first, second = self._pair()
        layers = ((first, -5.0, (.02, .12, .86, .98)), (second, 3.4, (.14, .04, .98, .84)),
                  ('news', -1.2, (.2, .22, .8, .9)))
        for name, angle, (a, b, c, d) in layers:
            self.sheet(self.under, 'strata', [x0 + w * a, y0 + h * b, x0 + w * c, y0 + h * d], name,
                       ('torn', 'cut', 'rip', 'torn'), angle + rng.uniform(-1, 1))
        radius = min(w, h) * .17
        self.disc(x0 + w * .8, y0 + h * .2, radius, 'accent' if 'spot' in (first, second) or
                  'spot-screen' in (first, second) else 'spot')
        self.tape(x0 + w * .3, y0 + h * .14, rotation=rng.uniform(-18, -6))
        self.scribble('arrow', [x0 + w * .3, y0 + h * .62, x0 + w * .58, y0 + h * .82], 'ink')
