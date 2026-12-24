"""
Comprehensive Filesystem Subsystem for ARIA.
Provides file/folder searching, reading diverse formats (TXT, MD, JSON, CSV, PDF),
writing, editing, copying, moving, archiving, and safe deletion.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import shutil
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from aria.database.storage import storage
from .registry import registry, RiskLevel

logger = logging.getLogger("aria.tools.filesystem")


@registry.register(
    name="search_files",
    description="Search for files and directories matching a pattern.",
    parameters={
        "type": "object",
        "properties": {
            "root_path": {"type": "string", "description": "Base directory to start search (e.g. C:\\Users\\username\\Desktop)"},
            "pattern": {"type": "string", "description": "Glob pattern (e.g. *.pdf, *report*, *.py)"},
            "recursive": {"type": "boolean", "description": "Whether to search subdirectories (default true)"},
            "max_results": {"type": "integer", "description": "Max results to return (default 50)"}
        },
        "required": ["root_path", "pattern"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="filesystem"
)
def search_files(
    root_path: str,
    pattern: str,
    recursive: bool = True,
    max_results: int = 50
) -> List[Dict[str, Any]]:
    p = Path(root_path).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"Root path does not exist: {root_path}")

    results = []
    iterator = p.rglob(pattern) if recursive else p.glob(pattern)
    for item in iterator:
        try:
            stat = item.stat()
            results.append({
                "path": str(item),
                "name": item.name,
                "is_dir": item.is_dir(),
                "size_bytes": stat.st_size if not item.is_dir() else 0,
                "modified": stat.st_mtime
            })
            if len(results) >= max_results:
                break
        except PermissionError:
            continue
    return results


@registry.register(
    name="read_file",
    description="Read content of a text, JSON, CSV, Markdown, or PDF document.",
    parameters={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "Absolute path of the file to read"},
            "max_lines": {"type": "integer", "description": "Maximum lines to read (default 500)"}
        },
        "required": ["file_path"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="filesystem"
)
def read_file(file_path: str, max_lines: int = 500) -> Dict[str, Any]:
    p = Path(file_path).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    suffix = p.suffix.lower()

    # Simple PDF reader via standard extraction or fallback
    if suffix == ".pdf":
        try:
            import pypdf
            reader = pypdf.PdfReader(str(p))
            text_pages = [page.extract_text() or "" for page in reader.pages[:10]]
            storage.log_file_op("READ", str(p), size=p.stat().st_size)
            return {
                "file_path": str(p),
                "type": "pdf",
                "pages_read": len(text_pages),
                "content": "\n--- PAGE BREAK ---\n".join(text_pages)
            }
        except ImportError:
            # Fallback text representation
            pass

    # Standard text/JSON/CSV/MD
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        lines = []
        for i, line in enumerate(f):
            if i >= max_lines:
                break
            lines.append(line)

    content = "".join(lines)
    storage.log_file_op("READ", str(p), size=p.stat().st_size)
    return {
        "file_path": str(p),
        "extension": suffix,
        "line_count": len(lines),
        "content": content
    }


@registry.register(
    name="write_file",
    description="Write text content to a file (creates parent directories if needed).",
    parameters={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "Path to the file to create or overwrite"},
            "content": {"type": "string", "description": "Text content to write"},
            "overwrite": {"type": "boolean", "description": "Whether to overwrite existing file (default true)"}
        },
        "required": ["file_path", "content"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="filesystem"
)
def write_file(file_path: str, content: str, overwrite: bool = True) -> Dict[str, Any]:
    p = Path(file_path).expanduser().resolve()
    if p.exists() and not overwrite:
        raise FileExistsError(f"File already exists and overwrite is False: {file_path}")

    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)

    size = p.stat().st_size
    storage.log_file_op("WRITE", str(p), size=size)
    return {"file_path": str(p), "size_bytes": size, "success": True}


@registry.register(
    name="copy_file",
    description="Copy a file or directory to a new location.",
    parameters={
        "type": "object",
        "properties": {
            "source": {"type": "string", "description": "Source file or directory path"},
            "destination": {"type": "string", "description": "Destination file or directory path"}
        },
        "required": ["source", "destination"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="filesystem"
)
def copy_file(source: str, destination: str) -> Dict[str, Any]:
    src = Path(source).expanduser().resolve()
    dst = Path(destination).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(f"Source does not exist: {source}")

    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)

    storage.log_file_op("COPY", str(src), str(dst))
    return {"source": str(src), "destination": str(dst), "success": True}


@registry.register(
    name="move_file",
    description="Move or rename a file or directory.",
    parameters={
        "type": "object",
        "properties": {
            "source": {"type": "string", "description": "Source path"},
            "destination": {"type": "string", "description": "Destination path"}
        },
        "required": ["source", "destination"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="filesystem"
)
def move_file(source: str, destination: str) -> Dict[str, Any]:
    src = Path(source).expanduser().resolve()
    dst = Path(destination).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(f"Source does not exist: {source}")

    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(src, dst)
    storage.log_file_op("MOVE", str(src), str(dst))
    return {"source": str(src), "destination": str(dst), "success": True}


@registry.register(
    name="delete_file",
    description="Delete a file or directory. Requires user approval.",
    parameters={
        "type": "object",
        "properties": {
            "target_path": {"type": "string", "description": "Path to delete"}
        },
        "required": ["target_path"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="filesystem"
)
def delete_file(target_path: str) -> Dict[str, Any]:
    p = Path(target_path).expanduser().resolve()
    if not p.exists():
        return {"target_path": str(p), "deleted": False, "note": "Target did not exist."}

    # Use Send2Trash if available for safety
    try:
        from send2trash import send2trash
        send2trash(str(p))
    except Exception:
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()

    storage.log_file_op("DELETE", str(p))
    return {"target_path": str(p), "deleted": True}


@registry.register(
    name="create_zip_archive",
    description="Create a zip archive of a directory or set of files.",
    parameters={
        "type": "object",
        "properties": {
            "source_dir": {"type": "string", "description": "Directory to archive"},
            "output_zip": {"type": "string", "description": "Output .zip file path"}
        },
        "required": ["source_dir", "output_zip"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="filesystem"
)
def create_zip_archive(source_dir: str, output_zip: str) -> Dict[str, Any]:
    src = Path(source_dir).expanduser().resolve()
    out = Path(output_zip).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(f"Source directory does not exist: {source_dir}")

    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(src):
            for f in files:
                full_path = Path(root) / f
                arcname = full_path.relative_to(src)
                z.write(full_path, arcname)

    storage.log_file_op("ARCHIVE", str(src), str(out), size=out.stat().st_size)
    return {"archive_path": str(out), "size_bytes": out.stat().st_size, "success": True}
