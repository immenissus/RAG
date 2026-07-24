class AppError(Exception):
    """Base application error with user-friendly message and status code."""

    def __init__(self, message: str, status_code: int = 500, detail: str | None = None):
        self.message = message
        self.status_code = status_code
        self.detail = detail
        super().__init__(self.message)


class LLMError(AppError):
    def __init__(self, message: str = "LLM service error", detail: str | None = None):
        super().__init__(message=message, status_code=502, detail=detail)


class EmbeddingError(AppError):
    def __init__(self, message: str = "Embedding service error", detail: str | None = None):
        super().__init__(message=message, status_code=502, detail=detail)


class VectorStoreError(AppError):
    def __init__(self, message: str = "Vector database error", detail: str | None = None):
        super().__init__(message=message, status_code=502, detail=detail)


class PDFProcessingError(AppError):
    def __init__(self, message: str = "PDF processing error", detail: str | None = None):
        super().__init__(message=message, status_code=422, detail=detail)


class StorageError(AppError):
    def __init__(self, message: str = "Storage error", detail: str | None = None):
        super().__init__(message=message, status_code=502, detail=detail)


class DocumentNotFoundError(AppError):
    def __init__(self, detail: str = "Document not found"):
        super().__init__(message=detail, status_code=404, detail=detail)


class DocumentAccessDeniedError(AppError):
    def __init__(self, detail: str = "Not authorized to access this document"):
        super().__init__(message=detail, status_code=403, detail=detail)
