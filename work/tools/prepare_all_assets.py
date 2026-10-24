#!/usr/bin/env python3
"""Prepare every mascot package found in PET/assets/mascota/originales."""

from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

from asset_pipeline import process_animations, process_portraits


PET_ROOT = Path(__file__).resolve().parents[2]
ANIMATION_INPUT = PET_ROOT / "assets" / "mascota" / "animaciones" / "originales"
PORTRAIT_INPUT = PET_ROOT / "assets" / "mascota" / "retratos" / "originales"
ANIMATION_OUTPUT = PET_ROOT / "assets" / "mascota" / "animaciones" / "exportadas"
PORTRAIT_OUTPUT = PET_ROOT / "assets" / "mascota" / "retratos" / "exportadas"
CATALOG_PATH = PET_ROOT / "assets" / "mascota" / "asset_catalog.json"


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def character_from_zip(path: Path) -> str:
    return path.name.removesuffix(" sprites.zip")


def find_portrait(character: str, portrait_files: list[Path]) -> tuple[Path | None, float]:
    exact_name = normalize(character)
    ranked = []
    for candidate in portrait_files:
        candidate_name = candidate.name.removesuffix(" portraits.png")
        score = difflib.SequenceMatcher(None, exact_name, normalize(candidate_name)).ratio()
        ranked.append((score, candidate))
    if not ranked:
        return None, 0.0
    ranked.sort(key=lambda item: item[0], reverse=True)
    score, candidate = ranked[0]
    return (candidate, score) if score >= 0.70 else (None, score)


def main() -> None:
    zips = sorted(ANIMATION_INPUT.glob("* sprites.zip"))
    portraits = sorted(PORTRAIT_INPUT.glob("* portraits.png"))
    catalog = {
        "target_display": {"width": 160, "height": 80, "orientation": "landscape"},
        "mascots": [],
        "unmatched_portraits": [str(path) for path in portraits],
    }
    for zip_path in zips:
        character = character_from_zip(zip_path)
        portrait_path, match_score = find_portrait(character, portraits)
        if portrait_path is None:
            raise FileNotFoundError(f"No se encontró retrato para {character}")
        if str(portrait_path) in catalog["unmatched_portraits"]:
            catalog["unmatched_portraits"].remove(str(portrait_path))

        animation_manifest = process_animations(
            zip_path,
            ANIMATION_OUTPUT / character,
            target_width=160,
            target_height=80,
            character=character,
        )
        portrait_manifest = process_portraits(
            portrait_path,
            PORTRAIT_OUTPUT / character,
            character=character,
        )
        animation_count = len(animation_manifest["animations"])
        frame_count = sum(len(value["frames"]) for value in animation_manifest["animations"].values())
        catalog["mascots"].append(
            {
                "name": character,
                "animation_source": str(zip_path),
                "portrait_source": str(portrait_path),
                "portrait_match_score": round(match_score, 4),
                "unique_animations": animation_count,
                "aliases": animation_manifest["aliases"],
                "animation_frames": frame_count,
                "portraits": portrait_manifest["count"],
                "animation_manifest": str((ANIMATION_OUTPUT / character / "manifest.json")),
                "portrait_manifest": str((PORTRAIT_OUTPUT / character / "manifest.json")),
            }
        )
        print(f"{character}: {animation_count} animaciones, {frame_count} frames, {portrait_manifest['count']} retratos")

    CATALOG_PATH.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Mascotas preparadas: {len(catalog['mascots'])}")
    print(f"Catálogo: {CATALOG_PATH}")
    if catalog["unmatched_portraits"]:
        print("Retratos sin ZIP:")
        for path in catalog["unmatched_portraits"]:
            print(f"  {path}")


if __name__ == "__main__":
    main()
