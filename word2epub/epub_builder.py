"""Standards-compliant EPUB 3 and EPUB 2 generator and packager."""

from datetime import datetime, timezone
import io
import mimetypes
from pathlib import Path
from typing import List, Optional
import zipfile

from .models import BookMetadata, DocxChapter, EmbeddedImage, TocEntry
from .utils import escape_xml


DEFAULT_CSS = """/* Modern, elegant e-reader typography */
@charset "utf-8";

html {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    font-size: 1.05em;
    line-height: 1.65;
    color: #1a1a1a;
    background-color: #ffffff;
}

body {
    margin: 5% 8%;
    padding: 0;
    text-align: justify;
    text-justify: inter-word;
    hyphens: auto;
}

h1, h2, h3, h4, h5, h6 {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Georgia, serif;
    font-weight: 700;
    line-height: 1.25;
    color: #111827;
    margin-top: 1.8em;
    margin-bottom: 0.6em;
    page-break-after: avoid;
    break-after: avoid;
}

h1 {
    font-size: 2.0em;
    border-bottom: 2px solid #e5e7eb;
    padding-bottom: 0.3em;
    margin-top: 0.8em;
}

h2 {
    font-size: 1.5em;
    margin-top: 1.4em;
}

h3 {
    font-size: 1.25em;
}

h4 {
    font-size: 1.1em;
}

p {
    margin-top: 0;
    margin-bottom: 1.0em;
    text-indent: 0;
}

blockquote {
    margin: 1.5em 0;
    padding: 0.8em 1.2em;
    border-left: 4px solid #3b82f6;
    background-color: #f8fafc;
    color: #475569;
    font-style: italic;
}

ul, ol {
    margin: 1em 0;
    padding-left: 2em;
}

li {
    margin-bottom: 0.4em;
}

table {
    border-collapse: collapse;
    width: 100%;
    margin: 1.5em 0;
    font-size: 0.95em;
}

th, td {
    border: 1px solid #cbd5e1;
    padding: 0.6em 0.8em;
    text-align: left;
}

th {
    background-color: #f1f5f9;
    font-weight: 600;
}

img {
    max-width: 100%;
    height: auto;
    display: block;
    margin: 1.5em auto;
    border-radius: 4px;
}

code, pre {
    font-family: Consolas, Monaco, "Courier New", monospace;
    font-size: 0.9em;
    background-color: #f3f4f6;
    border-radius: 3px;
    padding: 0.2em 0.4em;
}

pre {
    padding: 1em;
    overflow-x: auto;
    white-space: pre-wrap;
    word-break: break-all;
}

.toc-list {
    list-style-type: none;
    padding-left: 0;
}

.toc-list li {
    margin: 0.8em 0;
}

.toc-list a {
    text-decoration: none;
    color: #2563eb;
    font-weight: 500;
}

.toc-list a:hover {
    text-decoration: underline;
}

.toc-sublist {
    list-style-type: none;
    padding-left: 1.5em;
    margin-top: 0.3em;
}

.cover-container {
    text-align: center;
    padding: 0;
    margin: 0;
    height: 100vh;
}

.cover-image {
    max-height: 95vh;
    max-width: 95vw;
    object-fit: contain;
    margin: 0 auto;
}
"""


