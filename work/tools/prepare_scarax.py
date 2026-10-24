#!/usr/bin/env python3
"""Prepare the generated SCARAX sheets for the PET asset format."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image

from asset_pipeline import save_embedded_assets


PET_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = PET_ROOT / "assets" / "mascota" / "SCARAX" / "originales"
ANIMATION_OUTPUT = PET_ROOT / "assets" / "mascota" / "animaciones" / "exportadas" / "SCARAX"
PORTRAIT_OUTPUT = PET_ROOT / "assets" / "mascota" / "retratos" / "exportadas" / "SCARAX"
TARGET_WIDTH = 160
TARGET_HEIGHT = 80
CELL_SIZE = 32


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def crop_sheet_cell(sheet: Image.Image, index: int, count: int) -> Image.Image:
    left = round(index * sheet.width / count)
    right = round((index + 1) * sheet.width / count)
    cell = sheet.crop((left, 0, right, sheet.height))
    bbox = cell.getchannel("A").getbbox()
    if bbox is None:
        cell.close()
        raise ValueError(f"Celda vacía en índice {index}/{count} de hoja {sheet.size}")
    sprite = cell.crop(bbox)
    cell.close()
    scale = min(CELL_SIZE / sprite.width, CELL_SIZE / sprite.height)
    size = (
        max(1, min(CELL_SIZE, round(sprite.width * scale))),
        max(1, min(CELL_SIZE, round(sprite.height * scale))),
    )
    resized = sprite.resize(size, Image.Resampling.NEAREST)
    sprite.close()
    canvas = Image.new("RGBA", (CELL_SIZE, CELL_SIZE), (0, 0, 0, 0))
    canvas.alpha_composite(resized, ((CELL_SIZE - size[0]) // 2, (CELL_SIZE - size[1]) // 2))
    resized.close()
    return canvas


def save_frame(image: Image.Image, output_root: Path, category: str, direction: int, frame_number: int) -> dict[str, Any]:
    frame_name = f"d{direction:02d}_f{frame_number:02d}"
    original_png = output_root / "frames" / "original" / category / f"{frame_name}.png"
    display_png = output_root / "frames" / "display_160x80" / category / f"{frame_name}.png"
    rgb565_path = output_root / "rgb565" / "display_160x80" / category / f"{frame_name}.bin"
    mask_path = output_root / "mask" / "display_160x80" / category / f"{frame_name}.bin"
    save_embedded_assets(image, original_png, rgb565_path, mask_path)
    display_png.parent.mkdir(parents=True, exist_ok=True)
    image.save(display_png, format="PNG", optimize=True)
    return {
        "name": frame_name,
        "direction": direction,
        "frame": frame_number,
        "duration": 6 if category == "Walk" else 30,
        "source_size": {"width": CELL_SIZE, "height": CELL_SIZE},
        "display": {"x": (TARGET_WIDTH - CELL_SIZE) // 2, "y": (TARGET_HEIGHT - CELL_SIZE) // 2,
                    "width": CELL_SIZE, "height": CELL_SIZE, "scale": 1.0},
        "source_png": str(original_png.relative_to(output_root)).replace("\\", "/"),
        "display_png": str(display_png.relative_to(output_root)).replace("\\", "/"),
        "rgb565": str(rgb565_path.relative_to(output_root)).replace("\\", "/"),
        "mask": str(mask_path.relative_to(output_root)).replace("\\", "/"),
    }


def process_portraits() -> dict[str, Any]:
    source = Image.open(SOURCE_ROOT / "SCARAX_direction_sheet_generated.png").convert("RGBA")
    names = ["front", "back", "left", "right", "up", "down"]
    portraits = []
    for index, name in enumerate(names):
        image = crop_sheet_cell(source, index, len(names))
        base_name = f"SCARAX_Portrait_{name}"
        png_path = PORTRAIT_OUTPUT / f"{base_name}.png"
        rgb565_path = PORTRAIT_OUTPUT / "rgb565" / f"{base_name}.bin"
        mask_path = PORTRAIT_OUTPUT / "mask" / f"{base_name}.bin"
        save_embedded_assets(image, png_path, rgb565_path, mask_path)
        portraits.append({
            "name": base_name,
            "direction": name,
            "width": CELL_SIZE,
            "height": CELL_SIZE,
            "png": str(png_path.relative_to(PORTRAIT_OUTPUT)).replace("\\", "/"),
            "rgb565": str(rgb565_path.relative_to(PORTRAIT_OUTPUT)).replace("\\", "/"),
            "mask": str(mask_path.relative_to(PORTRAIT_OUTPUT)).replace("\\", "/"),
        })
        image.close()
    source.close()
    manifest = {
        "character": "SCARAX",
        "source_image": str(SOURCE_ROOT / "SCARAX_direction_sheet_generated.png"),
        "cell_size": {"width": CELL_SIZE, "height": CELL_SIZE},
        "count": len(portraits),
        "formats": {"rgb565": "2 bytes per pixel, big-endian, RGB565",
                    "mask": "1 byte per pixel, 0 transparent / 255 visible"},
        "portraits": portraits,
    }
    write_json(PORTRAIT_OUTPUT / "manifest.json", manifest)
    return manifest


def process_animations() -> dict[str, Any]:
    sheets = {
        "direction": ("SCARAX_direction_sheet_generated.png", 6, "Idle", 1),
        "walk": ("SCARAX_walk_sheet_generated.png", 8, "Walk", 8),
        "states": ("SCARAX_states_sheet_generated.png", 5, "states", 1),
    }
    animations: dict[str, Any] = {}
    for source_key, (filename, count, category, frames_per_direction) in sheets.items():
        sheet = Image.open(SOURCE_ROOT / filename).convert("RGBA")
        if source_key == "states":
            state_names = ["ExpressionIdle", "Rotate", "Alert", "Sleep", "Interaction"]
            for index, state_name in enumerate(state_names):
                image = crop_sheet_cell(sheet, index, count)
                animations[state_name] = {
                    "index": len(animations),
                    "source_sheet": filename,
                    "frame_width": CELL_SIZE,
                    "frame_height": CELL_SIZE,
                    "columns": 1,
                    "directions": 1,
                    "frames_per_direction": 1,
                    "durations": [30],
                    "frames": [save_frame(image, ANIMATION_OUTPUT, state_name, 0, 0)],
                }
                image.close()
            sheet.close()
            continue
        image_frames = []
        for index in range(count):
            image = crop_sheet_cell(sheet, index, count)
            direction = index if source_key == "direction" else 0
            frame_number = 0 if source_key == "direction" else index
            image_frames.append(save_frame(image, ANIMATION_OUTPUT, category, direction, frame_number))
            image.close()
        animations[category] = {
            "index": len(animations),
            "source_sheet": filename,
            "frame_width": CELL_SIZE,
            "frame_height": CELL_SIZE,
            "columns": frames_per_direction,
            "directions": count if source_key == "direction" else 1,
            "frames_per_direction": frames_per_direction,
            "durations": [30] if source_key == "direction" else [6] * frames_per_direction,
            "frames": image_frames,
        }
        sheet.close()

    manifest = {
        "character": "SCARAX",
        "source_sheets": [str(path) for path in SOURCE_ROOT.glob("SCARAX_*sheet_generated.png")],
        "target_display": {"width": TARGET_WIDTH, "height": TARGET_HEIGHT, "orientation": "landscape"},
        "formats": {"png": "RGBA 32x32 source/display frames",
                    "rgb565": "2 bytes per pixel, big-endian, RGB565",
                    "mask": "1 byte per pixel, 0 transparent / 255 visible"},
        "animations": animations,
        "aliases": {},
        "status": "generated_first_pass",
    }
    write_json(ANIMATION_OUTPUT / "manifest.json", manifest)
    return manifest


def main() -> None:
    portrait_manifest = process_portraits()
    animation_manifest = process_animations()
    catalog_path = PET_ROOT / "assets" / "mascota" / "asset_catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {
        "target_display": {"width": TARGET_WIDTH, "height": TARGET_HEIGHT, "orientation": "landscape"},
        "mascots": [],
        "unmatched_portraits": [],
    }
    catalog["mascots"] = [item for item in catalog.get("mascots", []) if item.get("name") != "SCARAX"]
    catalog["mascots"].append({
        "name": "SCARAX",
        "status": "generated_first_pass",
        "animation_source": str(SOURCE_ROOT),
        "portrait_source": str(SOURCE_ROOT / "SCARAX_direction_sheet_generated.png"),
        "portrait_match_score": 1.0,
        "unique_animations": len(animation_manifest["animations"]),
        "aliases": animation_manifest["aliases"],
        "animation_frames": sum(len(value["frames"]) for value in animation_manifest["animations"].values()),
        "portraits": portrait_manifest["count"],
        "animation_manifest": str(ANIMATION_OUTPUT / "manifest.json"),
        "portrait_manifest": str(PORTRAIT_OUTPUT / "manifest.json"),
    })
    catalog_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"SCARAX portraits: {portrait_manifest['count']}")
    print(f"SCARAX animations: {len(animation_manifest['animations'])}")
    print(f"SCARAX frames: {sum(len(value['frames']) for value in animation_manifest['animations'].values())}")
    print("SCARAX status: generated_first_pass")


if __name__ == "__main__":
    main()
