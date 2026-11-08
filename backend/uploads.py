"""Bounded static image ingestion, independent of the browser scan queue."""
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
import shutil
from PIL import Image, ImageOps
from .config import UPLOAD_LIMITS


def normalize_image(raw, filename, mime):
    if len(raw) > UPLOAD_LIMITS['maxBytes']:
        raise ValueError('图片大小不能超过 10 MiB。')
    ext = Path(filename).suffix.lower()
    expected = {'.png': ('PNG', 'image/png'), '.jpg': ('JPEG', 'image/jpeg'), '.jpeg': ('JPEG', 'image/jpeg')}.get(ext)
    if not expected or mime != expected[1]:
        raise ValueError('仅支持扩展名与类型一致的 PNG、JPEG 图片。')
    signature = 'PNG' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'JPEG' if raw.startswith(b'\xff\xd8\xff') else None
    if signature != expected[0]:
        raise ValueError('图片文件特征与格式不符。')
    try:
        with Image.open(BytesIO(raw), formats=[expected[0]]) as im:
            w, h = im.size
            if max(w, h) > UPLOAD_LIMITS['maxDimension'] or w*h > UPLOAD_LIMITS['maxPixels']:
                raise ValueError('图片尺寸或总像素超限。')
            if getattr(im, 'n_frames', 1) != 1:
                raise ValueError('不支持多帧图片。')
            im.verify()
        with Image.open(BytesIO(raw), formats=[expected[0]]) as im:
            im.load()
            oriented = ImageOps.exif_transpose(im)
            # Fresh pixels discard metadata; PNG avoids another lossy JPEG pass.
            mode = 'RGBA' if 'A' in oriented.getbands() or 'transparency' in oriented.info else 'RGB'
            clean = Image.new(mode, oriented.size)
            clean.paste(oriented.convert(mode))
            output = BytesIO()
            clean.save(output, format='PNG')
            return output.getvalue(), clean.width, clean.height
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError('图片损坏或无法解码。') from exc


def save_upload(repo, raw, filename, mime, owner):
    encoded, width, height = normalize_image(raw, filename, mime)
    sid = uuid4().hex
    directory = repo.data / sid
    image = dict(url=f'/api/scans/{sid}/image', format='PNG', sizeBytes=len(encoded),
                 width=width, height=height)
    scan = dict(id=sid, ownerId=owner, name=filename, originalFilename=filename,
                createdAt=datetime.now(timezone.utc).isoformat(), inputSource='screenshot-upload',
                status='uploaded', fileStatus='uploaded', reviewStatus='not-configured', image=image,
                url='', viewports=[], checks=[])
    try:
        directory.mkdir()
        (directory / 'image.png').write_bytes(encoded)
        repo.save(scan)
    except Exception:
        # Remove a possible committed row too (e.g. a failing persistence wrapper).
        try:
            repo.delete(sid)
        finally:
            if directory.exists():
                shutil.rmtree(directory)
        raise
    return scan
