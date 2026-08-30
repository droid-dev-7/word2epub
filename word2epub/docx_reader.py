"""Module for reading .docx files, extracting titles, converting to HTML, and collecting images."""

import io
from pathlib import Path
from typing import List, Tuple, Optional
import docx
from lxml import html, etree
import mammoth

from .models import DocxChapter, EmbeddedImage, TocEntry
from .utils import clean_title


def extract_docx_title(file_path: Path) -> str:
    """
    Extracts the document title using a robust multi-tier fallback strategy:
    1. docx core properties (Metadata title)
    2. Explicit Title styled paragraph ('Title', 'Título')
    3. First Heading 1 paragraph ('Heading 1', 'Encabezado 1')
    4. First prominent non-empty paragraph (short length)
    5. Cleaned filename stem
    """
    try:
        doc = docx.Document(file_path)
    except Exception:
        # If python-docx fails to open, fallback to filename
        return clean_title(file_path.stem)

    # 1. Metadata Title
    try:
        if doc.core_properties and doc.core_properties.title:
            meta_title = clean_title(doc.core_properties.title)
            # Filter out common meaningless template strings
            if meta_title and not meta_title.lower().startswith("microsoft word"):
                return meta_title
    except Exception:
        pass

    # 2. Look for 'Title' or 'Título' style
    for p in doc.paragraphs:
        style_name = p.style.name.lower() if p.style and p.style.name else ""
        text = clean_title(p.text)
        if text and ('title' in style_name or 'título' in style_name or 'titulo' in style_name):
            return text

    # 3. Look for 'Heading 1' or 'Encabezado 1' style
    for p in doc.paragraphs:
        style_name = p.style.name.lower() if p.style and p.style.name else ""
        text = clean_title(p.text)
        if text and ('heading 1' in style_name or 'encabezado 1' in style_name or 'titulo 1' in style_name):
            return text

    # 4. First non-empty paragraph if reasonably short (< 150 chars)
    for p in doc.paragraphs:
        text = clean_title(p.text)
        if text:
            if len(text) <= 150:
                return text
            break

    # 5. Fallback: File stem
    return clean_title(file_path.stem)


def convert_docx_to_chapter(
    file_path: Path,
    chapter_index: int,
    custom_title: Optional[str] = None
) -> DocxChapter:
    """
    Converts a single .docx file into a DocxChapter object:
    - Extracts title
    - Converts document body to HTML with Mammoth
    - Extracts embedded images
    - Injects unique IDs to headings (H1-H3) and builds TOC entries
    """
    title = custom_title or extract_docx_title(file_path)
    if not title:
        title = f"Capítulo {chapter_index}"

    images: List[EmbeddedImage] = []
    image_counter = 0

    def image_converter(image) -> dict:
        nonlocal image_counter
        image_counter += 1
        content_type = image.content_type
        # Determine extension from content_type
        ext_map = {
            "image/jpeg": "jpg",
            "image/png": "png",
            "image/gif": "gif",
            "image/svg+xml": "svg",
            "image/webp": "webp",
        }
        ext = ext_map.get(content_type, "png")
        img_filename = f"ch{chapter_index:03d}_img_{image_counter:03d}.{ext}"
        epub_img_path = f"images/{img_filename}"

        with image.open() as image_bytes:
            data = image_bytes.read()

        images.append(
            EmbeddedImage(
                filename=img_filename,
                content_type=content_type,
                data=data,
                epub_path=epub_img_path,
            )
        )
        return {"src": epub_img_path}

    # Style mapping to ensure headings and blockquotes are preserved
    style_map = """
    p[style-name = 'Title'] => h1.title:fresh
    p[style-name = 'Título'] => h1.title:fresh
    p[style-name = 'Subtitle'] => p.subtitle:fresh
    p[style-name = 'Subtítulo'] => p.subtitle:fresh
    p[style-name = 'Heading 1'] => h1:fresh
    p[style-name = 'Encabezado 1'] => h1:fresh
    p[style-name = 'Heading 2'] => h2:fresh
    p[style-name = 'Encabezado 2'] => h2:fresh
    p[style-name = 'Heading 3'] => h3:fresh
    p[style-name = 'Encabezado 3'] => h3:fresh
    p[style-name = 'Heading 4'] => h4:fresh
    p[style-name = 'Encabezado 4'] => h4:fresh
    p[style-name = 'Quote'] => blockquote:fresh
    p[style-name = 'Cita'] => blockquote:fresh
    r[style-name = 'Strong'] => strong
    r[style-name = 'Emphasis'] => em
    """

    with open(file_path, "rb") as docx_file:
        result = mammoth.convert_to_html(
            docx_file,
            convert_image=mammoth.images.img_element(image_converter),
            style_map=style_map
        )
        raw_html = result.value

    # Process and sanitize HTML, inject IDs on headings, extract TOC sub-items
    processed_html, toc_entries = _process_chapter_html(
        raw_html=raw_html,
        chapter_index=chapter_index,
        chapter_title=title
    )

    return DocxChapter(
        index=chapter_index,
        title=title,
        original_path=file_path,
        html_content=processed_html,
        images=images,
        toc_entries=toc_entries,
    )


