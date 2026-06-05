# HandwrittenDiary-OCR

HandwrittenDiary-OCR is a small Python tool for digitizing handwritten Chinese diary pages with Baidu OCR. It can process one image, a folder of images, or a nested folder tree, then save both per-image OCR results and a combined diary document.

## Features

- Uses Baidu OCR handwriting recognition for Chinese handwritten text.
- Processes `.jpg`, `.jpeg`, `.png`, `.bmp`, `.tif`, `.tiff`, and `.webp` images.
- Supports batch processing and optional recursive folder scanning.
- Saves each image result as a `.txt` file.
- Generates a combined `.md` or `.txt` document in image filename order.
- Keeps a JSON metadata file with OCR status and raw OCR words.

## Setup

1. Install Python 3.10 or newer.
2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Create a Baidu OCR application and put the key file at `key/BaiduOCRKey.txt`:

```text
api_key:your_api_key
secret_key:your_secret_key
```

You can also set these environment variables:

```powershell
$env:BAIDU_OCR_API_KEY="your_api_key"
$env:BAIDU_OCR_SECRET_KEY="your_secret_key"
```

You can also put these values in a `.env` file by copying `.env.example`.

## Usage

Launch the Qt/QML desktop UI:

```powershell
python -m handwritten_diary_ocr.app
```

Process all images in a folder:

```powershell
python -m handwritten_diary_ocr "C:\path\to\diary_images" -o "C:\path\to\ocr_output"
```

Process the default test folder `testphoto` and write Markdown output to `ocr_output`:

```powershell
python -m handwritten_diary_ocr
```

Process nested folders:

```powershell
python -m handwritten_diary_ocr "C:\path\to\diary_images" -o "C:\path\to\ocr_output" --recursive
```

Create a plain text combined file instead of Markdown:

```powershell
python -m handwritten_diary_ocr "C:\path\to\diary_images" -o "C:\path\to\ocr_output" --combined-format txt
```

## Output

For each image, the tool writes:

- `texts/<image-name>.txt`: recognized diary text.
- `metadata/<image-name>.json`: OCR status, source path, and raw word results.

It also writes one combined document:

- `combined_diary.md` by default.
- `combined_diary.txt` when `--combined-format txt` is used.

## Notes

- Baidu OCR calls are rate-limited by your Baidu account plan. Use `--delay` if you need to slow down batch processing.
- Handwritten diary recognition quality depends heavily on lighting, focus, page angle, and handwriting style.
- This project stores OCR output locally and does not upload anything except the image data required for Baidu OCR recognition.
