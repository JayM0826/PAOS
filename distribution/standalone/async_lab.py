"""Two Full boots with an isolated TLS fixture and asynchronous desktop.
异步桌面双启动验收，仅使用隔离 TLS 替身。
"""
import sys

from . import resident_lab


def run(image, sha, evidence, raw, pin, config, read_key, serve):
    """A trusted operator supplies both one-use channels. / 可信操作者提供两个单次通道。"""
    return resident_lab._trial(image, sha, evidence, raw, pin, config, read_key, serve,
                               fixture=False, asynchronous=True)


def main(argv=None):
    return resident_lab._main(argv, __doc__, asynchronous=True)


if __name__ == "__main__":
    sys.exit(main())
