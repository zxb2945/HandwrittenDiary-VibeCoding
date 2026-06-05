from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from .baidu_ocr import BaiduOcrClient
from .cli import (
    OcrResult,
    discover_images,
    extract_text,
    load_env_file,
    load_key_file,
    safe_stem,
    write_combined,
    write_result,
)


class DiaryOcrBackend(QObject):
    imagesChanged = Signal()
    selectedIndexChanged = Signal()
    inputDirChanged = Signal()
    outputDirChanged = Signal()
    keyFileChanged = Signal()
    runningChanged = Signal()
    progressChanged = Signal()
    currentTextChanged = Signal()
    logChanged = Signal()

    _imageProcessed = Signal(int, str, str, str, dict)
    _batchFinished = Signal(str)
    _batchFailed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._input_dir = "testphoto"
        self._output_dir = "ocr_output"
        self._key_file = str(Path("key") / "BaiduOCRKey.txt")
        self._images: list[dict[str, Any]] = []
        self._selected_index = -1
        self._running = False
        self._progress = 0.0
        self._log = ""

        self._imageProcessed.connect(self._on_image_processed)
        self._batchFinished.connect(self._on_batch_finished)
        self._batchFailed.connect(self._on_batch_failed)

        self.refreshImages()

    @Property("QVariantList", notify=imagesChanged)
    def images(self) -> list[dict[str, Any]]:
        return self._images

    @Property(str, notify=inputDirChanged)
    def inputDir(self) -> str:
        return self._input_dir

    @Property(str, notify=outputDirChanged)
    def outputDir(self) -> str:
        return self._output_dir

    @Property(str, notify=keyFileChanged)
    def keyFile(self) -> str:
        return self._key_file

    @Property(int, notify=selectedIndexChanged)
    def selectedIndex(self) -> int:
        return self._selected_index

    @Property(bool, notify=runningChanged)
    def running(self) -> bool:
        return self._running

    @Property(float, notify=progressChanged)
    def progress(self) -> float:
        return self._progress

    @Property(str, notify=currentTextChanged)
    def currentText(self) -> str:
        if 0 <= self._selected_index < len(self._images):
            return str(self._images[self._selected_index].get("text", ""))
        return ""

    @Property(str, notify=logChanged)
    def log(self) -> str:
        return self._log

    @Slot(str)
    def setInputDir(self, value: str) -> None:
        cleaned = self._clean_dialog_path(value)
        if cleaned and cleaned != self._input_dir:
            self._input_dir = cleaned
            self.inputDirChanged.emit()
            self.refreshImages()

    @Slot(str)
    def setOutputDir(self, value: str) -> None:
        cleaned = self._clean_dialog_path(value)
        if cleaned and cleaned != self._output_dir:
            self._output_dir = cleaned
            self.outputDirChanged.emit()

    @Slot(str)
    def setKeyFile(self, value: str) -> None:
        cleaned = self._clean_dialog_path(value)
        if cleaned and cleaned != self._key_file:
            self._key_file = cleaned
            self.keyFileChanged.emit()

    @Slot()
    def chooseInputDir(self) -> None:
        selected = QFileDialog.getExistingDirectory(None, "Select image folder", self._input_dir)
        if selected:
            self.setInputDir(selected)

    @Slot()
    def chooseOutputDir(self) -> None:
        selected = QFileDialog.getExistingDirectory(None, "Select output folder", self._output_dir)
        if selected:
            self.setOutputDir(selected)

    @Slot()
    def chooseKeyFile(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            None,
            "Select Baidu OCR key file",
            self._key_file,
            "Text files (*.txt);;All files (*)",
        )
        if selected:
            self.setKeyFile(selected)

    @Slot()
    def refreshImages(self) -> None:
        input_path = Path(self._input_dir)
        image_paths = discover_images(input_path, recursive=False) if input_path.exists() else []
        self._images = [self._build_image_item(path) for path in image_paths]
        self._selected_index = 0 if self._images else -1
        self._progress = 0.0
        self._log = f"Loaded {len(self._images)} image(s) from {self._input_dir}."
        self.imagesChanged.emit()
        self.selectedIndexChanged.emit()
        self.currentTextChanged.emit()
        self.progressChanged.emit()
        self.logChanged.emit()

    @Slot(int)
    def selectImage(self, index: int) -> None:
        if index < 0 or index >= len(self._images) or index == self._selected_index:
            return
        self._selected_index = index
        self.selectedIndexChanged.emit()
        self.currentTextChanged.emit()

    @Slot(str)
    def saveCurrentText(self, text: str) -> None:
        if not (0 <= self._selected_index < len(self._images)):
            return
        self._images[self._selected_index]["text"] = text
        if self._images[self._selected_index]["status"] == "done":
            self._images[self._selected_index]["statusLabel"] = "Edited"
        self.imagesChanged.emit()
        self.currentTextChanged.emit()

    @Slot()
    def startOcr(self) -> None:
        if self._running:
            return
        if not self._images:
            self._log = "No images to process."
            self.logChanged.emit()
            return

        self._running = True
        self._progress = 0.0
        for image in self._images:
            image["status"] = "queued"
            image["statusLabel"] = "Queued"
            image["error"] = ""
        self.runningChanged.emit()
        self.progressChanged.emit()
        self.imagesChanged.emit()
        self._log = "OCR started."
        self.logChanged.emit()

        worker = threading.Thread(target=self._run_ocr_batch, daemon=True)
        worker.start()

    @Slot(result=str)
    def exportMarkdown(self) -> str:
        results = self._results_from_images()
        output_dir = Path(self._output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        combined_path = write_combined(results, output_dir, "md")
        self._log = f"Markdown exported: {combined_path}"
        self.logChanged.emit()
        return str(combined_path)

    def _run_ocr_batch(self) -> None:
        try:
            load_env_file(Path(".env"))
            credentials = load_key_file(Path(self._key_file))
            api_key = credentials.get("api_key", "") or os.getenv("BAIDU_OCR_API_KEY", "")
            secret_key = credentials.get("secret_key", "") or os.getenv("BAIDU_OCR_SECRET_KEY", "")
            client = BaiduOcrClient(api_key, secret_key)

            text_dir = Path(self._output_dir) / "texts"
            metadata_dir = Path(self._output_dir) / "metadata"
            text_dir.mkdir(parents=True, exist_ok=True)
            metadata_dir.mkdir(parents=True, exist_ok=True)

            results: list[OcrResult] = []
            for index, item in enumerate(list(self._images)):
                image_path = Path(str(item["path"]))
                try:
                    response = client.recognize_handwriting(image_path)
                    text = extract_text(response)
                    result = OcrResult(
                        image_path=image_path,
                        text=text,
                        raw_response=response,
                        succeeded=True,
                    )
                    write_result(result, text_dir, metadata_dir)
                    results.append(result)
                    self._imageProcessed.emit(index, "done", "Done", text, response)
                except Exception as exc:
                    self._imageProcessed.emit(index, "error", "Error", "", {"error": str(exc)})

            combined_path = write_combined(results, Path(self._output_dir), "md")
            self._batchFinished.emit(str(combined_path))
        except Exception as exc:
            self._batchFailed.emit(str(exc))

    @Slot(int, str, str, str, dict)
    def _on_image_processed(
        self,
        index: int,
        status: str,
        status_label: str,
        text: str,
        raw_response: dict,
    ) -> None:
        if not (0 <= index < len(self._images)):
            return
        self._images[index]["status"] = status
        self._images[index]["statusLabel"] = status_label
        self._images[index]["text"] = text
        self._images[index]["rawResponse"] = raw_response
        self._images[index]["error"] = str(raw_response.get("error", ""))
        self._progress = self._processed_count() / max(len(self._images), 1)
        self._log = f"Processed {self._processed_count()} of {len(self._images)} image(s)."
        self.imagesChanged.emit()
        self.progressChanged.emit()
        self.logChanged.emit()
        if index == self._selected_index:
            self.currentTextChanged.emit()

    @Slot(str)
    def _on_batch_finished(self, combined_path: str) -> None:
        self._running = False
        self._progress = 1.0
        self._log = f"OCR finished. Markdown: {combined_path}"
        self.runningChanged.emit()
        self.progressChanged.emit()
        self.logChanged.emit()

    @Slot(str)
    def _on_batch_failed(self, message: str) -> None:
        self._running = False
        self._log = f"OCR failed: {message}"
        self.runningChanged.emit()
        self.logChanged.emit()

    def _build_image_item(self, path: Path) -> dict[str, Any]:
        text_path = Path(self._output_dir) / "texts" / f"{safe_stem(path)}.txt"
        text = ""
        status = "idle"
        status_label = "Ready"
        if text_path.exists():
            text = text_path.read_text(encoding="utf-8-sig")
            status = "done"
            status_label = "Loaded"

        return {
            "name": path.name,
            "path": str(path),
            "url": QUrl.fromLocalFile(str(path.resolve())).toString(),
            "text": text,
            "status": status,
            "statusLabel": status_label,
            "error": "",
            "rawResponse": {},
        }

    def _results_from_images(self) -> list[OcrResult]:
        results: list[OcrResult] = []
        for image in self._images:
            text = str(image.get("text", ""))
            if not text.strip():
                continue
            results.append(
                OcrResult(
                    image_path=Path(str(image["path"])),
                    text=text,
                    raw_response=dict(image.get("rawResponse", {})),
                    succeeded=True,
                )
            )
        return results

    def _processed_count(self) -> int:
        return sum(1 for image in self._images if image["status"] in {"done", "error"})

    def _clean_dialog_path(self, value: str) -> str:
        if value.startswith("file:///"):
            return QUrl(value).toLocalFile()
        return value.strip()
