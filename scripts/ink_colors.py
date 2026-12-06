"""Six-ink palette inputs, channel arithmetic and text contrast. No renderer dependencies."""

PALETTES = {
    # name: (paper, inkA, inkB, ink, accent1, accent2)
    "A": ("#F2EBDA", "#0F5A3C", "#2E8B5E", "#2B2B2B", "#E8B923", "#C2441C"),
    "B": ("#F4EFE6", "#2F4BD8", "#FF5FA2", "#1F1F2E", "#FFD93B", "#7FD6B5"),
    "C": ("#F3E9D8", "#FF6C2F", "#1D2A5B", "#20232E", "#F5C518", "#2FA7A0"),
    "D": ("#F4EEE2", "#0E8C8C", "#FF6F59", "#22303C", "#F2C14E", "#0A5F63"),
    "E": ("#F6ECE3", "#7A1F3D", "#F28CB1", "#2A1F24", "#E0A526", "#C8442F"),
    "F": ("#EFE8DC", "#5B2A86", "#FF7A1A", "#1E1A26", "#FFD21F", "#FF8FB8"),
    "G": ("#EFE7D8", "#D7261E", "#1E1E1E", "#1E1E1E", "#E8B923", "#5C6B7A"),
}


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def rgb2hex(c):
    return "#%02X%02X%02X" % tuple(int(round(v)) for v in c)


def multiply(c1, c2):
    """Overprint: what you get when both inks hit the same spot."""
    return tuple(a * b / 255.0 for a, b in zip(c1, c2))


def blend(c1, c2, t):
    """Tint of c1 on c2 at coverage t (0 = c2, 1 = c1)."""
    return tuple(a * t + b * (1 - t) for a, b in zip(c1, c2))


def palette_colors(name, custom=None):
    """Document overrides take precedence. The texture CLI resolves flags separately."""
    return custom.split(",") if custom else PALETTES[name]


def _luminance(color):
    channels = [v / 255 for v in hex2rgb(color)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return sum(v * weight for v, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(a, b):
    low, high = sorted((_luminance(a), _luminance(b)))
    return (high + 0.05) / (low + 0.05)
