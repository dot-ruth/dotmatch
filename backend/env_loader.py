"""Load backend/.env into the process environment for local development.

The file is optional and never overrides real environment variables, so deployed
environments keep configuring keys through their platform's env mechanism.
"""

import os
from pathlib import Path


def parse_env_file(content: str) -> dict[str, str]:
    """Parse KEY=VALUE lines, ignoring comments and stripping matching quotes."""
    parsed: dict[str, str] = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        parsed[key] = value
    return parsed


def load_env_file(path: Path | None = None) -> int:
    """Set missing environment variables from the env file; return how many were set."""
    target = path if path is not None else Path(__file__).resolve().parent / ".env"
    try:
        content = target.read_text(encoding="utf-8")
    except OSError:
        return 0

    loaded = 0
    for key, value in parse_env_file(content).items():
        if value and key not in os.environ:
            os.environ[key] = value
            loaded += 1
    return loaded


load_env_file()