def _process_chapter_html(
    raw_html: str,
    chapter_index: int,
    chapter_title: str
) -> Tuple[str, List[TocEntry]]:
    """
    Parses HTML, injects IDs into headings for deep linking, creates TOC hierarchy,
    and returns valid XHTML snippet.
    """
    chapter_filename = f"chapter_{chapter_index:03d}.xhtml"
    root_toc = TocEntry(
        title=chapter_title,
        target_href=chapter_filename,
        level=1,
        children=[]
    )

    if not raw_html.strip():
        empty_html = f"<h1>{escape_xhtml(chapter_title)}</h1><p></p>"
        return empty_html, [root_toc]

    try:
        # Parse fragment
        fragment = html.fragment_fromstring(raw_html, create_parent="div")
    except Exception:
        # Fallback if fragment parse fails
        safe_body = f"<h1>{escape_xhtml(chapter_title)}</h1><div>{raw_html}</div>"
        return safe_body, [root_toc]

    # Find headings and assign IDs
    heading_counter = 0
    sub_toc_stack: List[TocEntry] = [root_toc]

    for element in fragment.iter():
        tag = element.tag.lower() if isinstance(element.tag, str) else ""
        if tag in ["h1", "h2", "h3", "h4"]:
            heading_counter += 1
            heading_text = clean_title(element.text_content())
            if not heading_text:
                continue

            elem_id = element.get("id")
            if not elem_id:
                elem_id = f"section_{chapter_index}_{heading_counter}"
                element.set("id", elem_id)

            level_num = int(tag[1])  # 1, 2, 3, 4
            target_href = f"{chapter_filename}#{elem_id}"

            # If it's the very first H1 and matches chapter title, don't duplicate
            if heading_counter == 1 and level_num == 1 and heading_text.lower() == chapter_title.lower():
                continue

            entry = TocEntry(
                title=heading_text,
                target_href=target_href,
                level=level_num + 1,  # Sub-levels under chapter root
                children=[]
            )

            # Insert into TOC hierarchy
            root_toc.children.append(entry)

    # Convert lxml tree back to clean XHTML string
    # We serialize the children of <div> wrapper
    body_parts = []
    for child in fragment:
        body_parts.append(etree.tostring(child, method="xml", encoding="utf-8").decode("utf-8"))

    final_html = "".join(body_parts) if body_parts else f"<h1>{escape_xhtml(chapter_title)}</h1>"
    return final_html, [root_toc]


def escape_xhtml(text: str) -> str:
    """Escapes text for safe XHTML output."""
    if not text:
        return ""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )
