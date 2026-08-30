"""Command Line Interface for Word2EPUB."""

import argparse
import logging
from pathlib import Path
import sys
from typing import List, Optional

from . import __version__
from .merger import convert_and_merge
from .models import BookMetadata


def setup_logger(verbose: bool, quiet: bool):
    """Configures console logging levels and format."""
    # Ensure UTF-8 output on Windows consoles
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if sys.stderr and hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass
    level = logging.WARNING if quiet else (logging.DEBUG if verbose else logging.INFO)
    fmt = "%(message)s" if not verbose else "[%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(level=level, format=fmt)



def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="word2epub",
        description="Convierte y une uno o varios documentos Word (.docx) en un libro EPUB con índice automático basado en títulos.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  # Convertir un solo documento Word:
  word2epub capitulo1.docx -o capitulo1.epub

  # Unir varios documentos indicando título y autor:
  word2epub cap1.docx cap2.docx cap3.docx -o mi_libro.epub -t "Mi Gran Libro" -a "Juan Pérez"

  # Convertir todos los archivos Word de una carpeta:
  word2epub ./mis_capitulos/ -o libro_completo.epub --sort natural

  # Incluir portada e imagen:
  word2epub *.docx -o novela.epub -t "Novela" -c portada.jpg --lang es
        """
    )

    parser.add_argument(
        "inputs",
        nargs="*",
        help="Rutas a los archivos .docx, carpetas o patrones con comodín (ej: *.docx, cap_*.docx)."
    )

    parser.add_argument(
        "--gui",
        action="store_true",
        dest="gui",
        help="Abrir la interfaz gráfica de usuario (GUI)."
    )

    parser.add_argument(
        "-o", "--output",
        dest="output",
        help="Ruta del archivo .epub de salida (por defecto se genera automáticamente)."
    )

    parser.add_argument(
        "-t", "--title",
        dest="title",
        default="Documento Unificado",
        help="Título global del libro EPUB (si se omite y es un solo docx, toma el título del documento)."
    )

    parser.add_argument(
        "-a", "--author",
        dest="author",
        default="Autor Desconocido",
        help="Nombre del autor o autores del libro (por defecto: 'Autor Desconocido')."
    )

    parser.add_argument(
        "-l", "--lang", "--language",
        dest="language",
        default="es",
        help="Código de idioma del libro (ej: 'es', 'en', 'fr', por defecto: 'es')."
    )

    parser.add_argument(
        "-c", "--cover",
        dest="cover",
        help="Ruta a una imagen de portada (JPEG o PNG)."
    )

    parser.add_argument(
        "--desc", "--description",
        dest="description",
        help="Descripción o sinopsis del libro."
    )

    parser.add_argument(
        "-s", "--sort",
        dest="sort_mode",
        choices=["natural", "alpha", "modified", "none"],
        default="natural",
        help="Criterio de ordenación al unir múltiples archivos ('natural', 'alpha', 'modified', 'none'). Por defecto: 'natural'."
    )

    parser.add_argument(
        "-r", "--recursive",
        action="store_true",
        dest="recursive",
        help="Buscar archivos .docx recursivamente en subcarpetas."
    )

    parser.add_argument(
        "--no-visual-toc",
        action="store_true",
        dest="no_visual_toc",
        help="No incluir la página visual de índice al principio del libro (mantiene la navegación estándar de EPUB)."
    )

    parser.add_argument(
        "--flat-toc",
        action="store_true",
        dest="flat_toc",
        help="Generar índice plano (solo capítulos a nivel de archivo) sin anidar subtítulos internos."
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Mostrar mensajes detallados de depuración durante la conversión."
    )

    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Modo silencioso (solo muestra errores graves)."
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}"
    )

    return parser.parse_args(args)


def main(args: Optional[List[str]] = None) -> int:
    # If no arguments provided in CLI invocation, or --gui flag is passed, launch GUI
    raw_args = sys.argv[1:] if args is None else args
    if not raw_args or "--gui" in raw_args:
        try:
            from .gui import launch_gui
            launch_gui()
            return 0
        except Exception as e:
            sys.stderr.write(f"Error al abrir la interfaz gráfica: {e}\n")
            return 1

    parsed = parse_args(args)
    setup_logger(verbose=parsed.verbose, quiet=parsed.quiet)

    if not parsed.inputs:
        sys.stderr.write("Error: Debes especificar al menos un archivo .docx o carpeta para convertir, o usar --gui.\n")
        return 1

    metadata = BookMetadata(
        title=parsed.title,
        author=parsed.author,
        language=parsed.language,
        description=parsed.description,
        cover_image_path=Path(parsed.cover) if parsed.cover else None,
        include_visual_toc=not parsed.no_visual_toc,
        nested_toc=not parsed.flat_toc,
    )

    result = convert_and_merge(
        inputs=parsed.inputs,
        output_path=parsed.output,
        metadata=metadata,
        sort_mode=parsed.sort_mode,
        recursive=parsed.recursive,
    )

    if not result.success:
        sys.stderr.write(f"\n[ERROR] Falló la conversión: {result.error_message}\n")
        return 1

    if not parsed.quiet:
        print("\n========================================================")
        print("  CONVERSIÓN COMPLETADA CON ÉXITO")
        print("========================================================")
        print(f" Archivo EPUB generado : {result.output_path}")
        print(f" Capítulos convertidos  : {result.chapter_count}")
        print(f" Imágenes incrustadas   : {result.total_images}")
        print("\n Índice generado:")
        for idx, ch in enumerate(result.chapters, 1):
            print(f"   {idx}. {ch.title}")
            if metadata.nested_toc and ch.toc_entries and ch.toc_entries[0].children:
                for sub in ch.toc_entries[0].children:
                    print(f"      - {sub.title}")
        print("========================================================\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())

