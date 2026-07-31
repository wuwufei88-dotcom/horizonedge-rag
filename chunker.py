from dataclasses import dataclass, field
from typing import List, Dict, Any
from langchain_text_splitters import RecursiveCharacterTextSplitter

from document_loader import ParsedDocument


@dataclass
class TextChunk:
    text: str
    chunk_index: int
    source_file: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class DocumentChunker:
    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 50,
                 separators: List[str] | None = None):
        if separators is None:
            # Prioritize markdown structure to keep tables and sections intact
            separators = [
                "\n## ",    # H2 headers
                "\n### ",   # H3 headers
                "\n#### ",  # H4 headers
                "\n\n",     # paragraph breaks
                "\n",       # line breaks (last resort - may split tables)
                "。",       # Chinese period
                "！",       # Chinese exclamation
                "？",       # Chinese question mark
                "；",       # Chinese semicolon
                " ",        # space
                "",         # character level
            ]
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=separators,
            length_function=len,
        )

    def chunk_document(self, doc: ParsedDocument) -> List[TextChunk]:
        texts = self.splitter.split_text(doc.content)
        chunks = []
        for i, text in enumerate(texts):
            text = text.strip()
            if not text:
                continue
            chunks.append(TextChunk(
                text=text,
                chunk_index=i,
                source_file=doc.file_path,
                metadata={**doc.metadata, "original_chunk_count": len(texts)},
            ))
        return chunks

    def chunk_all(self, docs: List[ParsedDocument]) -> List[TextChunk]:
        all_chunks = []
        for doc in docs:
            chunks = self.chunk_document(doc)
            all_chunks.extend(chunks)
        print(f"分块完成: {len(all_chunks)} 个文本块 (来自 {len(docs)} 个文档)")
        return all_chunks
