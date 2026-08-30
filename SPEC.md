# Technical Specification: Word2EPUB Engine & Architecture (LLM-Optimized Spec)

> **Spec Version**: 1.0.0  
> **Target Audience**: Large Language Models (LLMs), AI Agents, and Software Engineers.  
> **Purpose**: Deterministic specification of the `word2epub` library and CLI tool for converting and merging Microsoft Word (`.docx`) documents into EPUB (EPUB 3 / EPUB 2) publications.

---

## 1. System Overview & Core Invariants

`word2epub` is a deterministic document processing pipeline that consumes one or more Microsoft Word (`.docx`) files, extracts document metadata, styles, structural hierarchy, and embedded media, and synthesizes a standards-compliant EPUB 3 archive with backward-compatible EPUB 2 navigation.

```
+-----------------------------------------------------------------------------------+
|                               WORD2EPUB PIPELINE                                  |
|                                                                                   |
|  [ *.docx Files ]                                                                 |
|         │                                                                         |
|         ▼                                                                         |
|  ┌──────────────┐      ┌─────────────────┐      ┌──────────────────────────────┐  |
|  │ Path & Glob  │ ───► │  Multi-tier     │ ───► │  Mammoth Semantic HTML &     │  |
|  │ Resolver     │      │ Title Extractor │      │ Media Extraction Engine      │  |
|  └──────────────┘      └─────────────────┘      └──────────────┬───────────────┘  |
|                                                                │                  |
|                                                                ▼                  |
|  ┌──────────────┐      ┌─────────────────┐      ┌──────────────────────────────┐  |
|  │ [ .epub ]    │ ◄─── │ EPUB3 / EPUB2   │ ◄─── │ Hierarchical TOC Builder     │  |
|  │ Archive Out  │      │ OCF Packager    │      │ & XHTML Sanitizer            │  |
|  └──────────────┘      └─────────────────┘      └──────────────────────────────┘  |
+-----------------------------------------------------------------------------------+
```

### 1.1 Invariants
1. **EPUB Conformance**: Output archives MUST adhere strictly to the IDPF Open Container Format (OCF) 3.0 / 3.2.
2. **Byte-0 Mimetype**: The `mimetype` file MUST be uncompressed (`ZIP_STORED`) as the very first entry in the ZIP archive.
3. **Deterministic Sorting**: File sequences MUST be sorted via Natural Sort Order (`natural_sort_key`) by default, ensuring `ch2.docx` precedes `ch10.docx`.
4. **Idempotence**: Running conversion on the same set of `.docx` documents with identical metadata MUST produce byte-consistent structural XML and deterministic TOC IDs.
5. **Lossless Text & Asset Extraction**: All embedded images, tables, lists, and formatted text (bold, italic, code, quotes) MUST be preserved.

---

## 2. Data Models & Type Definitions

```python
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Dict

@dataclass
class TocEntry:
    title: str
    target_href: str           # E.g., 'chapter_001.xhtml' or 'chapter_001.xhtml#section_1_2'
    level: int = 1             # 1 = Chapter root, 2 = H1/H2 sub-heading, 3 = H3 sub-heading
    children: List['TocEntry'] = field(default_factory=list)

@dataclass
class EmbeddedImage:
    filename: str              # E.g., 'ch001_img_001.png'
    content_type: str          # E.g., 'image/png', 'image/jpeg'
    data: bytes                # Raw binary content
    epub_path: str             # Relative path inside OEBPS (e.g. 'images/ch001_img_001.png')

@dataclass
class DocxChapter:
    index: int                 # 1-based sequential chapter number
    title: str                 # Extracted or overridden chapter title
    original_path: Path        # Source file path on disk
    html_content: str          # Validated XHTML fragment
    images: List[EmbeddedImage] = field(default_factory=list)
    toc_entries: List[TocEntry] = field(default_factory=list)

    @property
    def filename(self) -> str:
        return f"chapter_{self.index:03d}.xhtml"

@dataclass
class BookMetadata:
    title: str = "Documento Unificado"
    author: str = "Autor Desconocido"
    language: str = "es"
    identifier: str = ""       # UUID or custom URN
    description: Optional[str] = None
    cover_image_path: Optional[Path] = None
    include_visual_toc: bool = True
    nested_toc: bool = True
```

---

## 3. Extraction Algorithms & Decision Trees

### 3.1 Chapter Title Extraction Protocol
When processing a `.docx` file, the engine resolves the chapter title using the following strict priority cascade:

```
[ START: Extract Chapter Title ]
               │
               ▼
   [ Explicit custom_title provided? ] ──YES──► [ Return custom_title ]
               │ NO
               ▼
   [ docx.core_properties.title exists & != empty/generic? ] ──YES──► [ Return meta_title ]
               │ NO
               ▼
   [ Paragraph with style 'Title' / 'Título'? ] ──YES──► [ Return style_text ]
               │ NO
               ▼
   [ Paragraph with style 'Heading 1' / 'Encabezado 1'? ] ──YES──► [ Return heading_text ]
               │ NO
               ▼
   [ First non-empty paragraph length <= 150 chars? ] ──YES──► [ Return paragraph_text ]
               │ NO
               ▼
   [ Return cleaned file stem (e.g. '01_capitulo' -> '01 capitulo') ]
```

