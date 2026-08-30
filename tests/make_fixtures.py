"""Generates sample DOCX files for testing Word2EPUB conversion."""

import io
from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw


def create_sample_image() -> bytes:
    """Creates a simple in-memory PNG image."""
    img = Image.new("RGB", (200, 100), color=(59, 130, 246))
    d = ImageDraw.Draw(img)
    d.text((20, 40), "Test Image", fill=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_fixture_files(target_dir: Path):
    target_dir.mkdir(parents=True, exist_ok=True)
    img_data = create_sample_image()
    temp_img_path = target_dir / "temp_fixture_image.png"
    temp_img_path.write_bytes(img_data)

    # 1. doc1: Uses core_properties.title
    doc1 = docx.Document()
    doc1.core_properties.title = "Capítulo 1: Introducción a la Inteligencia Artificial"
    doc1.core_properties.author = "Dra. Elena Ramos"
    
    p1 = doc1.add_paragraph("Este es el primer párrafo de introducción del libro.")
    p1.runs[0].bold = True
    
    doc1.add_heading("1.1 Antecedentes Históricos", level=2)
    doc1.add_paragraph("La IA comenzó como una disciplina formal en la conferencia de Dartmouth en 1956.")
    
    doc1.add_heading("1.2 Primeros Avances", level=2)
    doc1.add_paragraph("Se desarrollaron los primeros programas lógicos y redes neuronales primitivas.")
    
    doc1.save(target_dir / "01_introduccion.docx")

    # 2. doc2: Uses explicit 'Title' styled paragraph + table + image
    doc2 = docx.Document()
    p_title = doc2.add_paragraph("Capítulo 2: Redes Neuronales y Deep Learning")
    p_title.style = "Title"

    doc2.add_paragraph("En este capítulo exploramos las arquitecturas modernas de deep learning.")
    
    doc2.add_heading("2.1 Perceptrón Multicapa", level=2)
    doc2.add_paragraph("Las capas densas transforman representaciones matriciales intermedias.")
    
    # Add table
    table = doc2.add_table(rows=3, cols=2)
    table.rows[0].cells[0].text = "Capa"
    table.rows[0].cells[1].text = "Función de Activación"
    table.rows[1].cells[0].text = "Oculta 1"
    table.rows[1].cells[1].text = "ReLU"
    table.rows[2].cells[0].text = "Salida"
    table.rows[2].cells[1].text = "Softmax"

    # Add image
    doc2.add_paragraph("Diagrama del flujo de datos:")
    doc2.add_picture(str(temp_img_path), width=Inches(3.0))

    doc2.save(target_dir / "02_redes_neuronales.docx")

    # 3. doc3: Uses Heading 1 for title
    doc3 = docx.Document()
    doc3.add_heading("Capítulo 3: Conclusiones y Futuro de la IA", level=1)
    doc3.add_paragraph("A modo de conclusión, la integración de modelos generativos continuará expandiéndose.")
    doc3.add_heading("3.1 Desafíos Éticos", level=2)
    doc3.add_paragraph("El alineamiento y la seguridad de los agentes son prioridades críticas.")

    doc3.save(target_dir / "03_conclusiones.docx")

    # 4. doc10: For testing natural sorting (01, 02, 03 ... 10)
    doc10 = docx.Document()
    doc10.add_heading("Apéndice: Glosario de Términos", level=1)
    doc10.add_paragraph("Definiciones y conceptos clave utilizados en este volumen.")
    doc10.save(target_dir / "10_apendice.docx")

    # Clean up temp image
    if temp_img_path.exists():
        temp_img_path.unlink()


if __name__ == "__main__":
    fixtures_path = Path(__file__).parent / "fixtures"
    make_fixture_files(fixtures_path)
    print(f"Archivos de prueba creados en: {fixtures_path.resolve()}")
