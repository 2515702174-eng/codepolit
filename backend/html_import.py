"""Single static HTML ingestion for the layout inspector.

Design boundaries (kept intentionally narrow for the first version):

- one ``.html``/``.htm`` file per request, size-capped before parsing;
- filename and declared MIME are untrusted metadata only: the real decision is
  made by decoding the bytes with a short allow-list of encodings and checking
  that the result looks like an HTML document;
- HTML has no reliable magic number, so no signature check is invented; binary
  payloads are rejected by the decode/content checks instead;
- the original filename never participates in a filesystem path — files are
  written to ``data/imports/<uuid4().hex>/index.html``;
- every save is transactional: a failure removes the directory and any row.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from .config import HTML_IMPORT

IMPORT_SUBDIR = 'imports'
KEEP_FILE = 'index.html'
META_FILE = 'meta.json'

# Markup that must be present for the payload to count as an HTML document.
_HTML_MARKERS = re.compile(r'<\s*(!doctype\s+html|html|head|body|title|meta|div|p|span|script|style)\b',
                           re.IGNORECASE)
_BINARY_CONTROL = re.compile(r'[\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0e\x0f\x10\x11\x12\x13\x14\x15\x16'
                             r'\x17\x18\x19\x1a\x1b\x1c\x1d\x1e\x1f]')


class ImportRejected(ValueError):
    """Raised with a user-facing Chinese reason."""


def imports_root(data_dir: Path) -> Path:
    return Path(data_dir) / IMPORT_SUBDIR


def import_dir(data_dir: Path, import_id: str) -> Path:
    if not re.fullmatch(r'[a-f0-9]{32}', import_id or ''):
        raise ImportRejected('导入标识无效。')
    return imports_root(data_dir) / import_id


def _decode(raw: bytes) -> tuple[str, str]:
    """Strictly decode with an explicit allow-list; never replace characters."""
    if not raw:
        raise ImportRejected('HTML 文件为空。')
    if len(raw) > HTML_IMPORT['maxBytes']:
        raise ImportRejected('HTML 文件不能超过 5 MiB。')
    for encoding in HTML_IMPORT['encodings']:
        try:
            text = raw.decode(encoding, errors='strict')
        except (UnicodeDecodeError, LookupError):
            continue
        return text, encoding
    raise ImportRejected('无法识别 HTML 编码：仅支持 UTF-8（含 BOM）与带 BOM 的 UTF-16，未做字符替换。')


def validate_html(raw: bytes, filename: str, declared_mime: str) -> dict:
    """Return normalised import metadata or raise ``ImportRejected``."""
    name = (filename or '').strip()
    if not name or len(name) > 255:
        raise ImportRejected('文件名缺失或过长（最多 255 个字符）。')
    # Only the basename is kept, and only for display.
    display_name = os.path.basename(name.replace('\\', '/'))
    if display_name in ('', '.', '..'):
        raise ImportRejected('文件名无效。')
    suffix = Path(display_name).suffix.lower()
    if suffix not in HTML_IMPORT['allowedExtensions']:
        raise ImportRejected('仅支持单个 .html 或 .htm 文件。')

    mime = (declared_mime or '').split(';', 1)[0].strip().lower()
    if any(mime.startswith(prefix) for prefix in HTML_IMPORT['rejectedMimePrefixes']):
        raise ImportRejected('上传内容的类型声明不是 HTML，请选择 HTML 文件。')
    if mime not in HTML_IMPORT['allowedMime']:
        raise ImportRejected('上传内容的类型声明无法确认为 HTML。')

    text, encoding = _decode(raw)
    if _BINARY_CONTROL.search(text):
        raise ImportRejected('文件包含二进制内容，不是纯文本 HTML。')
    stripped = text.strip()
    if len(stripped) < 16:
        raise ImportRejected('HTML 内容过短，无法作为页面审查。')
    if not _HTML_MARKERS.search(stripped):
        raise ImportRejected('文件内容不像 HTML 页面（未找到 HTML 标签）。')
    return {
        'originalFilename': display_name,
        'encoding': encoding,
        'text': text,
        'sizeBytes': len(raw),
        'declaredMime': mime,
    }


def save_import(data_dir: Path, raw: bytes, filename: str, declared_mime: str) -> dict:
    """Validate and persist one HTML document; roll back completely on failure."""
    meta = validate_html(raw, filename, declared_mime)
    import_id = uuid4().hex
    directory = import_dir(data_dir, import_id)
    record = {
        'importId': import_id,
        'originalFilename': meta['originalFilename'],
        'encoding': meta['encoding'],
        'sizeBytes': meta['sizeBytes'],
        'createdAt': datetime.now(timezone.utc).isoformat(),
        'expiresAt': (datetime.now(timezone.utc)
                      + timedelta(days=HTML_IMPORT['retentionDays'])).isoformat(),
        'retentionDays': HTML_IMPORT['retentionDays'],
    }
    try:
        directory.mkdir(parents=True)
        target = directory / KEEP_FILE
        target.write_bytes(raw)
        (directory / META_FILE).write_text(json.dumps(record, ensure_ascii=False, indent=1),
                                           encoding='utf-8')
    except OSError as exc:
        shutil.rmtree(directory, ignore_errors=True)
        raise ImportRejected('HTML 文件保存失败，请重试。') from exc
    return record


def _is_link(path: Path) -> bool:
    """Symlink or Windows reparse point (junction) — never followed or deleted."""
    try:
        if path.is_symlink():
            return True
        is_junction = getattr(os.path, 'isjunction', None)
        if is_junction and is_junction(path):
            return True
        stat = path.lstat()
        return bool(getattr(stat, 'st_file_attributes', 0) & 0x400)
    except OSError:
        return True


def safe_import_path(data_dir: Path, import_id: str, name: str = KEEP_FILE) -> Path:
    """Resolve a path inside the import directory or raise ``ImportRejected``."""
    root = imports_root(data_dir).resolve()
    directory = import_dir(data_dir, import_id)
    if _is_link(directory):
        raise ImportRejected('导入目录不允许为链接。')
    candidate = (directory / name).resolve()
    if root != candidate and root not in candidate.parents:
        raise ImportRejected('导入路径越界。')
    return candidate


def remove_import(data_dir: Path, import_id: str) -> None:
    """Remove one import directory after verifying it is inside the import root."""
    root = imports_root(data_dir).resolve()
    directory = import_dir(data_dir, import_id)
    if not directory.exists():
        return
    if _is_link(directory):
        raise ImportRejected('导入目录不允许为链接。')
    resolved = directory.resolve()
    if root not in resolved.parents:
        raise ImportRejected('导入路径越界。')
    shutil.rmtree(resolved)


def remove_document(data_dir: Path, import_id: str) -> None:
    """Delete only the original document, keeping the directory for the report."""
    for name in (KEEP_FILE,):
        path = import_dir(data_dir, import_id) / name
        if path.is_file() and not _is_link(path):
            path.unlink(missing_ok=True)


def cleanup_imports(repo, active_statuses=('queued', 'running')) -> dict:
    """Delete expired or orphaned imports; never delete another tool's data.

    ``repo.scans_by_source`` reads every import scan from the database, so the
    cleanup is not limited by the 100-row history view.
    """
    data_dir = repo.data
    root = imports_root(data_dir)
    summary = {'removedFiles': 0, 'removedDirs': 0, 'skipped': [], 'kept': 0}
    if not root.exists():
        return summary
    scans = {scan['importId']: scan for scan in repo.scans_by_source('html-upload')
             if scan.get('importId')}
    now = datetime.now(timezone.utc)
    for child in sorted(root.iterdir()):
        if not child.is_dir() or _is_link(child):
            summary['skipped'].append(child.name)
            continue
        import_id = child.name
        scan = scans.get(import_id)
        if scan is None:
            # Orphaned upload (no task row): remove it.
            shutil.rmtree(child, ignore_errors=True)
            summary['removedDirs'] += 1
            continue
        if scan.get('status') in active_statuses:
            summary['kept'] += 1
            continue
        try:
            expires = datetime.fromisoformat(scan.get('expiresAt') or '')
        except ValueError:
            expires = now
        if expires > now:
            summary['kept'] += 1
            continue
        if (child / KEEP_FILE).exists():
            remove_document(data_dir, import_id)
            summary['removedFiles'] += 1
        summary['kept'] += 1
    return summary
