"""Modern and simple Tkinter/TTK GUI for Word2EPUB conversion and merging."""

from dataclasses import dataclass, field
import os
from pathlib import Path
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import List, Optional

from .docx_reader import extract_docx_title
from .merger import convert_and_merge
from .models import BookMetadata, DocumentConversionResult
from .utils import resolve_input_files, sanitize_filename


@dataclass
class GuiFileItem:
    """Represents an item in the GUI files list."""
    file_path: Path
    detected_title: str

    @property
    def display_text(self) -> str:
        return f"{self.file_path.name}  ➔  [{self.detected_title}]"


class GuiController:
    """Headless controller managing the state and business logic for the GUI."""

    def __init__(self):
        self.items: List[GuiFileItem] = []
        self.book_title: str = ""
        self.author: str = "Autor Desconocido"
        self.language: str = "es"
        self.cover_image_path: Optional[Path] = None
        self.output_epub_path: Optional[Path] = None
        self.include_visual_toc: bool = True
        self.nested_toc: bool = True
        self.is_converting: bool = False

    def add_files(self, file_paths: List[Path]) -> int:
        """Adds docx files to the list and extracts their titles."""
        added_count = 0
        for p in file_paths:
            p_res = p.resolve()
            if p_res.suffix.lower() == ".docx" and not p_res.name.startswith("~$"):
                # Avoid duplicates
                if not any(item.file_path == p_res for item in self.items):
                    title = extract_docx_title(p_res)
                    self.items.append(GuiFileItem(file_path=p_res, detected_title=title))
                    added_count += 1

        # Auto-suggest book title and output path if not set
        if self.items and not self.book_title:
            self.book_title = self.items[0].detected_title
        if self.items and not self.output_epub_path:
            self.output_epub_path = self.items[0].file_path.parent / f"{self.items[0].file_path.stem}.epub"

        return added_count

    def add_folder(self, folder_path: Path, recursive: bool = False) -> int:
        """Finds all docx files in a folder using natural sort order and adds them."""
        found = resolve_input_files([folder_path], recursive=recursive, sort_mode="natural")
        return self.add_files(found)

    def remove_item(self, index: int) -> bool:
        if 0 <= index < len(self.items):
            self.items.pop(index)
            return True
        return False

    def move_up(self, index: int) -> int:
        if index > 0 and index < len(self.items):
            self.items[index - 1], self.items[index] = self.items[index], self.items[index - 1]
            return index - 1
        return index

    def move_down(self, index: int) -> int:
        if 0 <= index < len(self.items) - 1:
            self.items[index + 1], self.items[index] = self.items[index], self.items[index + 1]
            return index + 1
        return index

    def clear(self):
        self.items.clear()

    def build_metadata(self) -> BookMetadata:
        title = self.book_title.strip() or (self.items[0].detected_title if self.items else "Documento Unificado")
        author = self.author.strip() or "Autor Desconocido"
        return BookMetadata(
            title=title,
            author=author,
            language=self.language.strip() or "es",
            cover_image_path=self.cover_image_path,
            include_visual_toc=self.include_visual_toc,
            nested_toc=self.nested_toc,
        )

    def execute_conversion(self) -> DocumentConversionResult:
        """Executes the conversion synchronously."""
        if not self.items:
            return DocumentConversionResult(
                success=False,
                output_path=Path("output.epub"),
                chapters=[],
                total_images=0,
                error_message="No se han añadido archivos Word (.docx) para convertir.",
            )

        metadata = self.build_metadata()
        file_paths = [item.file_path for item in self.items]
        out_path = self.output_epub_path

        return convert_and_merge(
            inputs=file_paths,
            output_path=out_path,
            metadata=metadata,
            sort_mode="none",  # Preserve the exact user-arranged list order
        )


