import io
import logging
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from app.config import settings
from app.exceptions import PDFProcessingError

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    document_id: str
    filename: str
    page_number: int
    chunk_index: int
    text: str


def extract_text(file_content: bytes) -> list[tuple[int, str]]:
    try:
        reader = PdfReader(io.BytesIO(file_content))
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            if text.strip():
                pages.append((i + 1, text))
        logger.info("pdf_text_extracted pages=%d", len(pages))
        return pages
    except PDFProcessingError:
        raise
    except Exception as e:
        logger.error("pdf_text_extraction_failed error=%s", str(e), exc_info=True)
        raise PDFProcessingError(detail=f"Failed to extract text from PDF: {str(e)}") from e


def chunk_pdf(
    file_content: bytes, document_id: str, filename: str
) -> list[Chunk]:
    try:
        pages = extract_text(file_content)
        if not pages:
            logger.warning("pdf_no_text_found document_id=%s filename=%s", document_id, filename)
            return []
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
        logger.info("pdf_chunked document_id=%s filename=%s pages=%d chunks=%d", document_id, filename, len(pages), len(chunks))
        return chunks
    except PDFProcessingError:
        raise
    except Exception as e:
        logger.error("pdf_chunking_failed document_id=%s filename=%s error=%s", document_id, filename, str(e), exc_info=True)
        raise PDFProcessingError(detail=f"Failed to chunk PDF: {str(e)}") from e
