from __future__ import annotations

import hashlib
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from pypdf import PdfReader

PAGE_MARKER = re.compile(r"\[PÁGINA (\d+)\]\n")


def normalize_text(value: str) -> str:
    value = value.replace("\u00ad", "")
    value = re.sub(r"(?<=\w)-\n(?=\w)", "", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def extract_pdf(pdf_path: Path, output_path: Path) -> tuple[str, int]:
    reader = PdfReader(str(pdf_path))
    pages: list[str] = []
    for index, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        text = normalize_text(raw)
        if len(text) < 40:
            text = ocr_page(pdf_path, index) or text
        pages.append(f"[PÁGINA {index}]\n{text}")
    combined = "\n\n".join(pages)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(combined, encoding="utf-8")
    return combined, len(pages)


def ocr_page(pdf_path: Path, page_number: int) -> str:
    with tempfile.TemporaryDirectory(prefix="na-real-ocr-") as temporary:
        prefix = Path(temporary) / "page"
        try:
            subprocess.run(
                [
                    "pdftoppm",
                    "-f",
                    str(page_number),
                    "-singlefile",
                    "-r",
                    "180",
                    "-png",
                    str(pdf_path),
                    str(prefix),
                ],
                check=True,
                capture_output=True,
                timeout=60,
            )
            result = subprocess.run(
                ["tesseract", str(prefix.with_suffix(".png")), "stdout", "-l", "por"],
                check=True,
                capture_output=True,
                text=True,
                timeout=60,
            )
            return normalize_text(result.stdout)
        except (FileNotFoundError, subprocess.SubprocessError):
            return ""


def page_texts(combined: str) -> dict[int, str]:
    matches = list(PAGE_MARKER.finditer(combined))
    result: dict[int, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(combined)
        result[int(match.group(1))] = normalize_text(combined[match.end() : end])
    return result


def citation_is_valid(excerpt: str, start: int, end: int, pages: dict[int, str]) -> bool:
    haystack = normalize_for_citation(
        " ".join(pages.get(page, "") for page in range(start, end + 1))
    )
    needle = normalize_for_citation(excerpt)
    return len(needle) >= 15 and needle.casefold() in haystack.casefold()


def normalize_for_citation(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", normalize_text(value)).casefold()
    return re.sub(r"\s+", " ", re.sub(r"[^\w]+", " ", normalized)).strip()


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
