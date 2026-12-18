#!/bin/sh
app_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
exec python3 "$app_dir/app.py" --serve --open
