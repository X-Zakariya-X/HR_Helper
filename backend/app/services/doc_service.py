from pathlib import Path
import re
import fitz  # PyMuPDF
from docx import Document as DocxDocument

from app.config import settings


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    return re.sub(r"[^A-Za-z0-9._-]", "_", base) or "document"


def save_uploaded_file(onboarding_id: str, filename: str, content: bytes) -> Path:
    safe_name = sanitize_filename(filename)
    target_dir = settings.upload_path / onboarding_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / safe_name
    target_path.write_bytes(content)
    return target_path


def extract_document_text(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    try:
        if suffix == ".pdf":
            text_parts = []
            with fitz.open(str(file_path)) as doc:
                for page in doc:
                    text_parts.append(page.get_text("text"))
            return "\n".join(text_parts).strip()
        if suffix == ".docx":
            doc = DocxDocument(str(file_path))
            return "\n".join(p.text for p in doc.paragraphs if p.text).strip()
        if suffix in {".txt", ".md", ".csv", ".json"}:
            return file_path.read_text(encoding="utf-8", errors="ignore").strip()
        if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
            return f"[Image file uploaded: {file_path.name}. Visual inspection by HR recommended.]"
        return file_path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception as exc:
        return f"[Text extraction error for {file_path.name}: {exc}]"
