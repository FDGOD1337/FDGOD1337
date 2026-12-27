"""Run identical HTTP traffic against two checkouts with disposable PostgreSQL databases.

Use with a local test cluster only. Requires CREATEDB and a free loopback port 8000.
"""

import argparse
import os
import secrets
import socket
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from race import require
from tests.replay import simulate

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def isolated_database(dsn):
    name = "replay_" + secrets.token_hex(10)
    identifier = sql.Identifier(name)
    # Observe from a different database so polling doesn't count as client activity.
    with psycopg.connect(dsn, autocommit=True) as control:
        control.execute(sql.SQL("CREATE DATABASE {}").format(identifier))
        try:

            def sessions():
                row = control.execute(
                    "SELECT sessions FROM pg_stat_database WHERE datname=%s", (name,)
                ).fetchone()
                return row[0]

            yield make_conninfo(dsn, dbname=name), sessions
        finally:
            # Only ever drop the randomly named database created by this invocation.
            control.execute(sql.SQL("DROP DATABASE {}").format(identifier))


def wait_ready(server):
    http = build_opener(ProxyHandler({}))
    deadline = monotonic() + 45
    while monotonic() < deadline and server.poll() is None:
        try:
            with http.open("http://127.0.0.1:8000/health", timeout=3) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            sleep(0.2)
    raise RuntimeError("API did not become ready")


def measure(folder, dsn):
    version = (folder / "VERSION").read_text().strip()
    print(f"StockHold {version}", flush=True)
    with isolated_database(dsn) as (target, sessions):
        key = secrets.token_hex(32)
        env = os.environ | {
            "DATABASE_URL": target,
            "STOCKHOLD_OPERATOR_KEY": key,
            "STOCKHOLD_VIEWER_KEY": secrets.token_hex(32),
        }
        env.pop("PYTHONPATH", None)
        subprocess.run(
            [sys.executable, "-m", "stockhold.database"], cwd=folder, env=env, check=True
        )
        command = [
            sys.executable,
            "-m",
            "uvicorn",
            "stockhold.api:from_env",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
            "--workers",
            "2",
            "--log-level",
            "warning",
            "--no-proxy-headers",
        ]
        with subprocess.Popen(command, cwd=folder, env=env) as server:
            try:
                wait_ready(server)
                # PostgreSQL publishes cumulative stats asynchronously, usually once a second.
                sleep(2)
                start = sessions()
                for _ in range(2):
                    simulate(key)
                sleep(2)
                delta = sessions() - start
                print(f"New database sessions during both runs: {delta}", flush=True)
                return delta
            finally:
                server.terminate()
                server.wait(timeout=20)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="StockHold 1.1.0 source directory")
    args = parser.parse_args()
    reference = args.reference.resolve()
    require((reference / "VERSION").read_text().strip() == "1.1.0", "Expected 1.1.0")
    dsn = os.environ["STOCKHOLD_TEST_DSN"]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 8000))
    before = measure(reference, dsn)
    after = measure(ROOT, dsn)
    require(before > after >= 0, "Expected fewer new connections with the pool")
    print(f"Observed new PostgreSQL sessions: {before} -> {after}")


if __name__ == "__main__":
    main()
