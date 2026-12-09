"""Export the generated Zephyr runner settings for the bench binary."""

import argparse
from pathlib import Path

import yaml


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner_config", type=Path)
    args = parser.parse_args()
    runner = yaml.safe_load(args.runner_config.read_text(encoding="utf-8"))
    if runner["flash-runner"] != "esp32":
        parser.error("expected the ESP32 flash runner")

    settings = {}
    for option in runner["args"]["esp32"]:
        name, _, value = option.partition("=")
        settings[name] = value

    image = Path(runner["config"]["bin_file"]).name
    if image != "zephyr.bin":
        parser.error(f"unexpected firmware name {image}")
    print("--flash-mode", settings["--esp-flash-mode"])
    print("--flash-freq", settings["--esp-flash-freq"])
    print("--flash-size", settings["--esp-flash-size"])
    print(settings["--esp-app-address"], image)


if __name__ == "__main__":
    main()
