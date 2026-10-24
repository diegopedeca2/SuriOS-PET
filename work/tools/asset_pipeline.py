#!/usr/bin/env python3
"""Prepare PET character assets for the 160x80 ST7789 display.

The pipeline keeps the original source files untouched and produces:
  - individual source PNG frames;
  - display-sized PNG frames, centered and pixel-perfect scaled when needed;
  - big-endian RGB565 pixel data;
  - one-byte-per-pixel transparency masks;
  - JSON manifests describing frame geometry and timing.
"""

from __future__ import annotations

import argparse
import io
import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from PIL import Image


PET_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ZIP = PET_ROOT / "assets" / "mascota" / "animaciones" / "originales" / "Groudon sprites.zip"
DEFAULT_PORTRAITS = PET_ROOT / "assets" / "mascota" / "retratos" / "originales" / "Groudon portraits.png"
DEFAULT_ANIMATION_OUTPUT = PET_ROOT / "assets" / "mascota" / "animaciones" / "exportadas" / "Groudon"
DEFAULT_PORTRAIT_OUTPUT = PET_ROOT / "assets" / "mascota" / "retratos" / "exportadas" / "Groudon"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    parser.add_argument("--portraits", type=Path, default=DEFAULT_PORTRAITS)
    parser.add_argument("--animation-output", type=Path, default=DEFAULT_ANIMATION_OUTPUT)
    parser.add_argument("--portrait-output", type=Path, default=DEFAULT_PORTRAIT_OUTPUT)
    parser.add_argument("--target-width", type=int, default=160)
    parser.add_argument("--target-height", type=int, default=80)
    parser.add_argument("--character", help="Nombre de la mascota; por defecto se infiere del ZIP")
    return parser.parse_args()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def rgb565_bytes(image: Image.Image) -> bytes:
    rgb = image.convert("RGB")
    values = bytearray()
    for red, green, blue in rgb.get_flattened_data():
        value = ((red & 0xF8) << 8) | ((green & 0xFC) << 3) | (blue >> 3)
        values.extend(value.to_bytes(2, byteorder="big"))
    return bytes(values)


def alpha_mask_bytes(image: Image.Image) -> bytes:
    if "A" not in image.getbands():
        return bytes([255]) * (image.width * image.height)
    return bytes(255 if alpha >= 128 else 0 for alpha in image.getchannel("A").get_flattened_data())


def save_embedded_assets(image: Image.Image, png_path: Path, rgb565_path: Path, mask_path: Path) -> None:
    png_path.parent.mkdir(parents=True, exist_ok=True)
    rgb565_path.parent.mkdir(parents=True, exist_ok=True)
    mask_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(png_path, format="PNG", optimize=True)
    rgb565_path.write_bytes(rgb565_bytes(image))
    mask_path.write_bytes(alpha_mask_bytes(image))


def fit_for_display(image: Image.Image, target_width: int, target_height: int) -> tuple[Image.Image, dict[str, int | float]]:
    scale = min(1.0, target_width / image.width, target_height / image.height)
    display_width = max(1, min(target_width, int(round(image.width * scale))))
    display_height = max(1, min(target_height, int(round(image.height * scale))))
    if (display_width, display_height) == image.size:
        display = image.copy()
    else:
        display = image.resize((display_width, display_height), Image.Resampling.NEAREST)
    placement = {
        "x": (target_width - display_width) // 2,
        "y": (target_height - display_height) // 2,
        "width": display_width,
        "height": display_height,
        "scale": round(scale, 6),
    }
    return display, placement


def parse_animdata(xml_bytes: bytes) -> tuple[list[dict[str, Any]], dict[str, str]]:
    root = ET.fromstring(xml_bytes)
    animations: list[dict[str, Any]] = []
    aliases: dict[str, str] = {}
    for node in root.findall("./Anims/Anim"):
        name = node.findtext("Name")
        if not name:
            continue
        copy_of = node.findtext("CopyOf")
        if copy_of:
            aliases[name] = copy_of
            continue
        durations = [int(value.text or "1") for value in node.findall("./Durations/Duration")]
        animations.append(
            {
                "name": name,
                "index": int(node.findtext("Index") or "-1"),
                "frame_width": int(node.findtext("FrameWidth") or "0"),
                "frame_height": int(node.findtext("FrameHeight") or "0"),
                "durations": durations,
                "rush_frame": node.findtext("RushFrame"),
                "hit_frame": node.findtext("HitFrame"),
                "return_frame": node.findtext("ReturnFrame"),
            }
        )
    return animations, aliases