class EpubBuilder:
    """Builds an EPUB 3 / EPUB 2 standard archive."""

    def __init__(self, metadata: BookMetadata):
        self.metadata = metadata
        self.chapters: List[DocxChapter] = []
        self.all_images: List[EmbeddedImage] = []
        self.cover_image: Optional[EmbeddedImage] = None

    def add_chapter(self, chapter: DocxChapter):
        self.chapters.append(chapter)
        for img in chapter.images:
            self.all_images.append(img)

    def set_cover(self, cover_path: Path):
        if cover_path and cover_path.is_file():
            mime, _ = mimetypes.guess_type(str(cover_path))
            if not mime:
                mime = "image/jpeg"
            ext = cover_path.suffix.lstrip(".") or "jpg"
            data = cover_path.read_bytes()
            self.cover_image = EmbeddedImage(
                filename=f"cover.{ext}",
                content_type=mime,
                data=data,
                epub_path=f"images/cover.{ext}"
            )

    def write(self, output_path: Path):
        """Generates the .epub zip archive."""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(output_path, "w") as zf:
            # 1. mimetype MUST be uncompressed (ZIP_STORED) and the first file
            zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)

            # 2. META-INF/container.xml
            zf.writestr(
                "META-INF/container.xml",
                self._generate_container_xml(),
                compress_type=zipfile.ZIP_DEFLATED
            )

            # 3. CSS stylesheet
            zf.writestr(
                "OEBPS/styles.css",
                DEFAULT_CSS,
                compress_type=zipfile.ZIP_DEFLATED
            )

            # 4. Cover page (if provided)
            if self.cover_image:
                zf.writestr(
                    f"OEBPS/{self.cover_image.epub_path}",
                    self.cover_image.data,
                    compress_type=zipfile.ZIP_DEFLATED
                )
                zf.writestr(
                    "OEBPS/cover.xhtml",
                    self._generate_cover_xhtml(),
                    compress_type=zipfile.ZIP_DEFLATED
                )

            # 5. Images from chapters
            for img in self.all_images:
                zf.writestr(
                    f"OEBPS/{img.epub_path}",
                    img.data,
                    compress_type=zipfile.ZIP_DEFLATED
                )

            # 6. Chapters XHTML
            for ch in self.chapters:
                zf.writestr(
                    f"OEBPS/{ch.filename}",
                    self._generate_chapter_xhtml(ch),
                    compress_type=zipfile.ZIP_DEFLATED
                )

            # 7. Visual TOC page (if enabled)
            if self.metadata.include_visual_toc:
                zf.writestr(
                    "OEBPS/toc.xhtml",
                    self._generate_visual_toc_xhtml(),
                    compress_type=zipfile.ZIP_DEFLATED
                )

            # 8. EPUB 3 Navigation Document (nav.xhtml)
            zf.writestr(
                "OEBPS/nav.xhtml",
                self._generate_nav_xhtml(),
                compress_type=zipfile.ZIP_DEFLATED
            )

            # 9. EPUB 2 NCX (toc.ncx)
            zf.writestr(
                "OEBPS/toc.ncx",
                self._generate_toc_ncx(),
                compress_type=zipfile.ZIP_DEFLATED
            )

            # 10. OPF Package file (content.opf)
            zf.writestr(
                "OEBPS/content.opf",
                self._generate_content_opf(),
                compress_type=zipfile.ZIP_DEFLATED
            )

    def _generate_container_xml(self) -> str:
        return """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>"""

    def _generate_cover_xhtml(self) -> str:
        img_src = self.cover_image.epub_path if self.cover_image else "images/cover.jpg"
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{self.metadata.language}">
<head>
  <meta charset="utf-8"/>
  <title>Portada</title>
  <link rel="stylesheet" type="text/css" href="styles.css"/>
</head>
<body class="cover-container">
  <img class="cover-image" src="{img_src}" alt="Portada"/>
</body>
</html>"""

    def _generate_chapter_xhtml(self, ch: DocxChapter) -> str:
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{self.metadata.language}">
<head>
  <meta charset="utf-8"/>
  <title>{escape_xml(ch.title)}</title>
  <link rel="stylesheet" type="text/css" href="styles.css"/>
</head>
<body>
{ch.html_content}
</body>
</html>"""

    def _generate_visual_toc_xhtml(self) -> str:
        """Generates an HTML Table of Contents page readable inside the book."""
        items_html = []
        for ch in self.chapters:
            items_html.append(f'    <li><a href="{ch.filename}">{escape_xml(ch.title)}</a>')
            if self.metadata.nested_toc and ch.toc_entries and ch.toc_entries[0].children:
                sub_items = []
                for sub in ch.toc_entries[0].children:
                    sub_items.append(f'        <li><a href="{sub.target_href}">{escape_xml(sub.title)}</a></li>')
                items_html.append('      <ul class="toc-sublist">\n' + "\n".join(sub_items) + '\n      </ul>')
            items_html.append('    </li>')

        toc_content = "\n".join(items_html)
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{self.metadata.language}">
<head>
  <meta charset="utf-8"/>
  <title>Índice</title>
  <link rel="stylesheet" type="text/css" href="styles.css"/>
</head>
<body>
  <h1>Índice</h1>
  <ul class="toc-list">
{toc_content}
  </ul>
