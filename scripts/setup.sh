#!/bin/bash
# One-time setup on Linux / WSL: Harbor 0.25, click clone at the pinned commit, Docker check.
set -euo pipefail
cd "$(dirname "$0")/.."
BASE=cf19179e8e2fd54c601378cec9e0d21bb12b6fb1   # pallets/click tag 8.5.1

docker info >/dev/null 2>&1 || { echo "Docker is not running"; exit 1; }
command -v harbor >/dev/null || {
  if command -v uv >/dev/null; then uv tool install "harbor==0.25.*"; else pip install "harbor==0.25.*"; fi
}
harbor --version
python3 -c 'import sys; assert sys.version_info >= (3, 10), "python>=3.10 needed"'

if [ ! -d ../click/.git ]; then
  git clone -q https://github.com/pallets/click.git ../click
fi
git -C ../click fetch -q --tags origin
git -C ../click cat-file -e "$BASE^{commit}"
echo "ready: click @ $BASE"
