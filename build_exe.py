"""Build script to create a standalone Windows .exe using PyInstaller."""

import os
from pathlib import Path
import shutil
import subprocess
import sys


def build_executable():
    root_dir = Path(__file__).parent.resolve()
    entry_point = root_dir / "run.py"
    dist_dir = root_dir / "dist"
    build_dir = root_dir / "build"


    print("========================================================")
    print("  Word2EPUB - Compilador de Ejecutable para Windows (.exe)")
    print("========================================================")
    print(f"Directorio raíz : {root_dir}")
    print(f"Punto de entrada: {entry_point}")

    # Ensure pyinstaller is available
    try:
        import PyInstaller
        print(f"PyInstaller detectado: v{PyInstaller.__version__}")
    except ImportError:
        print("[ERROR] PyInstaller no está instalado. Ejecuta: pip install pyinstaller")
        sys.exit(1)

    cmd = [
        sys.executable,
        "-m", "PyInstaller",
        "--name=Word2EPUB",
        "--onefile",
        "--clean",
        "--noconfirm",
        "--collect-all=docx",
        "--collect-all=mammoth",
        "--collect-all=lxml",
        "--hidden-import=tkinter",
        "--hidden-import=tkinter.ttk",
        "--hidden-import=tkinter.filedialog",
        "--hidden-import=tkinter.messagebox",
        "--hidden-import=word2epub",
        "--hidden-import=word2epub.gui",
        "--hidden-import=word2epub.cli",
        "--hidden-import=word2epub.merger",
        "--hidden-import=word2epub.epub_builder",
        "--hidden-import=word2epub.docx_reader",
        "--hidden-import=word2epub.models",
        "--hidden-import=word2epub.utils",
        str(entry_point)
    ]

    print("\nEjecutando PyInstaller...")
    result = subprocess.run(cmd, cwd=str(root_dir))

    if result.returncode == 0:
        exe_path = dist_dir / "Word2EPUB.exe"
        if exe_path.exists():
            size_mb = exe_path.stat().st_size / (1024 * 1024)
            print("\n========================================================")
            print("  ¡EJECUTABLE WINDOWS GENERADO CON ÉXITO!")
            print("========================================================")
            print(f" Ubicación: {exe_path}")
            print(f" Tamaño   : {size_mb:.2f} MB")
            print("========================================================\n")
            print("Para usarlo:")
            print("  • Haz doble clic en 'Word2EPUB.exe' para abrir la interfaz gráfica (GUI).")
            print("  • O úsalo desde la terminal: Word2EPUB.exe cap1.docx cap2.docx -o libro.epub\n")
        else:
            print(f"[AVISO] Proceso completado pero no se encontró {exe_path}")
    else:
        print(f"\n[ERROR] Falló la compilación con código de error {result.returncode}")
        sys.exit(result.returncode)


if __name__ == "__main__":
    build_executable()
