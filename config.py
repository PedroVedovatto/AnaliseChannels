import configparser
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.ini"


def load_config():
    parser = configparser.ConfigParser()
    parser.read(CONFIG_PATH)

    return {
        "host": parser.get("sbc", "host", fallback="").strip(),
        "port": parser.getint("sbc", "port", fallback=22),
        "user": parser.get("sbc", "user", fallback="").strip(),
        "password": parser.get("sbc", "password", fallback=""),
        "interval_seconds": parser.getint("monitor", "interval_seconds", fallback=60),
    }


def save_interval_seconds(seconds):
    parser = configparser.ConfigParser()
    parser.read(CONFIG_PATH)

    if "monitor" not in parser:
        parser["monitor"] = {}
    parser["monitor"]["interval_seconds"] = str(int(seconds))

    with open(CONFIG_PATH, "w") as f:
        parser.write(f)
