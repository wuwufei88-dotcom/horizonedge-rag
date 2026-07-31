from dataclasses import dataclass, field
from typing import List, Optional
from pathlib import Path
import json


@dataclass
class ParsedDocument:
    file_path: str
    content: str
    metadata: dict = field(default_factory=dict)
    parse_errors: List[str] = field(default_factory=list)


class DocumentLoader:
    def __init__(self, knowledge_dir: str):
        self.knowledge_dir = Path(knowledge_dir)

    def discover_files(self) -> List[Path]:
        extensions = {".md", ".docx", ".pdf", ".txt", ".json"}
        files = []
        for ext in extensions:
            files.extend(self.knowledge_dir.rglob(f"*{ext}"))
        files = [f for f in files if f.is_file()]
        return sorted(files)

    def parse_file(self, file_path: Path) -> ParsedDocument:
        suffix = file_path.suffix.lower()
        rel_path = str(file_path.relative_to(self.knowledge_dir))

        if suffix == ".md":
            return self._parse_text(file_path, rel_path, "markdown")
        elif suffix == ".txt":
            return self._parse_text(file_path, rel_path, "text")
        elif suffix == ".json":
            return self._parse_json(file_path, rel_path)
        elif suffix == ".docx":
            return self._parse_docx(file_path, rel_path)
        elif suffix == ".pdf":
            return self._parse_pdf(file_path, rel_path)
        else:
            doc = ParsedDocument(file_path=rel_path, content="")
            doc.parse_errors.append(f"Unsupported format: {suffix}")
            return doc

    def _parse_text(self, file_path: Path, rel_path: str, fmt: str) -> ParsedDocument:
        content, encoding = self._read_file_with_fallback(file_path)
        meta = {"format": fmt, "size_bytes": file_path.stat().st_size}
        if encoding:
            meta["encoding"] = encoding
        return ParsedDocument(file_path=rel_path, content=content, metadata=meta)

    @staticmethod
    def _read_file_with_fallback(file_path: Path) -> tuple[str, str | None]:
        """Read a text file, trying UTF-8 first, then GBK."""
        for encoding in ("utf-8", "gbk"):
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    return f.read(), (encoding if encoding != "utf-8" else None)
            except UnicodeDecodeError:
                continue
        raise UnicodeDecodeError(f"Cannot decode {file_path} with utf-8 or gbk")

    def _parse_json(self, file_path: Path, rel_path: str) -> ParsedDocument:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            content = json.dumps(data, ensure_ascii=False, indent=2)
            return ParsedDocument(
                file_path=rel_path,
                content=content,
                metadata={"format": "json", "size_bytes": file_path.stat().st_size},
            )
        except Exception as e:
            doc = ParsedDocument(file_path=rel_path, content="")
            doc.parse_errors.append(f"JSON parse error: {e}")
            return doc

    def _parse_docx(self, file_path: Path, rel_path: str) -> ParsedDocument:
        try:
            from docx import Document
            doc = Document(str(file_path))
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            # Also extract tables
            for table in doc.tables:
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    paragraphs.append(" | ".join(cells))
            content = "\n".join(paragraphs)
            return ParsedDocument(
                file_path=rel_path,
                content=content,
                metadata={"format": "docx", "size_bytes": file_path.stat().st_size},
            )
        except Exception as e:
            doc = ParsedDocument(file_path=rel_path, content="")
            doc.parse_errors.append(f"DOCX parse error: {e}")
            return doc

    def _parse_pdf(self, file_path: Path, rel_path: str) -> ParsedDocument:
        try:
            import fitz  # pymupdf
            pdf = fitz.open(str(file_path))
            pages = []
            for page in pdf:
                text = page.get_text()
                if text.strip():
                    pages.append(text.strip())
            pdf.close()
            content = "\n\n".join(pages)
            if content.strip():
                return ParsedDocument(
                    file_path=rel_path,
                    content=content,
                    metadata={"format": "pdf", "method": "pymupdf", "size_bytes": file_path.stat().st_size},
                )
        except Exception as e:
            pass  # fall through to OCR attempt

        # Fallback to PaddleOCR for scanned PDFs
        try:
            from paddleocr import PaddleOCR
            ocr = PaddleOCR(lang="ch")
            result = ocr.ocr(str(file_path))
            lines = []
            if result and result[0]:
                for line_info in result[0]:
                    if line_info and len(line_info) >= 2:
                        lines.append(line_info[1][0])
            content = "\n".join(lines)
            return ParsedDocument(
                file_path=rel_path,
                content=content,
                metadata={"format": "pdf", "method": "paddleocr", "size_bytes": file_path.stat().st_size},
            )
        except Exception as e:
            doc = ParsedDocument(file_path=rel_path, content="")
            doc.parse_errors.append(f"PDF parse error (both pymupdf and PaddleOCR failed): {e}")
            return doc

    def load_all(self) -> tuple[List[ParsedDocument], List[str]]:
        files = self.discover_files()
        print(f"发现 {len(files)} 个文件待解析...")
        documents = []
        global_errors = []

        for fp in files:
            try:
                doc = self.parse_file(fp)
                if doc.content.strip():
                    documents.append(doc)
                else:
                    global_errors.append(f"Empty content: {fp}")
                if doc.parse_errors:
                    for err in doc.parse_errors:
                        global_errors.append(f"{fp}: {err}")
            except Exception as e:
                global_errors.append(f"Fatal parse error for {fp}: {e}")
                print(f"  [SKIP] {fp.name} — {e}")

        print(f"解析完成: {len(documents)} 个文档成功, {len(global_errors)} 个错误")
        return documents, global_errors
