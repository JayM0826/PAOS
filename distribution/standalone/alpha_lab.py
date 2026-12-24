"""Offline by default. The trusted operator owns both callbacks.
默认离线，两个回调仅由可信操作员提供。
"""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import re
import select
import socket
import tempfile
import threading

from . import alpha_vm


def _control(conn, config, read_key):
    conn.sendall(json.dumps(config, separators=(",", ":")).encode("ascii") + b"\n")
    frame = bytearray()
    while len(frame) < 6:
        chunk = conn.recv(6 - len(frame))
        if not chunk:
            break
        frame.extend(chunk)
    if frame != b"READY\n":
        raise ValueError("missing guest authorization")
    key = read_key()
    if not isinstance(key, str) or len(key) > 512 or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", key):
        raise ValueError("invalid credential")
    conn.sendall(key.encode("ascii") + b"\n")
    if conn.recv(1):
        raise ValueError("unexpected second request")


def run(image, sha, evidence, config, read_key, serve):
    """The VM must finish successfully AND both single-use channels must close.
    来宾成功退出并且两个一次性通道均正常关闭后才算通过。
    """
    return _channels(config, read_key, serve, lambda *paths: alpha_vm.run(image, sha, evidence, *paths))


def _channels(config, read_key, serve, launch):
    """Attach two fresh private listeners to one launch. / 每次启动使用两个新建私有监听端口。"""
    stop = threading.Event()
    active = {}
    lock = threading.Lock()

    def approved():
        if stop.is_set():
            raise ValueError("expired request")
        return read_key()

    success = [False, False]

    def worker(i, listener, handler):
        try:
            while not stop.is_set():
                if select.select([listener], [], [], .2)[0]:
                    conn, _ = listener.accept()
                    with conn, conn.dup() as cancel:
                        with lock:
                            if stop.is_set():
                                return
                            active[i] = cancel
                        conn.settimeout(240)
                        if i == 0 and not select.select([conn], [], [], 240)[0]:
                            return
                        if stop.is_set():
                            return
                        handler(conn)
                        success[i] = True
                    return
        except Exception:
            return  # Never log channel data. 通道内容禁止记录。

    with ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/tmp")))
        paths = [root / "tls", root / "control"]
        threads = []
        for i, handler in enumerate((serve, lambda c: _control(c, config, approved))):
            listener = stack.enter_context(socket.socket(socket.AF_UNIX))
            listener.bind(str(paths[i]))
            listener.listen(1)
            thread = threading.Thread(target=worker, args=(i, listener, handler), daemon=True)
            thread.start()
            threads.append(thread)
        try:
            result = launch(*paths)
            # Only natural EOF counts. Cancellation can itself manufacture EOF.
            # 仅认可自然结束，主动取消也可能产生 EOF。
            for thread in threads:
                thread.join(1)
            complete = all(success) and not any(t.is_alive() for t in threads)
        finally:
            stop.set()
            with lock:
                for channel in active.values():
                    try:
                        channel.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
            for thread in threads:
                thread.join()
        if not complete:
            raise ValueError("relay incomplete")
        return result


def main():
    from .alpha_fixture import fixture
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    with fixture() as (config, key, serve):
        result = run(args.image, args.sha256, args.evidence, config, lambda: key, serve)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
