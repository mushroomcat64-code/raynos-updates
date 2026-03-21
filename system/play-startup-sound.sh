#!/usr/bin/env bash
# RaynOS Startup Sound Player — uses PS2 startup sound by default
CFG="$HOME/.config/raynos/settings.json"
DEFAULT_SOUND="/usr/share/raynos/assets/sounds/startup.mp3"
sleep 1
if [ -f "$CFG" ]; then
    CUSTOM=$(python3 -c "import json;c=json.load(open('$CFG'));print(c.get('startup_sound',''))" 2>/dev/null || echo "")
    [ -n "$CUSTOM" ] && [ -f "$CUSTOM" ] && SOUND="$CUSTOM" || SOUND="$DEFAULT_SOUND"
else
    SOUND="$DEFAULT_SOUND"
fi
[ -f "$SOUND" ] || exit 0
if command -v mpg123 &>/dev/null && [[ "$SOUND" == *.mp3 ]]; then
    mpg123 -q "$SOUND" 2>/dev/null &
elif command -v ffplay &>/dev/null; then
    ffplay -nodisp -autoexit -loglevel quiet "$SOUND" 2>/dev/null &
elif command -v paplay &>/dev/null; then
    paplay "$SOUND" 2>/dev/null &
fi