</body>
</html>"""

    def _generate_nav_xhtml(self) -> str:
        """Generates EPUB 3 Navigation Document (nav.xhtml)."""
        nav_items = []
        for ch in self.chapters:
            nav_items.append(f'        <li><a href="{ch.filename}">{escape_xml(ch.title)}</a>')
            if self.metadata.nested_toc and ch.toc_entries and ch.toc_entries[0].children:
                sub_nav = []
                for sub in ch.toc_entries[0].children:
                    sub_nav.append(f'            <li><a href="{sub.target_href}">{escape_xml(sub.title)}</a></li>')
                nav_items.append('          <ol>\n' + "\n".join(sub_nav) + '\n          </ol>')
            nav_items.append('        </li>')

        nav_content = "\n".join(nav_items)
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{self.metadata.language}">
<head>
  <meta charset="utf-8"/>
  <title>Índice de Contenido</title>
  <link rel="stylesheet" type="text/css" href="styles.css"/>
</head>
<body>
  <nav epub:type="toc" id="toc">
    <h1>Índice de Contenido</h1>
    <ol>
{nav_content}
    </ol>
  </nav>
</body>
</html>"""

    def _generate_toc_ncx(self) -> str:
        """Generates EPUB 2 NCX file (toc.ncx) for legacy e-readers."""
        play_order = 1
        nav_points = []

        if self.cover_image:
            nav_points.append(f"""    <navPoint id="navPoint-{play_order}" playOrder="{play_order}">
      <navLabel><text>Portada</text></navLabel>
      <content src="cover.xhtml"/>
    </navPoint>""")
            play_order += 1

        if self.metadata.include_visual_toc:
            nav_points.append(f"""    <navPoint id="navPoint-{play_order}" playOrder="{play_order}">
      <navLabel><text>Índice</text></navLabel>
      <content src="toc.xhtml"/>
    </navPoint>""")
            play_order += 1

        for ch in self.chapters:
            ch_point_id = play_order
            play_order += 1

            sub_points = []
            if self.metadata.nested_toc and ch.toc_entries and ch.toc_entries[0].children:
                for sub in ch.toc_entries[0].children:
                    sub_points.append(f"""      <navPoint id="navPoint-{play_order}" playOrder="{play_order}">
        <navLabel><text>{escape_xml(sub.title)}</text></navLabel>
        <content src="{sub.target_href}"/>
      </navPoint>""")
                    play_order += 1

            sub_points_str = "\n" + "\n".join(sub_points) if sub_points else ""

            nav_points.append(f"""    <navPoint id="navPoint-{ch_point_id}" playOrder="{ch_point_id}">
      <navLabel><text>{escape_xml(ch.title)}</text></navLabel>
      <content src="{ch.filename}"/>{sub_points_str}
    </navPoint>""")

        nav_map_str = "\n".join(nav_points)
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
  <head>
    <meta name="dtb:uid" content="{escape_xml(self.metadata.identifier)}"/>
    <meta name="dtb:depth" content="2"/>
    <meta name="dtb:totalPageCount" content="0"/>
    <meta name="dtb:maxPageNumber" content="0"/>
  </head>
  <docTitle>
    <text>{escape_xml(self.metadata.title)}</text>
  </docTitle>
  <docAuthor>
    <text>{escape_xml(self.metadata.author)}</text>
  </docAuthor>
  <navMap>
{nav_map_str}
  </navMap>
</ncx>"""

    def _generate_content_opf(self) -> str:
        """Generates the master package document (OEBPS/content.opf)."""
        modified_date = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        # Manifest items
        manifest_items = [
            '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
            '<item id="style" href="styles.css" media-type="text/css"/>',
        ]

        if self.cover_image:
            manifest_items.append(
                f'<item id="cover-img" href="{self.cover_image.epub_path}" media-type="{self.cover_image.content_type}" properties="cover-image"/>'
            )
            manifest_items.append(
                '<item id="cover-page" href="cover.xhtml" media-type="application/xhtml+xml"/>'
            )

        if self.metadata.include_visual_toc:
            manifest_items.append(
                '<item id="visual-toc" href="toc.xhtml" media-type="application/xhtml+xml"/>'
            )

        for ch in self.chapters:
            manifest_items.append(
                f'<item id="ch_{ch.index:03d}" href="{ch.filename}" media-type="application/xhtml+xml"/>'
            )

        for i, img in enumerate(self.all_images):
            manifest_items.append(
                f'<item id="img_{i+1:04d}" href="{img.epub_path}" media-type="{img.content_type}"/>'
            )

        # Spine items
        spine_items = []
        if self.cover_image:
            spine_items.append('<itemref idref="cover-page"/>')
        if self.metadata.include_visual_toc:
            spine_items.append('<itemref idref="visual-toc"/>')
        for ch in self.chapters:
            spine_items.append(f'<itemref idref="ch_{ch.index:03d}"/>')

        manifest_str = "    " + "\n    ".join(manifest_items)
        spine_str = "    " + "\n    ".join(spine_items)

        description_meta = f"\n    <dc:description>{escape_xml(self.metadata.description)}</dc:description>" if self.metadata.description else ""

        return f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="pub-id" xml:lang="{self.metadata.language}">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="pub-id">{escape_xml(self.metadata.identifier)}</dc:identifier>
    <dc:title>{escape_xml(self.metadata.title)}</dc:title>
    <dc:creator>{escape_xml(self.metadata.author)}</dc:creator>
    <dc:language>{escape_xml(self.metadata.language)}</dc:language>
    <meta property="dcterms:modified">{modified_date}</meta>{description_meta}
  </metadata>
  <manifest>
{manifest_str}
  </manifest>
  <spine toc="ncx">
{spine_str}
  </spine>
  <guide>
    <reference type="toc" title="Índice" href="nav.xhtml"/>
  </guide>
</package>"""
