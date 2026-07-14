import io
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from app.config import settings


@dataclass
class Chunk:
    document_id: str
    filename: str
    page_number: int
    chunk_index: int
    text: str


def extract_text(file_content: bytes) -> list[tuple[int, str]]:
    reader = PdfReader(io.BytesIO(file_content))
    pages = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        if text.strip():
            pages.append((i + 1, text))
    return pages


def chunk_pdf(
    file_content: bytes, document_id: str, filename: str
) -> list[Chunk]:
    pages = extract_text(file_content)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = []
    chunk_index = 0
    for page_number, text in pages:
        splits = splitter.split_text(text)
        for split in splits:
            chunks.append(
                Chunk(
                    document_id=document_id,
                    filename=filename,
                    page_number=page_number,
                    chunk_index=chunk_index,
                    text=split,
                )
            )
            chunk_index += 1
    return chunks
