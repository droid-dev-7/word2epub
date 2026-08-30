"""Word2EPUB: Convert and merge multiple Word (.docx) documents into an EPUB."""

__version__ = "1.0.0"
__author__ = "Word2EPUB Team"

from .merger import convert_and_merge, DocumentConversionResult
from .models import BookMetadata, DocxChapter, TocEntry

__all__ = [
    "convert_and_merge",
    "DocumentConversionResult",
    "BookMetadata",
    "DocxChapter",
    "TocEntry",
    "__version__",
]
