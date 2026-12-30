#!/usr/bin/env bash
# The same extension checks run with the released SDK or a tested candidate wheel.
set -euo pipefail

sdk=${1:-hanafubuki-extension==0.4.77}
python -m pip install -r requirements.txt pytest ruff "$sdk" "sd-webui-all-in-one @ git+https://github.com/licyk/sd-webui-all-in-one.git@1ccc0b2fca460a5d6a9f1eded9daaa756806a0c6"
python -c 'from importlib.metadata import version; assert version("hanafubuki-extension") == "0.4.77"'
bun install --cwd web --frozen-lockfile
bun run --cwd web test
bun run --cwd web build
python scripts/check_frame_keys.py
ruff check .
ruff format --check .
python -m pytest -q
python scripts/package.py
