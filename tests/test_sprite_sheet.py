from pathlib import Path

from PIL import Image

import sprite_sheet


def test_cell_bounds_are_one_based_and_span_expected_grid():
    spec = sprite_sheet.SpriteSheetSpec(cols=10, rows=5, output_size=200, padding=12)

    assert spec.cell_bounds(1, (1120, 1400)) == (0, 0, 112, 280)
    assert spec.cell_bounds(10, (1120, 1400)) == (1008, 0, 1120, 280)
    assert spec.cell_bounds(11, (1120, 1400)) == (0, 280, 112, 560)


def test_cell_bounds_can_use_custom_row_bounds():
    spec = sprite_sheet.SpriteSheetSpec(cols=10, rows=5, row_bounds=((10, 80), (90, 160)))

    assert spec.cell_bounds(1, (1120, 300)) == (0, 10, 112, 80)
    assert spec.cell_bounds(11, (1120, 300)) == (0, 90, 112, 160)


def test_extract_cell_trims_and_centers_non_background_pixels():
    source = Image.new("RGBA", (20, 20), (255, 255, 255, 255))
    for x in range(7, 13):
        for y in range(8, 12):
            source.putpixel((x, y), (255, 120, 160, 255))

    result = sprite_sheet.extract_cell_image(
        source,
        (0, 0, 20, 20),
        output_size=40,
        padding=4,
        remove_background=False,
    )

    assert result.size == (40, 40)
    bbox = result.getbbox()
    assert bbox is not None
    left, top, right, bottom = bbox
    assert 4 <= left <= 12
    assert 4 <= top <= 12
    assert 28 <= right <= 36
    assert 28 <= bottom <= 36


def test_extract_cell_drops_number_label_components():
    source = Image.new("RGBA", (60, 80), (255, 255, 255, 255))
    for x in range(3, 13):
        for y in range(3, 13):
            source.putpixel((x, y), (250, 150, 170, 255))
    for x in range(18, 48):
        for y in range(36, 70):
            source.putpixel((x, y), (255, 120, 160, 255))

    result = sprite_sheet.extract_cell_image(source, (0, 0, 60, 80), output_size=80, padding=4)
    bbox = result.getbbox()
    pixels = result.load()
    label_pixels = sum(
        1
        for x in range(result.width)
        for y in range(result.height)
        if pixels[x, y][3] and pixels[x, y][0] > 240 and 135 <= pixels[x, y][1] <= 175
    )

    assert bbox is not None
    assert label_pixels == 0
    assert bbox[1] >= 4
    assert bbox[3] > 70


def test_extracted_canvas_corners_are_fully_transparent():
    source = Image.new("RGBA", (40, 40), (255, 255, 255, 255))
    for x in range(12, 28):
        for y in range(10, 30):
            source.putpixel((x, y), (255, 120, 160, 255))

    result = sprite_sheet.extract_cell_image(source, (0, 0, 40, 40), output_size=48, padding=2)
    pixels = result.load()

    assert result.size == (48, 48)
    assert pixels[0, 0][3] == 0
    assert pixels[47, 0][3] == 0
    assert pixels[0, 47][3] == 0
    assert pixels[47, 47][3] == 0


def test_extract_cell_keeps_only_primary_body_component():
    source = Image.new("RGBA", (80, 80), (255, 255, 255, 255))
    for x in range(24, 56):
        for y in range(22, 58):
            source.putpixel((x, y), (255, 120, 160, 255))
    for x in range(2, 12):
        for y in range(36, 46):
            source.putpixel((x, y), (80, 170, 255, 255))

    result = sprite_sheet.extract_cell_image(source, (0, 0, 80, 80), output_size=48, padding=2)
    pixels = result.load()
    blue_pixels = sum(
        1
        for x in range(result.width)
        for y in range(result.height)
        if pixels[x, y][3] and pixels[x, y][2] > 220 and pixels[x, y][0] < 120
    )

    assert blue_pixels == 0


def test_extract_cell_removes_non_body_pixels_outside_kirby_bounds():
    source = Image.new("RGBA", (80, 80), (255, 255, 255, 255))
    for x in range(20, 52):
        for y in range(20, 60):
            source.putpixel((x, y), (255, 120, 160, 255))
    for x in range(30, 34):
        for y in range(32, 38):
            source.putpixel((x, y), (20, 20, 60, 255))
    for x in range(52, 72):
        for y in range(38, 42):
            source.putpixel((x, y), (30, 30, 30, 255))

    result = sprite_sheet.extract_cell_image(source, (0, 0, 80, 80), output_size=48, padding=2)
    pixels = result.load()
    dark_pixels = [
        (x, y)
        for x in range(result.width)
        for y in range(result.height)
        if pixels[x, y][3] and pixels[x, y][0] < 60 and pixels[x, y][1] < 60 and pixels[x, y][2] < 90
    ]

    assert dark_pixels
    assert max(x for x, _y in dark_pixels) < 30


def test_extract_all_writes_aliases(tmp_path: Path):
    source = Image.new("RGBA", (20, 10), (255, 255, 255, 255))
    for x in range(2, 8):
        for y in range(2, 8):
            source.putpixel((x, y), (255, 120, 160, 255))
    source_path = tmp_path / "sheet.png"
    source.save(source_path)

    spec = sprite_sheet.SpriteSheetSpec(cols=2, rows=1, output_size=40, padding=4)
    written = sprite_sheet.extract_all(
        source_path,
        tmp_path / "out",
        spec=spec,
        cell_map={1: "idle"},
        aliases={"alert": "idle"},
        remove_background=False,
    )

    assert {path.name for path in written} == {"idle.png", "alert.png"}
