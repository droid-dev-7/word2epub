# Word2EPUB 📚

> **Conversor y unificador inteligente de documentos Word (`.docx`) a EPUB con generación automática de índice.**

`word2epub` es una herramienta de línea de comandos (CLI) y librería de Python diseñada para convertir uno o fusionar múltiples archivos Microsoft Word en un único libro EPUB (compatible con EPUB 3 y EPUB 2) de calidad profesional, extrayendo de forma inteligente los títulos de cada documento para crear la tabla de contenidos (Índice / TOC).

---

## 🌟 Características Principales

- 💻 **Interfaz Gráfica (GUI) Nativa y CLI**: Úsalo desde una interfaz gráfica visual intuitiva o desde la línea de comandos.
- 🪟 **Ejecutable Standalone para Windows (`.exe`)**: Puede compilarse en un único archivo ejecutable sin requerir tener Python instalado.
- 🔄 **Conversión Individual y Fusión Múltiple**: Convierte un solo documento `.docx` o une decenas de archivos en un único libro digital en segundos.
- 📑 **Generación Automática de Índice (TOC)**: Detecta el título de cada Word mediante un análisis inteligente por prioridad (metadatos del documento, estilo *Título*, *Encabezado 1* o nombre del archivo) y construye un índice jerárquico navegable.
- 🗂️ **Ordenación Natural de Capítulos**: Soporta ordenación natural (`01_intro.docx`, `02_tema.docx`, ..., `10_apendice.docx`).
- 🖼️ **Conservación de Formato e Imágenes**: Mantiene estilos de texto (negrita, cursiva, código, citas), tablas con formato, listas ordenadas y extrae e incrusta todas las imágenes en el paquete EPUB.
- 📖 **Compatibilidad Total**: Genera archivos EPUB 3 estándar con retrocompatibilidad EPUB 2 para leer en Apple Books, Amazon Kindle, Kobo, Calibre, Google Play Books y lectores web.
- 🤖 **Especificaciones para LLMs (`SPEC.md` y `SPEC_UI.md`)**: Incluye especificaciones técnicas formales estructuradas para que agentes de IA y desarrolladores puedan extender el sistema con precisión.

---

## 🖥️ Interfaz Gráfica (GUI)

Para abrir la interfaz visual de escritorio:

```bash
# Opción 1: Ejecutar directamente el módulo
python -m word2epub --gui

# Opción 2: Si compilaste el ejecutable .exe en Windows
dist\Word2EPUB.exe
```

La interfaz gráfica permite:
1. **Añadir archivos o carpetas** completas con detección automática de títulos en tiempo real.
2. **Reordenar capítulos** fácilmente con los botones *Subir* y *Bajar*.
3. **Configurar metadatos**: Título del libro (auto-sugerido), Autor, Idioma, Portada e Índice.
4. **Convertir en 1 clic** con barra de progreso y apertura directa del directorio generado.

---

## 🪟 Generar el Ejecutable `.exe` para Windows

Para compilar un archivo ejecutable único (`Word2EPUB.exe`) que funcione en cualquier PC con Windows sin necesidad de instalar Python:

```bash
# Compilar el ejecutable
python build_exe.py
```

El ejecutable se generará en la carpeta `dist/Word2EPUB.exe`.

---

## 🚀 Uso por Terminal (CLI)

Puedes ejecutar la herramienta usando `word2epub` (si lo instalaste con `pip install -e .`) o directamente con `python -m word2epub`:

### 1. Convertir un único documento Word
```bash
word2epub capitulo1.docx -o capitulo1.epub
```

### 2. Unir múltiples documentos en un libro con título y autor
```bash
word2epub 01_intro.docx 02_desarrollo.docx 03_conclusion.docx -o "Mi Libro.epub" -t "Guía Completa" -a "Jorge"
```

### 3. Convertir todos los archivos Word de una carpeta usando comodines
```bash
word2epub ./capitulos/*.docx -o novela_completa.epub -t "Mi Novela" -a "Autor"
```

