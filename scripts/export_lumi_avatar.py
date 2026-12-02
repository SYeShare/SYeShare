#!/usr/bin/env python3
"""Optional raster export for GitHub avatar upload; requires PySide6."""
from pathlib import Path
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtCore import Qt
root = Path(__file__).resolve().parents[1] / "assets" / "lumi"
app = QGuiApplication([])
renderer = QSvgRenderer(str(root / "avatar.svg"))
if not renderer.isValid():
    raise SystemExit("Invalid avatar SVG")
image = QImage(512, 512, QImage.Format_ARGB32)
image.fill(Qt.transparent)
painter = QPainter(image)
painter.setRenderHint(QPainter.Antialiasing)
renderer.render(painter)
painter.end()
if not image.save(str(root / "avatar.png")):
    raise SystemExit("PNG export failed")
print("Avatar PNG exported: 512 x 512")
