#!/bin/zsh
set -eu
export PYTHONDONTWRITEBYTECODE=1
script_dir="${0:A:h}"
exec "${EPUB_PYTHON:-python3}" "$script_dir/pipeline.py" "$@"
