import argparse
from pathlib import Path

from sprite_sheet import SpriteSheetSpec, extract_all, make_contact_sheet

DEFAULT_SOURCE = Path("assets/raw/concept2.png")
DEFAULT_OUTPUT = Path("assets")

SPEC = SpriteSheetSpec(
    cols=10,
    rows=5,
    output_size=200,
    padding=6,
    row_bounds=((120, 280), (300, 520), (530, 750), (760, 940), (1000, 1225)),
)

CELL_MAP = {
    1: "idle",
    2: "blink",
    3: "yawn",
    5: "look_up",
    11: "walk",
    12: "run",
    17: "float",
    18: "sit",
    20: "obstacle",
    21: "follow",
    23: "click",
    24: "drag",
    25: "glow",
    26: "shout",
    27: "inhale",
    31: "star_fx",
    33: "eat",
    35: "sleep",
    36: "sleep_sit",
    37: "skin_explorer",
    38: "wand",
    39: "skin_chef",
    40: "happy",
    41: "chat",
    42: "skin_strawberry",
    49: "alert",
}

ALIASES = {
    "look_up_sit": "look_up",
    "skin_classic": "idle",
    "skin_cap": "sleep_sit",
    "skin_cake": "eat",
    "skin_ocean": "float",
    "skin_wizard": "wand",
    "focus": "alert",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract Kirby desktop pet sprites from a numbered sheet.")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--preview", action="store_true", help="write assets/raw/extracted_preview.png")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.source.exists():
        print(f"source not found: {args.source}")
        return 1

    written = extract_all(
        args.source,
        args.out,
        spec=SPEC,
        cell_map=CELL_MAP,
        aliases=ALIASES,
        remove_background=True,
    )

    print(f"extracted {len(written)} sprites")
    for path in written:
        print(f"  {path}")

    if args.preview:
        preview = make_contact_sheet(written, args.out / "raw" / "extracted_preview.png")
        print(f"preview: {preview}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