def crop_sheet_frames(sheet: Image.Image, frame_width: int, frame_height: int) -> list[tuple[int, int, Image.Image]]:
    if sheet.width % frame_width or sheet.height % frame_height:
        raise ValueError(
            f"Sheet {sheet.size} no es divisible por el frame {frame_width}x{frame_height}"
        )
    columns = sheet.width // frame_width
    rows = sheet.height // frame_height
    frames: list[tuple[int, int, Image.Image]] = []
    for direction in range(rows):
        for frame in range(columns):
            box = (
                frame * frame_width,
                direction * frame_height,
                (frame + 1) * frame_width,
                (direction + 1) * frame_height,
            )
            frames.append((direction, frame, sheet.crop(box)))
    return frames


def process_animations(
    zip_path: Path,
    output_root: Path,
    target_width: int,
    target_height: int,
    character: str = "Groudon",
) -> dict[str, Any]:
    with zipfile.ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        xml_name = "AnimData.xml"
        xml_bytes = archive.read(xml_name)
        animation_specs, aliases = parse_animdata(xml_bytes)
        output_root.mkdir(parents=True, exist_ok=True)
        (output_root / "AnimData.xml").write_bytes(xml_bytes)

        manifest: dict[str, Any] = {
            "character": character,
            "source_zip": str(zip_path),
            "target_display": {
                "width": target_width,
                "height": target_height,
                "orientation": "landscape",
            },
            "formats": {
                "png": "RGBA source/display preview",
                "rgb565": "2 bytes per pixel, big-endian, RGB565",
                "mask": "1 byte per pixel, 0 transparent / 255 visible",
            },
            "animations": {},
            "aliases": aliases,
        }

        for spec in animation_specs:
            name = spec["name"]
            sheet_name = f"{name}-Anim.png"
            if sheet_name not in names:
                continue
            sheet = Image.open(io.BytesIO(archive.read(sheet_name))).convert("RGBA")
            frames = crop_sheet_frames(sheet, spec["frame_width"], spec["frame_height"])
            columns = sheet.width // spec["frame_width"]
            rows = sheet.height // spec["frame_height"]
            durations = spec["durations"] or [1] * columns
            animation_manifest: dict[str, Any] = {
                "index": spec["index"],
                "source_sheet": sheet_name,
                "frame_width": spec["frame_width"],
                "frame_height": spec["frame_height"],
                "columns": columns,
                "directions": rows,
                "frames_per_direction": columns,
                "durations": durations,
                "frames": [],
            }
            for direction, frame_number, frame in frames:
                frame_name = f"d{direction:02d}_f{frame_number:02d}"
                original_png = output_root / "frames" / "original" / name / f"{frame_name}.png"
                display_png = output_root / "frames" / f"display_{target_width}x{target_height}" / name / f"{frame_name}.png"
                rgb565_path = output_root / "rgb565" / name / f"{frame_name}.bin"
                mask_path = output_root / "mask" / name / f"{frame_name}.bin"
                display_frame, placement = fit_for_display(frame, target_width, target_height)
                save_embedded_assets(frame, original_png, rgb565_path.with_name(f"{frame_name}.source.rgb565"), mask_path.with_name(f"{frame_name}.source.mask"))
                display_rgb565 = output_root / "rgb565" / f"display_{target_width}x{target_height}" / name / f"{frame_name}.bin"
                display_mask = output_root / "mask" / f"display_{target_width}x{target_height}" / name / f"{frame_name}.bin"
                save_embedded_assets(display_frame, display_png, display_rgb565, display_mask)
                entry: dict[str, Any] = {
                    "name": frame_name,
                    "direction": direction,
                    "frame": frame_number,
                    "duration": durations[frame_number % len(durations)],
                    "source_size": {"width": frame.width, "height": frame.height},
                    "display": placement,
                    "source_png": str(original_png.relative_to(output_root)).replace("\\", "/"),
                    "display_png": str(display_png.relative_to(output_root)).replace("\\", "/"),
                    "rgb565": str(display_rgb565.relative_to(output_root)).replace("\\", "/"),
                    "mask": str(display_mask.relative_to(output_root)).replace("\\", "/"),
                }
                animation_manifest["frames"].append(entry)
                frame.close()

            for companion in ("Shadow", "Offsets"):
                companion_name = f"{name}-{companion}.png"
                if companion_name not in names:
                    continue
                companion_sheet = Image.open(io.BytesIO(archive.read(companion_name))).convert("RGBA")
                companion_frames = crop_sheet_frames(companion_sheet, spec["frame_width"], spec["frame_height"])
                for direction, frame_number, companion_frame in companion_frames:
                    frame_name = f"d{direction:02d}_f{frame_number:02d}.png"
                    companion_path = output_root / "companion" / companion.lower() / name / frame_name
                    companion_path.parent.mkdir(parents=True, exist_ok=True)
                    companion_frame.save(companion_path, format="PNG", optimize=True)
                    companion_frame.close()
                companion_sheet.close()

            manifest["animations"][name] = animation_manifest
            sheet.close()

    write_json(output_root / "manifest.json", manifest)
    return manifest


