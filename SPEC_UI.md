# Technical Specification: Word2EPUB GUI & Windows Standalone Executable (LLM-Optimized Spec)

> **Spec Version**: 1.0.0  
> **Target Audience**: Large Language Models (LLMs), AI Agents, and Software Engineers.  
> **Scope**: GUI Architecture, Component Hierarchy, State Management, and Windows Standalone Executable (`.exe`) Compilation.

---

## 1. Architecture & Design Principles

The UI layer is designed as an unbloated, native Windows desktop application built on top of Python's built-in `tkinter` and `ttk` libraries. It follows the **Model-View-Controller (MVC)** / separated presentation pattern, keeping UI rendering decoupled from conversion business logic.

```
+-----------------------------------------------------------------------------------+
|                            WORD2EPUB GUI ARCHITECTURE                             |
|                                                                                   |
|  ┌─────────────────────────────────────────────────────────────────────────────┐  |
|  │                               VIEW (Tkinter / TTK)                          │  |
|  │  - File Listbox (Item Index, Path, Detected Title)                          │  |
|  │  - Action Toolbar (Add Files, Add Folder, Move Up/Down, Remove, Clear)      │  |
|  │  - Metadata Frame (Book Title, Author, Language, Cover, Output EPUB Path)   │  |
|  │  - Status Frame (Progress Bar, Status Message, Convert Button)              │  |
|  └──────────────────────────────────────┬──────────────────────────────────────┘  |
|                                         │ Events / Data Binding                   |
|                                         ▼                                         |
|  ┌─────────────────────────────────────────────────────────────────────────────┐  |
|  │                            CONTROLLER (GuiController)                       │  |
|  │  - Async Background Worker Thread (prevents UI freezing during conversion)  │  |
|  │  - Auto-title extraction & field auto-fill on file addition                 │  |
|  │  - List reordering (Move Up / Move Down)                                    │  |
|  └──────────────────────────────────────┬──────────────────────────────────────┘  |
|                                         │ Invokes                                 |
|                                         ▼                                         |
|  ┌─────────────────────────────────────────────────────────────────────────────┐  |
|  │                           CORE ENGINE (word2epub.merger)                    │  |
|  │  - convert_and_merge(inputs, output_path, metadata)                         │  |
|  └─────────────────────────────────────────────────────────────────────────────┘  |
+-----------------------------------------------------------------------------------+
```

---

## 2. GUI State Model & Data Structures

```python
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

@dataclass
class GuiFileItem:
    file_path: Path
    detected_title: str

    @property
    def display_text(self) -> str:
        return f"{self.file_path.name}  ➔  [{self.detected_title}]"

@dataclass
class GuiState:
    items: List[GuiFileItem] = field(default_factory=list)
    book_title: str = ""
    author: str = "Autor Desconocido"
    language: str = "es"
    cover_image_path: Optional[Path] = None
    output_epub_path: Optional[Path] = None
    include_visual_toc: bool = True
    nested_toc: bool = True
    is_converting: bool = False
```

---

## 3. UI State Transitions & Event Flow

```
[ START / LAUNCH APP ]
          │
          ▼
 [ IDLE State: Form Empty ]
          │
   ( User adds .docx files / folder )
          │
          ▼
 [ Populating Items ]
    ├─ For each file: Extract docx title in background/sync
    ├─ If Book Title is empty: Auto-fill with title of Item 0
    ├─ If Output Path is empty: Auto-suggest '<Item0_stem>.epub'
    └─ Update Listbox View
          │
   ( User can reorder via Move Up / Move Down, edit fields, select Cover )
          │
   ( User clicks "Convertir a EPUB" )
          │
          ▼
 [ CONVERTING State ]
    ├─ Disable Convert button to prevent duplicate runs
    ├─ Show indeterminate/determinate Progress Bar
    ├─ Spawn Background Worker Thread (calling `convert_and_merge`)
    └─ Post progress events to Tk event loop via `root.after()`
          │
   ( Conversion Finished )
          │
          ▼
 [ SUCCESS / ERROR State ]
    ├─ Stop & reset Progress Bar
    ├─ Re-enable controls
    └─ Display Native Message Dialog with summary (Chapter count, size, output path)
```

---

## 4. Windows Standalone Executable (`.exe`) Specification

### 4.1 PyInstaller Packaging Model
The executable is packaged into a single standalone binary (`--onefile`) with a native Windows GUI subsystem (`--noconsole` or `--windowed`).

### 4.2 CLI vs GUI Hybrid Launch Contract
When `Word2EPUB.exe` is executed:
- **CLI Mode**: If CLI arguments are provided (e.g. `Word2EPUB.exe doc1.docx -o out.epub`), the program executes in CLI mode in standard stdout/stderr without opening a GUI window.
- **GUI Mode**: If 0 arguments are provided (e.g. user double-clicked the `.exe` in Windows Explorer) or if `--gui` is explicitly passed, the program launches the Tkinter desktop GUI.

### 4.3 Bundling Specification (`build_exe.py`)
```python
# Parameters for PyInstaller:
entry_point = "word2epub/__main__.py"
options = [
    "--name=Word2EPUB",
    "--onefile",
    "--windowed",                 # No background cmd window on double-click
    "--collect-all=docx",
    "--collect-all=mammoth",
    "--collect-all=lxml",
    "--hidden-import=tkinter",
    "--hidden-import=tkinter.ttk",
    "--hidden-import=tkinter.filedialog",
    "--hidden-import=tkinter.messagebox",
]
```

---

## 5. Invariants & Guardrails for LLM Implementations

1. **No External Heavy GUI Toolkits**: Do NOT import PyQt, PySide, Electron, or Kivy. Tkinter/TTK is part of the standard Python distribution on Windows and provides zero install-time overhead.
2. **Thread Safety**: Never update Tkinter widgets directly from background worker threads. Always dispatch UI updates via `root.after()` or queue-based handlers.
3. **Graceful Error Handling**: File I/O errors or corrupted docx files must be caught and reported via informative error dialogs rather than crashing the GUI.
4. **Deterministic Testing**: The GUI state controller must be unit-testable in headless environments without requiring an active display server or X11/Windows desktop session.
