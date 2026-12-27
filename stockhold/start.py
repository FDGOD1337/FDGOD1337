"""Start a local Docker Compose demo. Host requires only Python 3.12 and Docker."""

import argparse
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".env"
NAMES = (
    "POSTGRES_PASSWORD",
    "STOCKHOLD_DB_PASSWORD",
    "STOCKHOLD_OPERATOR_KEY",
    "STOCKHOLD_VIEWER_KEY",
)


def configure():
    if not ENV.exists():
        values = "".join(f"{name}={secrets.token_hex(32)}\n" for name in NAMES)
        with os.fdopen(os.open(ENV, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as target:
            target.write(values)
    entries = dict(line.split("=", 1) for line in ENV.read_text().splitlines() if "=" in line)
    if not all(entries.get(name) for name in NAMES):
        raise SystemExit("В локальном .env отсутствуют обязательные параметры.")
    return {name: entries[name] for name in NAMES}


def main():
    parser = argparse.ArgumentParser(description="Локальный стенд StockHold")
    parser.add_argument("--server-only", action="store_true", help="Запустить сервер без окна")
    parser.add_argument(
        "--stop", action="store_true", help="Остановить контейнеры с сохранением базы"
    )
    args = parser.parse_args()
    if args.stop and not ENV.exists():
        raise SystemExit("Не найден .env локального стенда.")
    settings = configure()

    def compose(*command):
        subprocess.run(
            ["docker", "compose", *command], cwd=ROOT, env=os.environ | settings, check=True
        )

    if args.stop:
        compose("down")
        return
    compose("up", "--build", "--wait", "--wait-timeout", "120")
    compose("exec", "-T", "api", "python", "-m", "stockhold.seed")
    print("Сервер готов. Для остановки выполните python start.py --stop", flush=True)
    if not args.server_only:
        subprocess.run(
            [sys.executable, str(ROOT / "desktop" / "client.py")],
            env=os.environ | {"STOCKHOLD_OPERATOR_KEY": settings["STOCKHOLD_OPERATOR_KEY"]},
            check=True,
        )


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as error:
        raise SystemExit(
            f"Не удалось запустить {error.filename}. Проверьте установку Docker."
        ) from error
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from error
