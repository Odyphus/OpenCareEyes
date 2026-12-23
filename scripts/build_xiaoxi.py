"""Render bundled static fallback poses and previews from Xiaoxi's live rig."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from opencareyes.ui.companion_motion import CompanionRig, CONTINUOUS, pose_at


ROOT = Path(__file__).resolve().parents[1] / "assets" / "pets"
DURATIONS_MS = {
    "idle": 3200,
    "sleep": 3200,
    "move": 640,
    "look_cursor": 1200,
    "click_reaction": 1150,
    "drag_hold": 700,
    "drag_release": 680,
    "right_click_reaction": 900,
    "rest_prompt": 1700,
    "play": 2260,
    "yawn": 1440,
    "edge_paw": 1220,
}


def main():
    app = QGuiApplication.instance() or QGuiApplication([])
    folder = ROOT / "tide_whale"
    (folder / "poses").mkdir(parents=True, exist_ok=True)
    rig = CompanionRig("tide_whale")
    original = json.loads((ROOT / "snow_ferret/manifest.json").read_text(encoding="utf-8"))
    pack = {
        "schema_version": 3,
        "pet_id": rig.pet_id,
        "display_name": "小汐 · 蓝鲸",
        "pack_version": "1.0.0",
        "min_app_version": "0.10.0b15",
        "author": "OpenCareEyes Contributors",
        "license": "Apache-2.0",
        "canvas_size": [192, 192],
        "asset_scale": 2,
        "default_scale": 100,
        "preview_path": "preview.png",
        "visual_theme": {
            "accent": "#4083D8",
            "warm_accent": "#F6B747",
            "stage_light": "#E7F5FE",
            "stage_dark": "#172748",
        },
        "personality": {
            "activity": 60,
            "curiosity": 83,
            "playfulness": 73,
            "sleepiness": 46,
            "sociability": 77,
            "walk_speed": 42,
        },
        "actions": {},
        "event_bindings": original["event_bindings"],
    }
    for action, ms in DURATIONS_MS.items():
        path = f"poses/{action}.png"
        t = 0.38 if action != "idle" else 0
        frame = rig.render(pose_at(action, t, t * ms / 1000, ms / 1000))
        if not frame.save(str(folder / path)):
            raise OSError(path)
        if action == "idle":
            image = frame.scaled(512, 512, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            if not image.save(str(folder / "preview.png")):
                raise OSError("preview.png")
        if action == "sleep" and not frame.save(str(folder / "rest_sleep.png")):
            raise OSError("rest_sleep.png")
        loop = action in CONTINUOUS
        frames = [{"path": path, "duration_ms": ms}]
        if not loop:
            # The fallback must release interaction ownership even if SVG
            # decoding was unavailable when the companion was selected.
            frames = [
                {"path": path, "duration_ms": ms - 160},
                {"path": "poses/idle.png", "duration_ms": 160},
            ]
        pack["actions"][action] = {"loop": loop, "frames": frames}
    (folder / "manifest.json").write_text(
        json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    app.quit()


if __name__ == "__main__":
    main()
