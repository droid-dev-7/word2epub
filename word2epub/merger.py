"""High-level orchestration for converting and merging Word documents into an EPUB."""

from pathlib import Path
from typing import List, Optional, Union, Dict
import logging

from .docx_reader import convert_docx_to_chapter, extract_docx_title
from .epub_builder import EpubBuilder
from .models import BookMetadata, DocxChapter, DocumentConversionResult
from .utils import resolve_input_files, sanitize_filename

logger = logging.getLogger("word2epub")


def convert_and_merge(
    inputs: List[Union[str, Path]],
    output_path: Optional[Union[str, Path]] = None,
    metadata: Optional[BookMetadata] = None,
    sort_mode: str = "natural",
    recursive: bool = False,
    custom_titles: Optional[Dict[str, str]] = None,
) -> DocumentConversionResult:
    """
    Main programmatic API to convert one or multiple Word documents into a single EPUB.

    :param inputs: List of file paths, directories, or glob patterns.
    :param output_path: Destination path for the .epub file (optional, auto-generated if None).
    :param metadata: BookMetadata object containing title, author, language, etc.
    :param sort_mode: Sorting mode for multiple files ('natural', 'alpha', 'modified', 'none').
    :param recursive: Whether to search directories recursively for .docx files.
    :param custom_titles: Optional dictionary mapping filename or path to explicit chapter title.
    :return: DocumentConversionResult with status, output path, and conversion stats.
    """
    if metadata is None:
        metadata = BookMetadata()

    if custom_titles is None:
        custom_titles = {}

    # 1. Resolve all input files
    docx_files = resolve_input_files(inputs, recursive=recursive, sort_mode=sort_mode)

    if not docx_files:
        error_msg = f"No se encontraron archivos .docx válidos en los orígenes especificados: {inputs}"
        logger.error(error_msg)
        return DocumentConversionResult(
            success=False,
            output_path=Path(output_path) if output_path else Path("output.epub"),
            chapters=[],
            total_images=0,
            error_message=error_msg,
        )

    # 2. Determine default output path if not specified
    if output_path is None:
        if len(docx_files) == 1:
            out_name = f"{docx_files[0].stem}.epub"
            output_file = docx_files[0].parent / out_name
        else:
            if metadata.title and metadata.title != "Documento Unificado":
                out_name = f"{sanitize_filename(metadata.title)}.epub"
            else:
                out_name = f"{docx_files[0].stem}_compilacion.epub"
            output_file = docx_files[0].parent / out_name
    else:
        output_file = Path(output_path).resolve()
        if output_file.suffix.lower() != ".epub":
            output_file = output_file.with_suffix(".epub")

    logger.info(f"Procesando {len(docx_files)} archivo(s) Word...")

    # 3. Process each document into a chapter
    builder = EpubBuilder(metadata)
    if metadata.cover_image_path:
        builder.set_cover(Path(metadata.cover_image_path))

    chapters: List[DocxChapter] = []
    for idx, docx_path in enumerate(docx_files, start=1):
        # Check custom title overrides
        custom_title = custom_titles.get(str(docx_path)) or custom_titles.get(docx_path.name)
        logger.info(f"[{idx}/{len(docx_files)}] Convirtiendo: {docx_path.name}")
        
        chapter = convert_docx_to_chapter(
            file_path=docx_path,
            chapter_index=idx,
            custom_title=custom_title
        )
        chapters.append(chapter)
        builder.add_chapter(chapter)

    # 4. If only 1 chapter and metadata title is default, adopt the chapter title
    if len(chapters) == 1 and metadata.title == "Documento Unificado":
        metadata.title = chapters[0].title

    # 5. Build EPUB package
    logger.info(f"Generando archivo EPUB en: {output_file}")
    try:
        builder.write(output_file)
    except Exception as e:
        error_msg = f"Error al generar el archivo EPUB: {e}"
        logger.exception(error_msg)
        return DocumentConversionResult(
            success=False,
            output_path=output_file,
            chapters=chapters,
            total_images=len(builder.all_images),
            error_message=error_msg,
        )

    logger.info(f"¡EPUB generado con éxito! ({output_file.stat().st_size / 1024:.1f} KB)")
    return DocumentConversionResult(
        success=True,
        output_path=output_file,
        chapters=chapters,
        total_images=len(builder.all_images),
    )
