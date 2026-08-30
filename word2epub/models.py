"""Data models for Word2EPUB conversion and metadata management."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Dict
import uuid


@dataclass
class TocEntry:
    """Represents an entry in the Table of Contents (TOC)."""
    title: str
    target_href: str
    level: int = 1
    children: List['TocEntry'] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "title": self.title,
            "target_href": self.target_href,
            "level": self.level,
            "children": [c.to_dict() for c in self.children]
        }


@dataclass
class EmbeddedImage:
    """Represents an image extracted from a docx file."""
    filename: str
    content_type: str
    data: bytes
    epub_path: str  # e.g., 'images/chapter_01_img_001.png'


@dataclass
class DocxChapter:
    """Represents a converted Word document chapter."""
    index: int
    title: str
    original_path: Path
    html_content: str
    images: List[EmbeddedImage] = field(default_factory=list)
    toc_entries: List[TocEntry] = field(default_factory=list)

    @property
    def filename(self) -> str:
        return f"chapter_{self.index:03d}.xhtml"


@dataclass
class BookMetadata:
    """Metadata for the EPUB publication."""
    title: str = "Documento Unificado"
    author: str = "Autor Desconocido"
    language: str = "es"
    identifier: str = field(default_factory=lambda: f"urn:uuid:{uuid.uuid4()}")
    description: Optional[str] = None
    cover_image_path: Optional[Path] = None
    include_visual_toc: bool = True
    nested_toc: bool = True


@dataclass
class DocumentConversionResult:
    """Summary result returned after a conversion/merge operation."""
    success: bool
    output_path: Path
    chapters: List[DocxChapter]
    total_images: int
    error_message: Optional[str] = None

    @property
    def chapter_count(self) -> int:
        return len(self.chapters)
