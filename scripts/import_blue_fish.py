"""Import existing YunYueSama clips into the standard OpenCareEyes PNG pack.

Pass a local checkout of the pinned upstream revision. No network, JS execution,
redrawing, rescaling or interpolation. Keep the original cell pixels and
coalesce repeated frames to fit the pack's 50 ms minimum dwell time.
"""

from __future__ import annotations

import argparse
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
import shutil

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

from opencareyes.domain.companion_actions import FISH_EVENTS, FISH_TRICKS, STROLL_KEYS

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets/pets/tide_whale"
REVISION = "15aa825e16c832a049800797789506e639ddba09"


def import_pack(checkout: Path) -> None:
    source = checkout / "assets/whale"
    hashes = json.loads((ROOT / "artwork/companion/blue-fish-sources.json").read_text("utf-8"))
    if hashes["commit"] != REVISION:
        raise ValueError("Check the upstream revision and licensing before updating the pack")
    for name, digest in hashes["sha256"].items():
        if hashlib.sha256((checkout / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Expected {name} from {REVISION}")
    clips = json.loads((source / "v4/manifest.v4.json").read_text("utf-8"))["clips"]
    pack_file = DEST / "manifest.json"
    pack = json.loads(pack_file.read_text("utf-8"))
    pack.update(schema_version=4, min_app_version="0.10.0b17",
                display_name="蓝色大肥鱼", author="YunYueSama", pack_version="2.0.0",
                license="大肥鱼项目署名许可 1.0", actions={})
    pack["event_bindings"].update(FISH_EVENTS)
    pack["event_bindings"]["application.focus"] = "read"
    for name in ("curtsy", "hum", "proud", "dance", "peek", "edge_paw", "yawn",
                 "think", "sneak", "dictionary", "token-game"):
        pack["event_bindings"][f"autonomous.{name}"] = name
    for name in ("LICENSE", "ASSET_LICENSE.md"):
        shutil.copyfile(checkout / name, ROOT / "licenses" / ("blue-fish-" + name + ".txt"))
    shutil.copyfile(source / "portrait.png", DEST / "preview.png")
    (DEST / "sprites").mkdir(exist_ok=True)

    @lru_cache(maxsize=2)
    def atlas(name):
        image = QImage(str(source / (name + ".png")))
        if image.isNull():
            raise ValueError(name)
        return image

    def cell(name, index):
        image = atlas(name)
        cols = 2 if name == "idle-front" else 4
        side = image.width() // cols
        y, x = divmod(index, cols)
        if (y + 1) * side > image.height():
            raise ValueError(f"Invalid source cell {name} {index}")
        return image.copy(x * side, y * side, side, side)

    def clip(key):
        original = clips[key]
        entries = []
        for frame, delay in zip(original["frames"], original["times"], strict=True):
            ref = tuple(frame)
            if entries and entries[-1][0] == ref:
                entries[-1][1] += delay
            else:
                entries.append([ref, delay])
        # Preserve the overall tempo when a source drawing lasts <50 ms.
        debt = 0
        result = []
        for ref, delay in entries:
            dwell = max(50, round(delay - debt))
            debt += dwell - delay
            result.append((ref, dwell))
        return result

    pages = {}

    def store(name, sequence, loop=False, still_ms=0):
        refs = list(dict.fromkeys(ref for ref, _ in sequence))
        side = cell(*refs[0]).width()
        layout = dict(pages)
        # Reuse complete pages for alternate animations such as nap and wake.
        if all(ref in pages for ref in refs):
            refs = []
        # Eight cells per page keeps a 512 px page within 8 MiB decoded.
        for page, offset in enumerate(range(0, len(refs), 8)):
            group = refs[offset:offset + 8]
            path = f"sprites/{name}-{page}.png"
            cols = min(4, len(group))
            sheet = QImage(cols * side, math.ceil(len(group) / cols) * side, QImage.Format_RGBA8888)
            sheet.fill(0)
            # Avoid QPainter's premultiplied-alpha round trip at translucent edges.
            target = sheet.bits()
            for n, ref in enumerate(group):
                img = cell(*ref).convertToFormat(sheet.format())
                x, y = n % cols * side, n // cols * side
                if img.width() != side or img.height() != side:
                    raise ValueError(f"Mixed cell sizes in {name}")
                pixels = img.constBits()
                stride = img.bytesPerLine()
                for row in range(side):
                    start = (y + row) * sheet.bytesPerLine() + 4 * x
                    target[start:start + stride] = pixels[row * stride:(row + 1) * stride]
                layout[ref] = dict(path=path, source_rect=[x, y, side, side])
                pages[ref] = layout[ref]
            if not sheet.save(str(DEST / path)):
                raise OSError(path)
            verify = QImage(str(DEST / path))
            for ref in group:
                original = cell(*ref).convertToFormat(QImage.Format_RGBA8888)
                saved = verify.copy(*layout[ref]["source_rect"]).convertToFormat(original.format())
                if original != saved:
                    raise ValueError(f"Pixel mismatch in {ref}")
        frames = [dict(**layout[ref], duration_ms=ms) for ref, ms in sequence]
        still = 0
        for i, (_, duration) in enumerate(sequence):
            still = i
            if still_ms < duration:
                break
            still_ms -= duration
        pack["actions"][name] = dict(loop=loop, frames=frames, static_frame=still)

    # Upstream idle-front eye states and blinkAt intervals. The desktop clock
    # can sleep between blinks instead of ticking through duplicate frames.
    idle = []
    for i, interval in enumerate((4200, 5700, 4300, 6600, 5100)):
        idle.extend((("idle-front", n), ms) for n, ms in
                    [(0, interval - 200), (2, 65), (1, 50), (2, 85)])
        if i in (0, 2, 4):
            idle.extend(clip("shift" if i != 2 else "settle"))
    store("idle", idle, True)
    # The first half of each authored turn faces the pointer without turning
    # away from the viewer. The rest of the turn leads into the walk cycle.
    left = clip("stop-left")[-5:-1]
    right = clip("stop-right")[-5:-1][::-1]
    turns = [ref for ref, _ in left] + [("idle-front", 0)] + [ref for ref, _ in right]
    store("look_turn", [(ref, 50) for ref in turns])
    slots = pack["actions"]["look_turn"]["frames"]
    pack["actions"]["look_cursor"] = {"loop": True, "frames": slots[::4]}
    # Walk out and back, mirroring only after the front-facing pivot.
    step = clip("right")[::3]
    stop = clip("stop-right")[::2]
    stroll = stop[::-1] + step + stop + stop[-2::-1] + step + stop
    if len(stroll) != STROLL_KEYS[-1]:
        raise ValueError("Walk timing and frame count must match")
    store("move", [(ref, 50) for ref, _ in stroll], True)
    # Lift the feet on pickup, then hold the last pose until release.
    pickup = [(("inbetween-jump", n), 50) for n in (3, 5, 7, 9, 11, 13)]
    store("drag_hold", pickup, still_ms=250)
    # Keep the actual resting pose visible while sleep owns the surface.
    sleep = clip("sleep")
    if not cell(*sleep[-1][0]).save(str(DEST / "rest_sleep.png")):
        raise OSError("rest_sleep.png")
    store("sleep", sleep, still_ms=2240)
    # Read only the pinned captions and thumbnail timings, never execute JS.
    records = re.findall(r"\['[^']+','([^']+)',(\d+)", (
        checkout / "packages/core/gallery.js").read_text("utf-8"))
    if [item[0] for item in records] != [trick.title for trick in FISH_TRICKS[:24]]:
        raise ValueError("Unexpected upstream gallery order")
    times = [int(ms) for _, ms in records] + [800, 610, 450, 500, 770, 530]
    gallery = QImage(str(source / "v4/gallery.webp"))
    if (gallery.width(), gallery.height()) != (192 * len(records), 192):
        raise ValueError("Unexpected gallery dimensions")
    sheet = QImage(192 * 6, 192 * 5, QImage.Format_RGBA8888)
    sheet.fill(0)
    for i, (trick, when) in enumerate(zip(FISH_TRICKS, times, strict=True)):
        if trick.action == "dizzy":
            # Drive the orbiting stars from the same clock as the expressions.
            states = [8, 9, 10, 10, 9, 8] + [12, 13, 14, 15, 15, 14, 13, 12] * 4
            sequence = [(("reactions", n), 55) for n in states + [8, 9, 8, 0]]
        else:
            sequence = clip(trick.clip)
        if trick.action == "nap":
            sequence[-1] = (sequence[-1][0], 1250)
            sequence.extend(clip("wake"))
        elif trick.action in {"think", "dictionary", "review", "recheck", "waiting"}:
            sequence[-1] = (sequence[-1][0], 900)
        store(trick.action, sequence, still_ms=when)
        if i < len(records):
            thumb = gallery.copy(i * 192, 0, 192, 192)
        else:
            index = pack["actions"][trick.action]["static_frame"]
            thumb = cell(*sequence[index][0]).scaled(
                192, 192, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        with QPainter(sheet) as painter:
            painter.setCompositionMode(QPainter.CompositionMode_Source)
            painter.drawImage(i % 6 * 192, i // 6 * 192, thumb)
    if not sheet.save(str(DEST / "gallery.png")):
        raise OSError("gallery.png")
    store("drag_release", clip("fall") + clip("land"))
    reading = []
    for key, dwell in (("dictionary", 7500), ("review", 4800), ("think", 5700)):
        section = clip(key)
        section[-1] = (section[-1][0], dwell)
        reading.extend(section)
    store("read", reading, True, still_ms=560)
    count = sum(len(action["frames"]) for action in pack["actions"].values())
    if count > 512:
        raise ValueError(f"{count} frames exceed the schema-v4 limit")
    print(f"{len(FISH_TRICKS)} gallery actions, {count} frame entries, {len(pages)} source cells")
    pack_file.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    import_pack(parser.parse_args().checkout)
