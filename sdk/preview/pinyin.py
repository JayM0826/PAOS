"""Exact task vocabulary, not a general IME. / 任务词表，逐字匹配。"""
from functools import lru_cache

_WORDS = dict(chakan="查看", chaxun="查询", xianshi="显示", huoqu="获取",
              tongji="统计", jiancha="检查", qing="请", bangwo="帮我",
              yixia="一下", duqu="读取", youduoshao="有多少", youjige="有几个",
              keyong="可用", neicun="内存", jincheng="进程", shuliang="数量",
              he="和", yiji="以及", ranhou="然后", zai="再", bing="并",
              xitong="系统", ziyuan="资源", cipan="磁盘", kongjian="空间")
_REVERSE = {value: key for key, value in _WORDS.items()}


def _translate(text, table):
    if type(text) is not str or not 0 < len(text) <= 48:
        raise ValueError("unsupported length")

    @lru_cache(None)
    def parts(rest):
        if not rest:
            return ()
        for word, result in table.items():
            if rest.startswith(word):
                tail = parts(rest[len(word):])
                if tail is not None:
                    return (result,) + tail
        return None

    words = parts(text)
    if not words:
        raise ValueError("unknown task vocabulary")
    return words


def decode(keys):
    if type(keys) is not str or len(keys) > 48:
        raise ValueError("unsupported input")
    return "".join(_translate(keys.replace(" ", ""), _WORDS))


def encode(text):
    """Keep every character or reject. / 不允许截断或忽略未识别字符。"""
    parts = _translate(text, _REVERSE)
    keys = " ".join(parts)
    if len(keys) > 48:
        keys = "".join(parts)
    if decode(keys) != text:
        raise ValueError("ambiguous input")
    return keys
