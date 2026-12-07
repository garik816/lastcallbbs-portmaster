#!/bin/bash
# Перевірка пристрою та бібліотек для сеансу PortMaster або SSH.

portdir=$(cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
printf 'Версія порту %s\n' "$(cat "$portdir/version.txt")"
date -Is 2>/dev/null || date
uname -a
if [ -r /proc/device-tree/model ]; then
    printf 'Пристрій '; tr -d '\000' </proc/device-tree/model; printf '\n'
fi
cat /etc/os-release 2>/dev/null
grep -E '^(MemTotal|MemAvailable|SwapTotal):' /proc/meminfo
printf '\nГрафічні пристрої та режими DRM\n'
ls -l /dev/dri /dev/mali* /dev/uinput 2>/dev/null
for node in /sys/class/drm/card*/device/driver /sys/class/misc/mali*/device/driver; do
    if [ -L "$node" ]; then printf '%s → %s\n' "$node" "$(readlink -f "$node")"; fi
done
for node in /sys/class/drm/card*-*/status /sys/class/drm/card*-*/modes; do
    if [ -r "$node" ]; then printf '%s\n' "$node"; cat "$node"; fi
done
printf 'DISPLAY=%s WAYLAND_DISPLAY=%s SDL_VIDEODRIVER=%s\n' \
    "${DISPLAY:-}" "${WAYLAND_DISPLAY:-}" "${SDL_VIDEODRIVER:-}"
for pm in "${controlfolder:-/nonexistent}" "$portdir/../PortMaster" \
    /opt/system/Tools/PortMaster /opt/tools/PortMaster /roms/ports/PortMaster /roms2/ports/PortMaster; do
    if [ -r "$pm/version" ]; then
        printf 'PortMaster %s (%s)\n' "$(cat "$pm/version")" "$pm"
        ls -l "$pm/libs/mono-6.12.0.122-aarch64.squashfs" 2>/dev/null
        break
    fi
done

case ${1:-} in
    --graphics) python3 "$portdir/probe.py" --graphics "${@:2}" ;;
    *) python3 "$portdir/probe.py" ;;
esac
