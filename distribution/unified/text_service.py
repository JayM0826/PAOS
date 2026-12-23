"""Read-only statistics for one saved guest document. / 单份已存来宾文档的只读统计。"""
from hashlib import sha256
import json

from . import notes


# Exact reviewed text_stats.json bytes, including the final LF. No guest file lookup.
# 内嵌复核过的 text_stats.json 原始字节，包含末尾换行。来宾不查找包文件。
_PACKAGE = b"""{
  "version": 1,
  "id": "text-stats",
  "capability": "read-selected-text-v1",
  "metrics": ["characters", "words", "lines", "digits"]
}
"""
PACKAGE_SHA256 = "8b6eb1d35e05e70605711d924a25c17242d0c69cb06459bbe484e153009d46d4"


def analyze(text):
    """The trusted caller selects and reads the saved text. / 由可信调用方选择并读取已存正文。"""
    notes._validate_text(text)
    if sha256(_PACKAGE).hexdigest() != PACKAGE_SHA256:
        raise ValueError("unreviewed statistics package")
    package = json.loads(_PACKAGE)
    result = {}
    for metric in package["metrics"]:
        if metric == "characters":
            result[metric] = len(text)
        elif metric == "words":
            result[metric] = len(text.split())
        elif metric == "lines":
            result[metric] = len(text.splitlines())
        elif metric == "digits":
            result[metric] = sum(ch.isdecimal() for ch in text)
        else:
            raise ValueError("unknown statistics operation")
    return result
