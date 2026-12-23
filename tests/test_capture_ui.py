"""The documented capture command must work with both quiet-rule page names."""

import os
from pathlib import Path
import subprocess
import sys

from PySide6.QtGui import QImage


def test_capture_quiet_rules_keeps_legacy_route(tmp_path):
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="1")
    env["PYTHONPATH"] = os.pathsep.join([str(root / "src"), env.get("PYTHONPATH", "")])
    for page in ("免打扰", "自动日程"):
        target = tmp_path / f"{page}.png"
        subprocess.run(
            [sys.executable, "-m", "scripts.capture_ui", "--theme", "dark",
             "--page", page, "--output", str(target)],
            check=True, cwd=root, env=env, timeout=45,
        )
        image = QImage(str(target))
        assert not image.isNull()
        assert image.width() >= 900 and image.height() >= 600