### 4. Procesar una carpeta completa con ordenación natural
```bash
word2epub ./mis_documentos/ -o salida.epub --sort natural

```

### 5. Añadir portada e idioma
```bash
word2epub *.docx -o libro_con_portada.epub -t "Manual de Redes" -a "Ingeniería" -c portada.jpg --lang es
```

---

## 📋 Parámetros y Opciones del CLI

| Parámetro | Abreviatura | Descripción | Valor por defecto |
| :--- | :--- | :--- | :--- |
| `inputs` | *(Posicional)* | Uno o varios archivos `.docx`, carpetas o patrones con `*` | *Requerido* |
| `--output` | `-o` | Ruta y nombre del archivo `.epub` generado | Automático |
| `--title` | `-t` | Título del libro para los metadatos | Título del 1er doc o auto |
| `--author` | `-a` | Nombre del autor | `"Autor Desconocido"` |
| `--lang` | `-l`, `--language` | Código de idioma (ej: `es`, `en`, `fr`) | `"es"` |
| `--cover` | `-c` | Ruta a la imagen de portada (`.jpg` o `.png`) | Ninguna |
| `--desc` | `--description` | Sinopsis o descripción del libro | Ninguna |
| `--sort` | `-s` | Criterio de ordenación: `natural`, `alpha`, `modified`, `none` | `"natural"` |
| `--recursive` | `-r` | Busca archivos `.docx` en subdirectorios | `False` |
| `--no-visual-toc` | | Omite la página de índice visual en el cuerpo del libro | `False` |
| `--flat-toc` | | Índice de solo 1 nivel (sin subtítulos internos) | `False` |
| `--verbose` | `-v` | Muestra detalles y depuración del proceso | `False` |
| `--quiet` | `-q` | Modo silencioso (solo errores) | `False` |

---

## 🧠 ¿Cómo se detecta el Título y se genera el Índice?

El extractor analiza cada archivo `.docx` siguiendo esta jerarquía de prioridades:

1. **Metadatos del Documento**: Si el archivo tiene un título configurado en sus propiedades de Word (`core_properties.title`).
2. **Estilo 'Título' / 'Title'**: Si el documento contiene un párrafo con estilo formal de Título.
3. **Primer 'Encabezado 1' / 'Heading 1'**: Si comienza directamente con un encabezado principal.
4. **Primer párrafo destacado**: Si no hay estilos, toma el primer párrafo corto (< 150 caracteres).
5. **Nombre del Archivo**: Como último recurso, limpia el nombre del archivo (ej: `01_Introduccion.docx` ➔ `01 Introduccion`).

Además, si el documento contiene subtítulos (*Encabezado 2*, *Encabezado 3*), se genera automáticamente un **índice anidado y con hipervínculos internos directos** a cada sección del capítulo.

---

## 🐍 Uso como Librería de Python

También puedes importar y utilizar `word2epub` directamente en tus scripts de Python:

```python
from pathlib import Path
from word2epub import convert_and_merge, BookMetadata

metadata = BookMetadata(
    title="Inteligencia Artificial Práctica",
    author="Equipo de Desarrollo",
    language="es",
    cover_image_path=Path("portada.jpg"),
    nested_toc=True
)

result = convert_and_merge(
    inputs=["cap1.docx", "cap2.docx", "cap3.docx"],
    output_path="libro_ia.epub",
    metadata=metadata,
    sort_mode="natural"
)

if result.success:
    print(f"EPUB creado en: {result.output_path}")
    print(f"Total de capítulos: {result.chapter_count}")
    print(f"Imágenes incrustadas: {result.total_images}")
else:
    print(f"Error: {result.error_message}")
```

---

## 🧪 Pruebas Automatizadas

El proyecto incluye una suite de pruebas unitarias y de integración:

```bash
# Ejecutar las pruebas
python -m unittest discover -s tests -v
```

---

## 📐 Especificación Técnica para LLMs

Para consultar la especificación técnica formal optimizada para agentes de IA y modelos de lenguaje, consulta el archivo [SPEC.md](SPEC.md).