class Word2EpubApp(tk.Tk):
    """Tkinter Desktop Window for Word2EPUB."""

    def __init__(self):
        super().__init__()
        self.title("Word2EPUB - Conversor y Unificador de Word a EPUB")
        self.geometry("780x640")
        self.minsize(680, 520)

        self.controller = GuiController()

        # Tkinter variables
        self.var_title = tk.StringVar(value="")
        self.var_author = tk.StringVar(value="Autor Desconocido")
        self.var_lang = tk.StringVar(value="es")
        self.var_output = tk.StringVar(value="")
        self.var_cover = tk.StringVar(value="")
        self.var_nested_toc = tk.BooleanVar(value=True)
        self.var_visual_toc = tk.BooleanVar(value=True)
        self.var_status = tk.StringVar(value="Listo. Añade archivos Word para comenzar.")

        self._setup_styles()
        self._build_ui()

    def _setup_styles(self):
        style = ttk.Style(self)
        # Use clean native themes
        available = style.theme_names()
        if "vista" in available:
            style.theme_use("vista")
        elif "clam" in available:
            style.theme_use("clam")

        style.configure("Header.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("Action.TButton", font=("Segoe UI", 10, "bold"), padding=6)
        style.configure("Convert.TButton", font=("Segoe UI", 11, "bold"), padding=8)

    def _build_ui(self):
        main_frame = ttk.Frame(self, padding=12)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 1. Header Banner
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        lbl_title = ttk.Label(header_frame, text="📚 Word2EPUB: Conversor & Fusión de Documentos", style="Header.TLabel")
        lbl_title.pack(side=tk.LEFT)

        # 2. Files Section (Listbox + Toolbar)
        files_group = ttk.LabelFrame(main_frame, text=" 1. Documentos Word a convertir (Capítulos) ", padding=8)
        files_group.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        list_container = ttk.Frame(files_group)
        list_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.listbox = tk.Listbox(
            list_container,
            font=("Segoe UI", 9),
            selectmode=tk.SINGLE,
            activestyle="none",
            bd=1,
            relief=tk.SOLID,
        )
        scrollbar = ttk.Scrollbar(list_container, orient=tk.VERTICAL, command=self.listbox.yview)
        self.listbox.config(yscrollcommand=scrollbar.set)

        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # File action buttons
        btn_box = ttk.Frame(files_group, padding=(8, 0, 0, 0))
        btn_box.pack(side=tk.RIGHT, fill=tk.Y)

        ttk.Button(btn_box, text="➕ Añadir Archivos...", command=self._on_add_files).pack(fill=tk.X, pady=2)
        ttk.Button(btn_box, text="📁 Añadir Carpeta...", command=self._on_add_folder).pack(fill=tk.X, pady=2)
        ttk.Separator(btn_box, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=6)
        ttk.Button(btn_box, text="🔼 Subir", command=self._on_move_up).pack(fill=tk.X, pady=2)
        ttk.Button(btn_box, text="🔽 Bajar", command=self._on_move_down).pack(fill=tk.X, pady=2)
        ttk.Separator(btn_box, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=6)
        ttk.Button(btn_box, text="🗑️ Eliminar", command=self._on_remove).pack(fill=tk.X, pady=2)
        ttk.Button(btn_box, text="🧹 Limpiar Todo", command=self._on_clear).pack(fill=tk.X, pady=2)

        # 3. Metadata Form
        meta_group = ttk.LabelFrame(main_frame, text=" 2. Metadatos del Libro EPUB ", padding=8)
        meta_group.pack(fill=tk.X, pady=(0, 10))

        # Grid rows for metadata
        meta_group.columnconfigure(1, weight=1)

        ttk.Label(meta_group, text="Título del Libro:").grid(row=0, column=0, sticky=tk.W, pady=3, padx=(0, 6))
        self.entry_title = ttk.Entry(meta_group, textvariable=self.var_title)
        self.entry_title.grid(row=0, column=1, columnspan=2, sticky=tk.EW, pady=3)

        ttk.Label(meta_group, text="Autor(es):").grid(row=1, column=0, sticky=tk.W, pady=3, padx=(0, 6))
        ttk.Entry(meta_group, textvariable=self.var_author).grid(row=1, column=1, sticky=tk.EW, pady=3)

        ttk.Label(meta_group, text="Idioma:").grid(row=1, column=2, sticky=tk.W, pady=3, padx=(10, 6))
        ttk.Combobox(meta_group, textvariable=self.var_lang, values=["es", "en", "fr", "de", "it", "pt"], width=6).grid(row=1, column=3, sticky=tk.W, pady=3)

        ttk.Label(meta_group, text="Portada (opcional):").grid(row=2, column=0, sticky=tk.W, pady=3, padx=(0, 6))
        ttk.Entry(meta_group, textvariable=self.var_cover).grid(row=2, column=1, columnspan=2, sticky=tk.EW, pady=3)
        ttk.Button(meta_group, text="Examinar...", command=self._on_browse_cover).grid(row=2, column=3, sticky=tk.EW, padx=(6, 0), pady=3)

        ttk.Label(meta_group, text="Guardar EPUB en:").grid(row=3, column=0, sticky=tk.W, pady=3, padx=(0, 6))
        ttk.Entry(meta_group, textvariable=self.var_output).grid(row=3, column=1, columnspan=2, sticky=tk.EW, pady=3)
        ttk.Button(meta_group, text="Guardar como...", command=self._on_browse_output).grid(row=3, column=3, sticky=tk.EW, padx=(6, 0), pady=3)

        # Options checkboxes
        opts_frame = ttk.Frame(meta_group)
        opts_frame.grid(row=4, column=0, columnspan=4, sticky=tk.W, pady=(6, 0))
        ttk.Checkbutton(opts_frame, text="Incluir subtítulos en el índice (Índice jerárquico)", variable=self.var_nested_toc).pack(side=tk.LEFT, padx=(0, 16))
        ttk.Checkbutton(opts_frame, text="Incluir página visual de índice en el libro", variable=self.var_visual_toc).pack(side=tk.LEFT)

        # 4. Action & Progress Footer
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=(5, 0))

        self.progress_bar = ttk.Progressbar(action_frame, mode="indeterminate")
        self.progress_bar.pack(fill=tk.X, pady=(0, 6))

        lbl_status = ttk.Label(action_frame, textvariable=self.var_status, font=("Segoe UI", 9, "italic"), foreground="#4b5563")
        lbl_status.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.btn_convert = ttk.Button(action_frame, text="🚀 Convertir y Generar EPUB", style="Convert.TButton", command=self._on_start_conversion)
        self.btn_convert.pack(side=tk.RIGHT)

    def _sync_listbox_view(self):
        """Updates listbox display from controller items."""
        self.listbox.delete(0, tk.END)
        for idx, item in enumerate(self.controller.items, start=1):
            self.listbox.insert(tk.END, f" {idx:02d}.  {item.display_text}")

        # Update form fields if empty
        if not self.var_title.get() and self.controller.book_title:
            self.var_title.set(self.controller.book_title)
        if not self.var_output.get() and self.controller.output_epub_path:
            self.var_output.set(str(self.controller.output_epub_path))

    def _on_add_files(self):
        paths = filedialog.askopenfilenames(
            title="Seleccionar archivos Word (.docx)",
            filetypes=[("Documentos de Word", "*.docx"), ("Todos los archivos", "*.*")]
        )
        if paths:
            path_objs = [Path(p) for p in paths]
            added = self.controller.add_files(path_objs)
            self._sync_listbox_view()
            self.var_status.set(f"Se han añadido {added} archivo(s).")

    def _on_add_folder(self):
        folder = filedialog.askdirectory(title="Seleccionar carpeta con documentos Word")
        if folder:
            added = self.controller.add_folder(Path(folder))
            self._sync_listbox_view()
            self.var_status.set(f"Se han añadido {added} archivo(s) desde la carpeta.")

    def _on_move_up(self):
        sel = self.listbox.curselection()
        if sel:
            new_idx = self.controller.move_up(sel[0])
            self._sync_listbox_view()
            self.listbox.selection_set(new_idx)

    def _on_move_down(self):
        sel = self.listbox.curselection()
        if sel:
            new_idx = self.controller.move_down(sel[0])
            self._sync_listbox_view()
            self.listbox.selection_set(new_idx)

    def _on_remove(self):
        sel = self.listbox.curselection()
        if sel:
            self.controller.remove_item(sel[0])
            self._sync_listbox_view()
            self.var_status.set("Elemento eliminado de la lista.")

    def _on_clear(self):
        self.controller.clear()
        self._sync_listbox_view()
        self.var_status.set("Lista vaciada.")

    def _on_browse_cover(self):
        cover = filedialog.askopenfilename(
            title="Seleccionar imagen de portada",
            filetypes=[("Imágenes", "*.jpg;*.jpeg;*.png;*.webp"), ("Todos los archivos", "*.*")]
        )
        if cover:
            self.var_cover.set(cover)

    def _on_browse_output(self):
        out = filedialog.asksaveasfilename(
            title="Guardar libro EPUB como",
            defaultextension=".epub",
            filetypes=[("Libro EPUB", "*.epub"), ("Todos los archivos", "*.*")]
        )
        if out:
            self.var_output.set(out)

    def _on_start_conversion(self):
        if not self.controller.items:
            messagebox.showwarning("Atención", "Por favor, añade al menos un archivo Word (.docx) para convertir.")
            return

        # Update controller from fields
        self.controller.book_title = self.var_title.get()
        self.controller.author = self.var_author.get()
        self.controller.language = self.var_lang.get()
        self.controller.cover_image_path = Path(self.var_cover.get()) if self.var_cover.get() else None
        self.controller.output_epub_path = Path(self.var_output.get()) if self.var_output.get() else None
        self.controller.nested_toc = self.var_nested_toc.get()
        self.controller.include_visual_toc = self.var_visual_toc.get()

        # UI state: converting
        self.btn_convert.config(state=tk.DISABLED)
        self.progress_bar.start(10)
        self.var_status.set("⏳ Convirtiendo y generando archivo EPUB...")

        # Run conversion in background thread
        thread = threading.Thread(target=self._run_conversion_worker, daemon=True)
        thread.start()

    def _run_conversion_worker(self):
        result = self.controller.execute_conversion()
        # Post back to main thread
        self.after(0, self._on_conversion_finished, result)

    def _on_conversion_finished(self, result: DocumentConversionResult):
        self.progress_bar.stop()
        self.btn_convert.config(state=tk.NORMAL)

        if result.success:
            self.var_status.set(f"✅ ¡Completado! EPUB guardado en: {result.output_path.name}")
            summary = (
                f"¡Libro EPUB generado con éxito!\n\n"
                f"• Archivo: {result.output_path}\n"
                f"• Capítulos: {result.chapter_count}\n"
                f"• Imágenes: {result.total_images}\n\n"
                f"¿Deseas abrir la carpeta de destino?"
            )
            if messagebox.askyesno("Conversión Exitosa", summary):
                try:
                    os.startfile(result.output_path.parent)
                except Exception:
                    pass
        else:
            self.var_status.set("❌ Error en la conversión.")
            messagebox.showerror("Error de Conversión", f"No se pudo generar el EPUB:\n\n{result.error_message}")


def launch_gui():
    """Entrypoint function to run the GUI loop."""
    app = Word2EpubApp()
    app.mainloop()


if __name__ == "__main__":
    launch_gui()
