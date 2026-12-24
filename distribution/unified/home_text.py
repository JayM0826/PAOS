"""Bounded task composition. No free text leaves Home. / 受限组句，不外发原文。"""
from . import notes

GLYPHS = frozenset("查文件应用内存总量可已处理器数量请显示的有多少")
_WORDS = {
    "qing": "请", "cha": "查", "xianshi": "显示", "wenjian": "文件",
    "yingyong": "应用", "chuliqi": "处理器", "shuliang": "数量",
    "neicun": "内存", "zongliang": "总量", "keyong": "可用",
    "yiyong": "已用", "de": "的", "you": "有", "duoshao": "多少",
}
_COUNTS = {"文件": "files", "应用": "apps", "处理器": "cpus"}
_READINGS = {"内存": "available", "可用内存": "available", "已用内存": "used",
             "总内存": "total", "内存总量": "total"}


def validate_text(text):
    if (type(text) is not str or len(text) > notes.LIMIT
            or not (notes._CHARACTERS | GLYPHS).issuperset(text)):
        raise ValueError("unsupported Home text")


def compose(text):
    """Translate a whole composition or leave it intact. / 整段转换，失败保留输入。"""
    if type(text) is not str:
        raise ValueError("invalid composition")
    try:
        return "".join(_WORDS[token] for token in text.split(" "))
    except KeyError:
        return text


def chinese(text):
    """Exactly one resource and one read. / 只允许单一资源、单次查询。"""
    if not text or not GLYPHS.issuperset(text):
        return None
    phrase = text.removeprefix("请")
    for resource, action in _COUNTS.items():
        if phrase in ("有多少" + resource, resource + "有多少"):
            return action
    for resource, action in _READINGS.items():
        if phrase == resource + "有多少":
            return action
    for verb in ("查", "显示"):
        if phrase.startswith(verb):
            target = phrase[len(verb):]
            if target in _READINGS:
                return _READINGS[target]
            for suffix in ("的数量", "数量", ""):
                if target.endswith(suffix):
                    return _COUNTS.get(target.removesuffix(suffix))
    return None
