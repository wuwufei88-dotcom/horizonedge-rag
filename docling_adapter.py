"""
Docling-based document loader.
Docling converts all formats to Markdown → our markdown-aware chunker splits it.
Table structure preserved via Docling's native Markdown export.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any, Optional
import json

from docling.document_converter import DocumentConverter


@dataclass
class DoclingChunk:
    text: str
    chunk_index: int
    source_file: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class DoclingAdapter:
    """Convert docs to Markdown via Docling, chunk with markdown-aware splitter."""

    def __init__(self, knowledge_dir: str, tokenizer_name: str = "BAAI/bge-large-zh-v1.5",
                 max_tokens: int = 410):
        self.knowledge_dir = Path(knowledge_dir)
        self._converter = DocumentConverter()

    def discover_files(self) -> List[Path]:
        extensions = {".pdf", ".docx", ".pptx", ".html", ".htm", ".md", ".txt", ".json"}
        files = []
        for ext in extensions:
            files.extend(self.knowledge_dir.rglob(f"*{ext}"))
        return sorted([f for f in files if f.is_file()])

    def _convert_json(self, fp: Path) -> Path:
        with open(fp, "r", encoding="utf-8") as f:
            data = json.load(f)
        text = json.dumps(data, ensure_ascii=False, indent=2)
        temp_md = fp.with_suffix(".json.md")
        temp_md.write_text(f"# {fp.stem}\n\n```json\n{text}\n```", encoding="utf-8")
        return temp_md

    def load_and_chunk(self, file_paths: Optional[List[Path]] = None) -> List[DoclingChunk]:
        if file_paths is None:
            file_paths = self.discover_files()
        if not file_paths:
            return []

        # Use our markdown-aware chunker (preserves table rows)
        from chunker import DocumentChunker
        chunker = DocumentChunker(chunk_size=1024, chunk_overlap=80)

        print(f"Docling 正在转换 {len(file_paths)} 个文件...")
        all_chunks = []

        for fp in file_paths:
            try:
                ext = fp.suffix.lower()
                if ext == ".json":
                    conv_path = self._convert_json(fp)
                    result = self._converter.convert(str(conv_path))
                    conv_path.unlink(missing_ok=True)
                else:
                    result = self._converter.convert(str(fp))

                # Export as Markdown (preserves table structure)
                md_content = result.document.export_to_markdown()
                if not md_content or not md_content.strip():
                    continue

                # Chunk with markdown-aware splitter
                chunks = chunker.splitter.split_text(md_content)
                for i, text in enumerate(chunks):
                    text = text.strip()
                    if not text:
                        continue
                    all_chunks.append(DoclingChunk(
                        text=text,
                        chunk_index=len(all_chunks),
                        source_file=fp.name,
                        metadata={"format": ext},
                    ))

            except Exception as e:
                print(f"  [SKIP] {fp.name}: {e}")

        print(f"Docling 完成: {len(all_chunks)} 个文本块")
        return all_chunks

    def load_all(self) -> tuple[List[DoclingChunk], List[str]]:
        try:
            chunks = self.load_and_chunk()
            return chunks, []
        except Exception as e:
            return [], [f"Docling load error: {e}"]
