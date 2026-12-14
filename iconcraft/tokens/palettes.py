"""Named gradient palettes backed by anti-muddy OKLCH ink selection."""
from functools import lru_cache
from .gradients import stops, pick_accessible_ink_smart

PALETTES = {
    "ocean-aurora": "2563EB 6366F1",
    "midnight-violet": "38BDF8 818CF8 C084FC",
    "terracotta": "C2410C EA580C",
    "atlantic": "0F3D6E 1D6FA5",
    "peach": "FF6B8B FF9E6D",
    "glacier": "06B6D4 3B82F6 A855F7",
    "carmine": "991B1B DC2626",
    "warm-amber": "FDE047 FB923C",
    "emerald-mint": "047857 14B8A6",
    "iris": "7C5CFF 38BDF8",
    "royal": "1E3A8A 2563EB",
    "graphite": "1E293B 475569",
}


@lru_cache(maxsize=64)
def ramp(name: str, white: bool = False) -> tuple[str, list[str]]:
    colors = ["#" + x for x in PALETTES[name].split()]
    shades = [colors[0]]
    for a, b in zip(colors, colors[1:]):
        shades.extend(stops(a, b, 1 if len(colors) > 2 else 3)[1:])
    # Legacy white hint never overrides anti-muddy chroma & contrast protection.
    return pick_accessible_ink_smart(shades)
