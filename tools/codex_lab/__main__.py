"""One controlled development measurement. / 受控单轮研发测试。"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from . import adapter, cases

PROMPT_SHA = adapter.PROMPT_SHA


def save(path, value):
    with path.open("x", encoding="ascii") as stream:
        json.dump(value, stream, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def measure(directory, *, approve=False):
    if approve is not True or not directory.is_absolute() or directory.exists():
        raise ValueError("new absolute run directory and approval required")
    if directory.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("outside checkout only")
    if sha256(cases.prompt().encode()).hexdigest() != PROMPT_SHA:
        raise ValueError("review changed input")
    version = adapter.preflight()
    # mkdir is the exclusive claim. Never remove it, including on uncertain exit.
    # 创建目录即为独占领取；即使结果未决也不撤销。
    directory.mkdir(mode=0o700)
    save(directory / "claim.json", dict(cli=version, prompt_sha256=PROMPT_SHA,
                                        schema_sha256=adapter.SCHEMA_SHA, attempts=1))
    def observe(record):
        # Record only known categories, usage and the fixed vocabulary.
        # 仅保留已知事件类型、用量和固定枚举，不保存自由文本。
        save(directory / "observation.json", dict(reason=record.reason, events=record.events,
                                                   usage=record.usage, answer=record.answer))

    response = adapter.run(consent=True, observe=observe)
    report = dict(cli=version, score=cases.score(response.answer),
                  input_tokens=response.input_tokens, cached_input_tokens=response.cached_input_tokens,
                  output_tokens=response.output_tokens, reasoning_output_tokens=response.reasoning_output_tokens,
                  cache_write_input_tokens=response.cache_write_input_tokens,
                  warning_count=response.warning_count, latency_ms=response.latency_ms)
    save(directory / "summary.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--approve", required=True, action="store_true")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        report = measure(args.directory, approve=args.approve)
    except Exception as error:
        print(str(error) if isinstance(error, adapter.AdapterError) else "Lab stopped",
              "— do not replay / 请勿重试", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
