#!/bin/sh
# A pasted login-shell command has $0=-zsh, not the launcher's path.
meridian_start() {
    case "$1" in
        */Start-Meridian.command) app_dir=${1%/*} ;;
        Start-Meridian.command) app_dir=. ;;
        *) app_dir="$HOME/Documents/Codex/2026-12-17/logan-ponik-portfolio-redesign-handoff-goal/feint/meridian" ;;
    esac
    if [ ! -f "$app_dir/app.py" ]; then
        printf '%s\n' "Cannot find Meridian in $app_dir. Open Start-Meridian.command from the project folder." >&2
        return 1
    fi
    python3 "$app_dir/app.py" --serve --open
}
meridian_start "$0"
