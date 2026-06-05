from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from .qt_backend import DiaryOcrBackend


def main() -> int:
    app = QGuiApplication(sys.argv)
    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda warnings: [print(warning.toString()) for warning in warnings])

    backend = DiaryOcrBackend()
    engine.rootContext().setContextProperty("backend", backend)

    qml_path = Path(__file__).parent / "ui" / "Main.qml"
    if not qml_path.exists():
        print(f"QML file not found: {qml_path}")
        return 1

    engine.load(QUrl.fromLocalFile(str(qml_path)))

    if not engine.rootObjects():
        print(f"Could not load QML window: {qml_path}")
        return 1

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
