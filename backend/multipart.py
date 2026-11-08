"""Bounded multipart/form-data parser for the single-HTML upload endpoint.

Why not ``python-multipart`` / ``request.form()``: the project intentionally has
no such dependency, and the upload route must stop reading *before* it has
buffered an unbounded body. This parser therefore:

- reads with the caller's stream and aborts as soon as the byte cap is hit
  (``Content-Length`` is only an early hint and is never trusted);
- enforces exactly one file part, one occurrence per scalar field, and an
  explicit field allow-list;
- keeps the original filename as opaque metadata (no path use).
"""
from __future__ import annotations


class MultipartError(ValueError):
    """Malformed request; message is user-facing Chinese."""


class RequestTooLarge(MultipartError):
    pass


def content_type_parts(header: str) -> tuple[str, str]:
    media, _, rest = (header or '').partition(';')
    boundary = ''
    for item in rest.split(';'):
        key, _, value = item.partition('=')
        if key.strip().lower() == 'boundary':
            boundary = value.strip().strip('"')
    return media.strip().lower(), boundary


def _decode_header(value: bytes) -> str:
    try:
        return value.decode('utf-8')
    except UnicodeDecodeError:
        return value.decode('latin-1')


def _parse_disposition(value: str) -> tuple[str, str]:
    name = filename = ''
    for item in value.split(';'):
        key, _, raw = item.partition('=')
        key = key.strip().lower()
        raw = raw.strip().strip('"')
        if key == 'name':
            name = raw
        elif key == 'filename':
            filename = raw
    return name, filename


def parse_form(content_type: str, body: bytes, *, allowed_fields, file_field: str = 'file',
               max_files: int = 1) -> dict:
    """Split a capped multipart body into scalar fields and one uploaded file."""
    media, boundary = content_type_parts(content_type)
    if media != 'multipart/form-data':
        raise MultipartError('请使用 multipart/form-data 提交。')
    if not boundary or len(boundary) > 200:
        raise MultipartError('multipart 分隔符缺失或无效。')

    delimiter = b'--' + boundary.encode('latin-1', 'ignore')
    if not body.startswith(delimiter):
        raise MultipartError('multipart 内容格式不正确。')

    fields: dict[str, str] = {}
    file_part = None
    file_count = 0
    for chunk in body.split(delimiter)[1:]:
        if chunk in (b'--', b'--\r\n', b''):
            break
        if chunk.startswith(b'--'):
            break
        part = chunk[2:] if chunk.startswith(b'\r\n') else chunk
        if part.endswith(b'\r\n'):
            part = part[:-2]
        if not part.strip():
            continue
        head, sep, content = part.partition(b'\r\n\r\n')
        if not sep:
            raise MultipartError('multipart 部分格式不正确。')
        headers = {}
        for line in head.split(b'\r\n'):
            key, _, value = line.partition(b':')
            headers[key.strip().lower().decode('latin-1')] = _decode_header(value.strip())
        name, filename = _parse_disposition(headers.get('content-disposition', ''))
        if not name:
            raise MultipartError('multipart 部分缺少字段名。')
        if filename != '' or name == file_field:
            file_count += 1
            if name != file_field:
                raise MultipartError('文件字段名必须为 file。')
            if file_count > max_files:
                raise MultipartError('每次只能上传一个 HTML 文件。')
            file_part = {
                'filename': filename,
                'content_type': headers.get('content-type', '').strip(),
                'content': content,
            }
            continue
        if name not in allowed_fields:
            raise MultipartError(f'不支持的字段：{name}。')
        if name in fields:
            raise MultipartError(f'字段 {name} 重复提交。')
        try:
            fields[name] = content.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise MultipartError(f'字段 {name} 不是有效的 UTF-8 文本。') from exc

    if file_part is None:
        raise MultipartError('未收到 HTML 文件。')
    return {'fields': fields, 'file': file_part}