PMD_PORTRAIT_NAMES = {
    (0, 0): "Normal",
    (0, 1): "Happy",
    (0, 2): "Pain",
    (0, 3): "Angry",
    (0, 4): "Worried",
    (1, 0): "Sad",
    (1, 1): "Crying",
    (1, 2): "Shouting",
    (1, 3): "Teary-Eyed",
    (1, 4): "Determined",
    (2, 0): "Joyous",
    (2, 1): "Inspired",
    (2, 2): "Surprised",
    (2, 3): "Dizzy",
    (3, 1): "Sigh",
    (3, 2): "Stunned",
    (3, 4): "Special3",
}


def process_portraits(source_path: Path, output_root: Path, character: str = "Groudon") -> dict[str, Any]:
    output_root.mkdir(parents=True, exist_ok=True)
    image = Image.open(source_path).convert("RGBA")
    cell_width = 40
    cell_height = 40
    count = 0
    portraits: list[dict[str, Any]] = []
    for row in range(image.height // cell_height):
        for column in range(image.width // cell_width):
            box = (
                column * cell_width,
                row * cell_height,
                (column + 1) * cell_width,
                (row + 1) * cell_height,
            )
            tile = image.crop(box)
            if tile.getchannel("A").getbbox() is None:
                tile.close()
                continue
            count += 1
            emotion = PMD_PORTRAIT_NAMES.get((row, column)) if character == "Larvitar" else None
            suffix = emotion if emotion is not None else f"{count:02d}"
            name = f"{character}_Portrait_{suffix}"
            png_path = output_root / f"{name}.png"
            rgb565_path = output_root / "rgb565" / f"{name}.bin"
            mask_path = output_root / "mask" / f"{name}.bin"
            save_embedded_assets(tile, png_path, rgb565_path, mask_path)
            portraits.append(
                {
                    "name": name,
                    "row": row,
                    "column": column,
                    "width": tile.width,
                    "height": tile.height,
                    "png": str(png_path.relative_to(output_root)).replace("\\", "/"),
                    "rgb565": str(rgb565_path.relative_to(output_root)).replace("\\", "/"),
                    "mask": str(mask_path.relative_to(output_root)).replace("\\", "/"),
                }
            )
            tile.close()
    image.close()
    manifest = {
        "character": character,
        "source_image": str(source_path),
        "cell_size": {"width": cell_width, "height": cell_height},
        "count": count,
        "formats": {
            "rgb565": "2 bytes per pixel, big-endian, RGB565",
            "mask": "1 byte per pixel, 0 transparent / 255 visible",
        },
        "portraits": portraits,
    }
    write_json(output_root / "manifest.json", manifest)
    return manifest


def main() -> None:
    args = parse_args()
    character = args.character or args.zip.stem.removesuffix(" sprites")
    animation_manifest = process_animations(
        args.zip,
        args.animation_output,
        args.target_width,
        args.target_height,
        character,
    )
    portrait_manifest = process_portraits(args.portraits, args.portrait_output, character)
    animation_count = len(animation_manifest["animations"])
    frame_count = sum(len(value["frames"]) for value in animation_manifest["animations"].values())
    print(f"Animations processed: {animation_count}")
    print(f"Animation frames processed: {frame_count}")
    print(f"Portraits processed: {portrait_manifest['count']}")
    print(f"Target display: {args.target_width}x{args.target_height}")


if __name__ == "__main__":
    main()
