"""Local single-user inspector configuration. No AI/API credentials are required."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get('CODEPILOT_DATA_DIR', str(ROOT / 'data'))).resolve()
VIEWPORTS = {
    'desktop-1440': (1440, 900, '桌面 1440'),
    'desktop-1280': (1280, 800, '桌面 1280'),
    'desktop-1024': (1024, 768, '桌面 1024'),
    'mobile-390': (390, 844, '手机 390'),
    'mobile-375': (375, 812, '手机 375'),
}
# 旧四项仍作为兼容输入保留；新任务默认只提交合并后的八项。
LEGACY_CHECKS = ('layout-overflow', 'element-out-of-bounds', 'occlusion', 'responsive-anomaly')
GEOMETRY_CHECKS = ('text-clipping', 'media-sizing', 'resource-failures', 'scroll-anomaly',
          'box-model', 'table-overflow', 'click-target', 'motion-focus',
)
DESIGN_CHECKS = ('template-aesthetic', 'ai-style-signals', 'typography-patterns', 'redundant-copy')
ACCESSIBILITY_CHECKS = ('axe-accessibility',)
# UI grouping is separate from the design rules: accessibility is not an AI signal.
DESIGN_ENTRY_CHECKS = DESIGN_CHECKS + ACCESSIBILITY_CHECKS
CHECKS = LEGACY_CHECKS + GEOMETRY_CHECKS + DESIGN_ENTRY_CHECKS
DEFAULT_CHECKS = GEOMETRY_CHECKS
TERMINAL = {'completed', 'partial', 'failed', 'timeout', 'cancelled'}

UPLOAD_LIMITS = {'maxBytes': 10 * 1024 * 1024, 'maxDimension': 20000, 'maxPixels': 25000000}

# 本地 HTML 导入（单文件）限制。文件名与 MIME 都不可信，真正的判定在内容解码与结构校验。
HTML_IMPORT = {
    # 单个 HTML 文件字节上限。
    'maxBytes': 5 * 1024 * 1024,
    # 整个 multipart 请求体的上限（含字段与分隔符），用于在解析前就截断无限接收。
    'maxRequestBytes': 6 * 1024 * 1024,
    'maxFiles': 1,
    'maxConcurrent': 1,
    # 原 HTML 保留天数；到期后删除原文件、保留报告与截图。
    'retentionDays': max(1, min(90, int(os.environ.get('CODEPILOT_HTML_RETENTION_DAYS', '7') or 7))),
    'allowedExtensions': ('.html', '.htm'),
    # 常见的 HTML 声明类型；明确拒绝声明为图片/音视频/压缩包/PDF 的伪装上传。
    'allowedMime': ('text/html', 'application/xhtml+xml', 'text/plain', 'application/octet-stream', ''),
    'rejectedMimePrefixes': ('image/', 'audio/', 'video/', 'application/zip',
                             'application/x-zip-compressed', 'application/pdf',
                             'application/x-7z-compressed', 'application/gzip'),
    # 支持的解码方式；无法严格解码时拒绝，不做静默替换。
    'encodings': ('utf-8-sig', 'utf-16', 'utf-8'),
}
