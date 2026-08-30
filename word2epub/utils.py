"""Utility functions for file management, natural sorting, and text sanitization."""

import glob
import os
from pathlib import Path
import re
from typing import List, Union
import xml.sax.saxutils as saxutils


def natural_sort_key(s: Union[str, Path]) -> List[Union[int, str]]:
    """Key for natural sorting (e.g. 'doc2' before 'doc10')."""
    text = str(s)
    return [
        int(c) if c.isdigit() else c.lower()
        for c in re.split(r'(\d+)', text)
    ]


def clean_title(raw_title: str) -> str:
    """Cleans up raw title strings, collapsing whitespace and stripping junk."""
    if not raw_title:
        return ""
    # Collapse multiple whitespaces and newlines
    cleaned = re.sub(r'\s+', ' ', raw_title).strip()
    return cleaned


def sanitize_filename(name: str, max_length: int = 100) -> str:
    """Converts a string into a safe file/item name without invalid OS characters."""
    # Remove characters invalid in Windows/POSIX
    sanitized = re.sub(r'[\\/*?:"<>|]', '', name)
    sanitized = re.sub(r'\s+', '_', sanitized)
    sanitized = sanitized.strip('._')
    if not sanitized:
        sanitized = "doc"
    return sanitized[:max_length]


def escape_xml(text: str) -> str:
    """Escapes string for safe XML/XHTML attribute and body insertion."""
    if not text:
        return ""
    return saxutils.escape(text, entities={'"': "&quot;", "'": "&apos;"})


def resolve_input_files(
    inputs: List[Union[str, Path]],
    recursive: bool = False,
    sort_mode: str = "natural"
) -> List[Path]:
    """
    Expands and resolves a list of input files, wildcards/globs, or directories.
    Filters out temporary Microsoft Word lock files (e.g. ~$document.docx).
    """
    resolved_paths: List[Path] = []
    seen = set()

    for item in inputs:
        item_str = str(item).strip('"\'')
        path_obj = Path(item_str)

        # Check if it contains wildcard characters (* or ?)
        if any(char in item_str for char in ['*', '?']):
            matched = glob.glob(item_str, recursive=recursive)
            for m in matched:
                p = Path(m).resolve()
                if p.suffix.lower() == '.docx' and not p.name.startswith('~$'):
                    if p not in seen and p.is_file():
                        seen.add(p)
                        resolved_paths.append(p)
        elif path_obj.is_dir():
            pattern = '**/*.docx' if recursive else '*.docx'
            for p in path_obj.glob(pattern):
                p_res = p.resolve()
                if p_res.suffix.lower() == '.docx' and not p_res.name.startswith('~$'):
                    if p_res not in seen and p_res.is_file():
                        seen.add(p_res)
                        resolved_paths.append(p_res)
        elif path_obj.is_file():
            p_res = path_obj.resolve()
            if p_res.suffix.lower() == '.docx' and not p_res.name.startswith('~$'):
                if p_res not in seen:
                    seen.add(p_res)
                    resolved_paths.append(p_res)
        else:
            # Maybe a relative path or direct file
            resolved_p = Path(os.path.expanduser(item_str)).resolve()
            if resolved_p.is_file() and resolved_p.suffix.lower() == '.docx' and not resolved_p.name.startswith('~$'):
                if resolved_p not in seen:
                    seen.add(resolved_p)
                    resolved_paths.append(resolved_p)

    # Sort files according to selected sort_mode
    if sort_mode == "natural":
        resolved_paths.sort(key=lambda p: natural_sort_key(p.name))
    elif sort_mode == "alpha":
        resolved_paths.sort(key=lambda p: p.name.lower())
    elif sort_mode == "modified":
        resolved_paths.sort(key=lambda p: p.stat().st_mtime)
    elif sort_mode == "none":
        pass  # Keep insertion order

    return resolved_paths
