from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .baidu_ocr import BaiduOcrClient, BaiduOcrError


SUPPORTED_IMAGE_EXTENSIONS = {
    ".bmp",
    ".jpeg",
    ".jpg",
    ".png",
    ".tif",
    ".tiff",
    ".webp",
}


@dataclass(frozen=True)
class OcrResult:
    image_path: Path
    text: str
    raw_response: dict
    succeeded: bool
    error: str | None = None


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue

        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_key_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}

    credentials: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue

        key, value = stripped.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key in {"api_key", "secret_key"} and value:
            credentials[key] = value

    return credentials


def discover_images(input_path: Path, *, recursive: bool) -> list[Path]:
    if input_path.is_file():
        return [input_path] if is_supported_image(input_path) else []

    iterator: Iterable[Path]
    iterator = input_path.rglob("*") if recursive else input_path.glob("*")
    return sorted(
        (path for path in iterator if path.is_file() and is_supported_image(path)),
        key=lambda path: str(path).lower(),
    )


def is_supported_image(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS


def recognize_image(client: BaiduOcrClient, image_path: Path) -> OcrResult:
    try:
        response = client.recognize_handwriting(image_path)
        text = extract_text(response)
        return OcrResult(image_path=image_path, text=text, raw_response=response, succeeded=True)
    except BaiduOcrError as exc:
        return OcrResult(
            image_path=image_path,
            text="",
            raw_response={},
            succeeded=False,
            error=str(exc),
        )


def extract_text(response: dict) -> str:
    words_result = response.get("words_result", [])
    lines = [str(item.get("words", "")).strip() for item in words_result]
    return "\n".join(line for line in lines if line)


def write_result(result: OcrResult, text_dir: Path, metadata_dir: Path) -> None:
    stem = safe_stem(result.image_path)
    text_path = text_dir / f"{stem}.txt"
    metadata_path = metadata_dir / f"{stem}.json"

    text_path.write_text(result.text, encoding="utf-8-sig")
    metadata = {
        "source_image": to_relative_text(result.image_path),
        "succeeded": result.succeeded,
        "error": result.error,
        "text_file": to_relative_text(text_path),
        "raw_response": result.raw_response,
    }
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def write_combined(results: list[OcrResult], output_dir: Path, file_format: str) -> Path:
    combined_path = output_dir / f"combined_diary.{file_format}"

    if file_format == "md":
        chunks = [
            format_markdown_entry(result)
            for result in results
            if result.succeeded and result.text.strip()
        ]
        combined_path.write_text("\n\n".join(chunks).strip() + "\n", encoding="utf-8-sig")
        return combined_path

    chunks = [
        format_text_entry(result)
        for result in results
        if result.succeeded and result.text.strip()
    ]
    combined_path.write_text("\n\n".join(chunks).strip() + "\n", encoding="utf-8-sig")
    return combined_path


def format_markdown_entry(result: OcrResult) -> str:
    return f"## {result.image_path.name}\n\n{result.text.strip()}"


def format_text_entry(result: OcrResult) -> str:
    line = "=" * len(result.image_path.name)
    return f"{result.image_path.name}\n{line}\n{result.text.strip()}"


def safe_stem(path: Path) -> str:
    relative_parts = [part for part in path.with_suffix("").parts if part not in (path.anchor,)]
    stem = "__".join(relative_parts[-3:]).lower()
    return "".join(char if char.isalnum() or char in ("-", "_") else "_" for char in stem)


def to_relative_text(path: Path) -> str:
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)