### 3.2 HTML Conversion & TOC Deep Linking
1. Body content is converted via Mammoth with a custom style map mapping Word heading/quote styles to semantic HTML5 tags (`<h1>`, `<h2>`, `<h3>`, `<blockquote>`, `<strong>`, `<em>`).
2. Converted HTML is parsed as an XML/HTML fragment with `lxml`.
3. For every heading tag (`<h1>`, `<h2>`, `<h3>`, `<h4>`):
   - An ID attribute is generated if absent: `id="section_{chapter_idx}_{counter}"`.
   - A `TocEntry` node is constructed and inserted into `DocxChapter.toc_entries[0].children`.
   - If the first `<h1>` matches the chapter title, it is linked directly to `chapter_{index:03d}.xhtml` without creating duplicate TOC entries.

### 3.3 Image Extraction & Relative Path Translation
1. Each image in the `.docx` package is intercepted during Mammoth conversion.
2. The image MIME type is detected (`image/png`, `image/jpeg`, `image/gif`, `image/webp`, `image/svg+xml`).
3. Binary data is stored in memory (`EmbeddedImage`).
4. The image `src` in HTML is rewritten to relative path `images/ch{chapter_idx:03d}_img_{img_idx:03d}.{ext}`.
5. All images are packaged under `OEBPS/images/` and registered in `OEBPS/content.opf`.

---

## 4. EPUB Structure & Standards Compliance

The produced `.epub` file is a ZIP container with the following internal layout:

```
publication.epub
├── mimetype                     [Uncompressed, application/epub+zip, offset 0]
├── META-INF/
│   └── container.xml            [Points to OEBPS/content.opf]
└── OEBPS/
    ├── content.opf              [Package Document: metadata, manifest, spine]
    ├── nav.xhtml                [EPUB 3 Navigation Document]
    ├── toc.ncx                  [EPUB 2 NCX Navigation Map for backwards compatibility]
    ├── styles.css               [Typography stylesheet]
    ├── cover.xhtml              [Optional: full-bleed cover page]
    ├── toc.xhtml                [Optional: in-book visual Table of Contents]
    ├── chapter_001.xhtml        [Converted Word Document 1]
    ├── chapter_002.xhtml        [Converted Word Document 2]
    └── images/
        ├── cover.jpg            [Optional cover image]
        ├── ch001_img_001.png    [Extracted document assets]
        └── ...
```

---

## 5. CLI Interface Specification

### 5.1 Syntax
```bash
word2epub [INPUTS ...] [OPTIONS]
```

### 5.2 Parameters Reference

| Option | Flag | Type | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `inputs` | Positional | `list[str]` | *Required* | File paths, directory paths, or glob expressions (`*.docx`). |
| `--output` | `-o` | `str` | `None` (auto) | Output path for the `.epub` file. |
| `--title` | `-t` | `str` | `"Documento Unificado"` | Book title metadata. Defaults to single doc title if 1 file. |
| `--author` | `-a` | `str` | `"Autor Desconocido"` | Author name metadata. |
| `--lang` | `-l`, `--language` | `str` | `"es"` | BCP 47 language code. |
| `--cover` | `-c` | `str` | `None` | Path to cover image file (.jpg, .png). |
| `--desc` | `--description` | `str` | `None` | Book synopsis or description. |
| `--sort` | `-s` | `enum` | `"natural"` | Sorting rule: `natural`, `alpha`, `modified`, `none`. |
| `--recursive` | `-r` | `flag` | `False` | Search `.docx` files recursively inside folders. |
| `--no-visual-toc` | | `flag` | `False` | Exclude visual HTML TOC page from reading spine. |
| `--flat-toc` | | `flag` | `False` | Disables sub-heading nesting in TOC (chapter-level only). |
| `--verbose` | `-v` | `flag` | `False` | Enables debug logging. |
| `--quiet` | `-q` | `flag` | `False` | Suppresses console output except fatal errors. |
| `--version` | | `flag` | | Displays application version. |

---

## 6. Guidance for LLM Agents Modifying or Extending This Project

When prompting an LLM to extend `word2epub`:
1. **Extending File Formats** (e.g. Markdown or PDF support):
   - Create a reader implementing the interface `convert_<format>_to_chapter(path, index) -> DocxChapter`.
   - Maintain the `DocxChapter` and `TocEntry` contracts.
2. **Custom CSS & Themes**:
   - Modify `DEFAULT_CSS` in `word2epub/epub_builder.py` or add a `--css` CLI flag to override the default stylesheet.
3. **EPUB Validation**:
   - Run `python -m unittest discover -s tests` to verify zero regressions.
   - Run standard EPUB checkers (e.g., EpubCheck) against generated `.epub` files.
