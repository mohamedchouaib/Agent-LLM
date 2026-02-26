"""Deterministic patch application for code changes."""
import os
import re
from pathlib import Path
from typing import Optional

from .schemas import CodeChangeSet, FileOperation
from .config import ROOT_DIR


class PatchApplyError(Exception):
    """Error during patch application."""
    pass


def apply_unified_diff(original: str, diff: str) -> str:
    """
    Apply a unified diff to original content.
    Simple implementation for basic diffs.
    """
    lines = original.splitlines(keepends=True)
    if not lines or not lines[-1].endswith('\n'):
        if lines:
            lines[-1] += '\n'

    result_lines = []
    diff_lines = diff.splitlines()
    
    i = 0
    original_idx = 0
    
    while i < len(diff_lines):
        line = diff_lines[i]
        
        # Parse hunk header: @@ -start,count +start,count @@
        hunk_match = re.match(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', line)
        if hunk_match:
            old_start = int(hunk_match.group(1)) - 1  # 0-indexed
            
            # Copy lines before this hunk
            while original_idx < old_start and original_idx < len(lines):
                result_lines.append(lines[original_idx])
                original_idx += 1
            
            i += 1
            # Process hunk content
            while i < len(diff_lines) and not diff_lines[i].startswith('@@'):
                hunk_line = diff_lines[i]
                if hunk_line.startswith('-'):
                    # Remove line from original
                    original_idx += 1
                elif hunk_line.startswith('+'):
                    # Add new line
                    result_lines.append(hunk_line[1:] + '\n')
                elif hunk_line.startswith(' ') or hunk_line == '':
                    # Context line
                    if original_idx < len(lines):
                        result_lines.append(lines[original_idx])
                        original_idx += 1
                i += 1
        else:
            i += 1
    
    # Copy remaining lines
    while original_idx < len(lines):
        result_lines.append(lines[original_idx])
        original_idx += 1
    
    return ''.join(result_lines)


def apply_operation(op: FileOperation, base_dir: Path = ROOT_DIR) -> str:
    """Apply a single file operation. Returns status message."""
    target_path = base_dir / op.path
    
    if op.op == "write_file":
        if op.content is None:
            raise PatchApplyError(f"write_file requires content for {op.path}")
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(op.content)
        return f"Created/updated: {op.path}"
    
    elif op.op == "delete_file":
        if target_path.exists():
            target_path.unlink()
            return f"Deleted: {op.path}"
        return f"Already deleted: {op.path}"
    
    elif op.op == "patch_unified_diff":
        if op.diff is None:
            raise PatchApplyError(f"patch_unified_diff requires diff for {op.path}")
        if not target_path.exists():
            raise PatchApplyError(f"Cannot patch non-existent file: {op.path}")
        original = target_path.read_text()
        patched = apply_unified_diff(original, op.diff)
        target_path.write_text(patched)
        return f"Patched: {op.path}"
    
    else:
        raise PatchApplyError(f"Unknown operation: {op.op}")


def apply_changeset(changeset: CodeChangeSet, base_dir: Path = ROOT_DIR) -> list[str]:
    """
    Apply all operations in a changeset.
    Returns list of status messages.
    """
    results = []
    for op in changeset.operations:
        try:
            msg = apply_operation(op, base_dir)
            results.append(msg)
        except Exception as e:
            results.append(f"ERROR on {op.path}: {e}")
    return results


def validate_changeset(changeset: CodeChangeSet, base_dir: Path = ROOT_DIR) -> list[str]:
    """
    Validate a changeset without applying it.
    Returns list of validation errors (empty if valid).
    """
    errors = []
    for op in changeset.operations:
        target_path = base_dir / op.path
        
        if op.op == "write_file":
            if op.content is None:
                errors.append(f"write_file missing content: {op.path}")
        
        elif op.op == "patch_unified_diff":
            if op.diff is None:
                errors.append(f"patch_unified_diff missing diff: {op.path}")
            if not target_path.exists():
                errors.append(f"Cannot patch non-existent file: {op.path}")
        
        elif op.op == "delete_file":
            pass  # Always valid
        
        else:
            errors.append(f"Unknown operation: {op.op}")
    
    return errors


def get_file_tree(base_dir: Path, max_depth: int = 3, prefix: str = "") -> str:
    """Generate a simple file tree string for context."""
    lines = []
    try:
        items = sorted(base_dir.iterdir(), key=lambda x: (x.is_file(), x.name))
    except PermissionError:
        return ""
    
    for item in items:
        if item.name.startswith('.') or item.name in ('__pycache__', 'node_modules', '.git', 'venv', '.venv'):
            continue
        
        rel_path = item.relative_to(ROOT_DIR) if ROOT_DIR in item.parents or item == ROOT_DIR else item
        
        if item.is_file():
            lines.append(f"{prefix}{item.name}")
        elif item.is_dir() and max_depth > 0:
            lines.append(f"{prefix}{item.name}/")
            subtree = get_file_tree(item, max_depth - 1, prefix + "  ")
            if subtree:
                lines.append(subtree)
    
    return "\n".join(lines)
