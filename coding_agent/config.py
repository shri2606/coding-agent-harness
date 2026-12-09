"""Settings: real environment variables, then .env, then ~/.coding_agent/env.

Config follows the project; state follows the user. The key, the model and the
endpoint are things you want per-project, so the project's own .env is read
first and the file in your home directory is the fallback that keeps the
installed command working in repos that have none.

`setdefault` does the whole job: a real environment variable beats both files,
and the first file read beats the second. Precedence falls out of the loop
order - shell, then project, then home - with no extra logic.
"""

import os
from pathlib import Path

ENV_FILES = (Path.cwd() / ".env", Path.home() / ".coding_agent" / "env")

for env_file in ENV_FILES:
    if not env_file.exists():
        continue
    for line in env_file.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())

BASE_URL = os.environ["BASE_URL"]
API_KEY = os.environ["API_KEY"]
MODEL = os.environ.get("MODEL", "deepseek/deepseek-v4-flash")
