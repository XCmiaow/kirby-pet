from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PIL import Image

ImageRemover = Callable[[Image.Image], Image.Image]


@dataclass(frozen=True)
class SpriteSheetSpec:
    cols: int = 10
    rows: int = 5
    output_size: int = 200
    padding: int = 6
    row_bounds: tuple[tuple[int, int], ...] | None = None

    def cell_bounds(self, cell_number: int, image_size: tuple[int, int]) -> tuple[int, int, int, int]:
        if cell_number < 1 or cell_number > self.cols * self.rows:
            raise ValueError(f"cell_number must be between 1 and {self.cols * self.rows}")

        width, height = image_size
        cell_width = width // self.cols
        cell_height = height // self.rows
        index = cell_number - 1
        col = index % self.cols
        row = index // self.cols
        y1, y2 = (
            self.row_bounds[row]
            if self.row_bounds is not None and row < len(self.row_bounds)
            else (row * cell_height, (row + 1) * cell_height)
        )

        return (
            col * cell_width,
            y1,
            (col + 1) * cell_width,
            y2,
        )


def remove_light_background(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    pixels = rgba.load()
    for y in range(rgba.height):
        for x in range(rgba.width):
            red, green, blue, alpha = pixels[x, y]
            brightness = (red + green + blue) / 3
            is_grayish = abs(red - green) < 22 and abs(green - blue) < 22
            if alpha and brightness > 188 and is_grayish:
                pixels[x, y] = (red, green, blue, 0)
    return rgba


def remove_number_label_components(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    pixels = rgba.load()
    visited: set[tuple[int, int]] = set()

    for start_y in range(rgba.height):
        for start_x in range(rgba.width):
            if (start_x, start_y) in visited or pixels[start_x, start_y][3] == 0:
                continue

            stack = [(start_x, start_y)]
            component: list[tuple[int, int]] = []
            visited.add((start_x, start_y))

            while stack:
                x, y = stack.pop()
                component.append((x, y))
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if nx < 0 or ny < 0 or nx >= rgba.width or ny >= rgba.height:
                        continue
                    if (nx, ny) in visited or pixels[nx, ny][3] == 0:
                        continue
                    visited.add((nx, ny))
                    stack.append((nx, ny))

            if _looks_like_number_label(component, pixels, rgba.size):
                for x, y in component:
                    red, green, blue, _alpha = pixels[x, y]
                    pixels[x, y] = (red, green, blue, 0)

    return rgba


def keep_primary_component(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    pixels = rgba.load()
    components = _opaque_components(rgba)
    if not components:
        return rgba

    keep = max(components, key=lambda component: _component_score(component, rgba.size))
    keep_set = set(keep)

    for y in range(rgba.height):
        for x in range(rgba.width):
            if pixels[x, y][3] and (x, y) not in keep_set:
                red, green, blue, _alpha = pixels[x, y]
                pixels[x, y] = (red, green, blue, 0)

    return rgba


def remove_non_body_pixels_outside_body_bounds(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    pixels = rgba.load()
    bounds = _kirby_body_bounds(rgba)
    if bounds is None:
        return rgba

    left, top, right, bottom = bounds
    pad_x = 0
    pad_y = max(1, round((bottom - top + 1) * 0.04))
    left = max(0, left - pad_x)
    top = max(0, top - pad_y)
    right = min(rgba.width - 1, right + pad_x)
    bottom = min(rgba.height - 1, bottom + pad_y)

    for y in range(rgba.height):
        for x in range(rgba.width):
            if pixels[x, y][3] == 0:
                continue
            if left <= x <= right and top <= y <= bottom:
                continue
            red, green, blue, _alpha = pixels[x, y]
            pixels[x, y] = (red, green, blue, 0)

    return rgba


def _kirby_body_bounds(image: Image.Image) -> tuple[int, int, int, int] | None:
    pixels = image.load()
    body_points = [
        (x, y)
        for y in range(image.height)
        for x in range(image.width)
        if pixels[x, y][3] and _is_kirby_body_color(pixels[x, y])
    ]
    if not body_points:
        return None

    xs = [x for x, _y in body_points]
    ys = [y for _x, y in body_points]
    return min(xs), min(ys), max(xs), max(ys)


def _is_kirby_body_color(pixel: tuple[int, int, int, int]) -> bool:
    red, green, blue, alpha = pixel
    if alpha == 0:
        return False
    pink_body = red >= 210 and 70 <= green <= 190 and 100 <= blue <= 210
    red_foot = red >= 160 and green <= 120 and blue <= 150
    return pink_body or red_foot


def _opaque_components(image: Image.Image) -> list[list[tuple[int, int]]]:
    pixels = image.load()
    visited: set[tuple[int, int]] = set()
    components: list[list[tuple[int, int]]] = []

    for start_y in range(image.height):
        for start_x in range(image.width):
            if (start_x, start_y) in visited or pixels[start_x, start_y][3] == 0:
                continue

            stack = [(start_x, start_y)]
            component: list[tuple[int, int]] = []
            visited.add((start_x, start_y))

            while stack:
                x, y = stack.pop()
                component.append((x, y))
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if nx < 0 or ny < 0 or nx >= image.width or ny >= image.height:
                        continue
                    if (nx, ny) in visited or pixels[nx, ny][3] == 0:
                        continue
                    visited.add((nx, ny))
                    stack.append((nx, ny))

            components.append(component)

    return components


def _component_score(component: list[tuple[int, int]], image_size: tuple[int, int]) -> float:
    center_x = sum(x for x, _y in component) / len(component)
    center_y = sum(y for _x, y in component) / len(component)
    target_x = image_size[0] / 2
    target_y = image_size[1] * 0.56
    distance = ((center_x - target_x) ** 2 + (center_y - target_y) ** 2) ** 0.5
    return len(component) - distance * 6


def _looks_like_number_label(component, pixels, image_size: tuple[int, int]) -> bool:
    xs = [point[0] for point in component]
    ys = [point[1] for point in component]
    left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
    width = right - left + 1
    height = bottom - top + 1

    if len(component) > 650 or width > 42 or height > 34:
        return False
    if left > 58 or top > image_size[1] * 0.65:
        return False

    red = sum(pixels[x, y][0] for x, y in component) / len(component)
    green = sum(pixels[x, y][1] for x, y in component) / len(component)
    blue = sum(pixels[x, y][2] for x, y in component) / len(component)
    return red > 220 and 135 <= green <= 175 and 140 <= blue <= 200


def extract_cell_image(
    source: Image.Image,
    box: tuple[int, int, int, int],
    *,
    output_size: int = 200,
    padding: int = 6,
    remove_background: bool = True,
    remover: ImageRemover | None = None,
) -> Image.Image:
    crop = source.crop(box).convert("RGBA")
    if remove_background and remover is not None:
        crop = remover(crop).convert("RGBA")

    crop = remove_light_background(crop)
    crop = remove_number_label_components(crop)
    crop = keep_primary_component(crop)
    crop = remove_non_body_pixels_outside_body_bounds(crop)
    bbox = crop.getbbox()
    if bbox:
        crop = crop.crop(bbox)

    canvas = Image.new("RGBA", (output_size, output_size), (0, 0, 0, 0))
    max_side = output_size - padding * 2
    scale = min(max_side / crop.width, max_side / crop.height)
    new_size = (max(1, round(crop.width * scale)), max(1, round(crop.height * scale)))
    crop = crop.resize(new_size, Image.Resampling.LANCZOS)
    offset = ((output_size - crop.width) // 2, (output_size - crop.height) // 2)
    canvas.paste(crop, offset, crop)
    return canvas


def extract_all(
    source_path: str | Path,
    output_dir: str | Path,
    *,
    spec: SpriteSheetSpec,
    cell_map: dict[int, str],
    aliases: dict[str, str] | None = None,
    remove_background: bool = True,
    remover: ImageRemover | None = None,
) -> list[Path]:
    source = Image.open(source_path)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    for cell_number, state in cell_map.items():
        sprite = extract_cell_image(
            source,
            spec.cell_bounds(cell_number, source.size),
            output_size=spec.output_size,
            padding=spec.padding,
            remove_background=remove_background,
            remover=remover,
        )
        path = output / f"{state}.png"
        sprite.save(path)
        written.append(path)

    for alias, source_state in (aliases or {}).items():
        source_file = output / f"{source_state}.png"
        if source_file.exists():
            alias_file = output / f"{alias}.png"
            Image.open(source_file).save(alias_file)
            written.append(alias_file)

    return written


def make_contact_sheet(image_paths: list[Path], output_path: str | Path, *, cols: int = 8) -> Path:
    thumbs: list[tuple[Path, Image.Image]] = []
    for path in image_paths:
        image = Image.open(path).convert("RGBA")
        image.thumbnail((96, 96), Image.Resampling.LANCZOS)
        thumbs.append((path, image))

    rows = max(1, (len(thumbs) + cols - 1) // cols)
    cell_w, cell_h = 140, 126
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (248, 248, 248, 255))

    for index, (path, image) in enumerate(thumbs):
        col = index % cols
        row = index // cols
        x = col * cell_w + (cell_w - image.width) // 2
        y = row * cell_h + 8
        sheet.paste(image, (x, y), image)

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    return output
