#!/bin/bash
# PORTMASTER: lastcallbbs.zip, Last Call BBS.sh

base=$(cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
port="$base/lastcallbbs"
mode=${1:-}
if [ "$mode" = --diagnose ]; then
    shift
    exec bash "$port/diagnose.bash" "$@"
fi
case "$mode" in
    --check|--ssh) shift ;;
    *) mode=menu ;;
esac

exec 9>"$port/.launch.lock" || exit 1
if ! flock -n 9; then
    printf 'Last Call BBS вже запущено.\n' >&2
    exit 1
fi
exec > >(tee "$port/log.txt" 9>&-) 2>&1

session=
mounted=no
game_pid=
input_pid=
privilege=()
cleanup() {
    local rc=$?
    trap - EXIT
    if [ -n "$game_pid" ]; then kill "$game_pid" 2>/dev/null; wait "$game_pid" 2>/dev/null; fi
    if [ -n "$input_pid" ]; then kill "$input_pid" 2>/dev/null; wait "$input_pid" 2>/dev/null; fi
    if [ "$mounted" = yes ] && ! "${privilege[@]}" umount "$session/mono"; then
        printf 'Не вдалося відмонтувати %s\n' "$session/mono"
    elif [ -n "$session" ]; then
        rm -rf -- "$session"
    fi
    if [ "$mode" = menu ] && declare -F pm_finish >/dev/null; then pm_finish; fi
    printf 'Код завершення launcher %s\n' "$rc"
    exit "$rc"
}

fail() {
    printf 'Помилка: %s\n' "$*" >&2
    if [ "$mode" = menu ] && declare -F pm_show_error >/dev/null; then pm_show_error "$*"; fi
    exit 1
}

runtime=mono-6.12.0.122-aarch64.squashfs
pm_candidates=("${controlfolder:-/nonexistent}" /opt/system/Tools/PortMaster /opt/tools/PortMaster
    "${XDG_DATA_HOME:-$HOME/.local/share}/PortMaster" "$base/PortMaster"
    /roms/ports/PortMaster /roms2/ports/PortMaster /storage/roms/ports/PortMaster)
for candidate in "${pm_candidates[@]}"; do
    if [ -r "$candidate/control.txt" ]; then controlfolder=$candidate; break; fi
done
export controlfolder
[[ -r ${controlfolder:-}/control.txt ]] || fail 'Не знайдено PortMaster control.txt.'
source "$controlfolder/control.txt" || fail 'Не вдалося ініціалізувати PortMaster.'
if [[ -r $controlfolder/mod_${CFW_NAME:-}.txt ]]; then source "$controlfolder/mod_${CFW_NAME}.txt"; fi
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
read -r -a privilege <<< "${ESUDO:-}"

bash "$port/diagnose.bash" || fail 'Не вдалося завантажити обов’язкові ARM64-бібліотеки. Перегляньте log.txt.'
[[ $(uname -m) = aarch64 ]] || fail 'Потрібна 64-бітна прошивка ARM (aarch64).'
[[ -r $controlfolder/libs/$runtime ]] || fail "Додайте $runtime до $controlfolder/libs/."

if [ "$mode" = menu ] && declare -F pm_message >/dev/null; then
    pm_message 'Last Call BBS · перевірка файлів гри. Перше встановлення може тривати кілька хвилин.'
fi
install_progress() {
    local line
    while IFS= read -r line; do
        printf '%s\n' "$line" >&2
        if [[ $mode = menu && $line = Розпаковано* && -n ${PM_PIPE:-} && -e $PM_PIPE ]] \
            && declare -F PortMasterDialog >/dev/null; then
            PortMasterDialog message "$line" >/dev/null
        fi
    done
}
source_game=$(python3 "$port/install-gog.py" "$port" 2> >(install_progress)) \
    || fail 'Не вдалося підготувати файли гри. Перегляньте log.txt.'
printf 'Файли гри %s\n' "$source_game"

session=$(mktemp -d /tmp/lastcallbbs.XXXXXX) || fail 'Не вдалося створити тимчасовий каталог.'
mkdir -p "$session/mono" "$session/game" "$port/savedata/Desktop" || fail 'Не вдалося підготувати каталоги.'
"${privilege[@]}" mount -t squashfs -o loop,ro "$controlfolder/libs/$runtime" "$session/mono" || fail 'Не вдалося змонтувати Mono.'
mounted=yes
mono="$session/mono/bin/mono"
export LD_LIBRARY_PATH="$session/mono/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
"$mono" --version || fail 'Mono не запускається.'
if command -v ldd >/dev/null; then ldd "$mono"; fi

cd "$session/game" || fail 'Не вдалося відкрити робочий каталог.'
cp -- "$source_game/LastCallBBS.exe.config" . || fail 'Не вдалося скопіювати конфігурацію Mono.'
for name in Ionic.Zip.Reduced.dll System.Speech.dll Steamworks.NET.dll webcache.zip; do
    if [[ -e $source_game/$name ]]; then ln -s "$source_game/$name" . || fail "Не вдалося під’єднати $name."; fi
done

graphics=${LCBBS_GRAPHICS:-gles}
case "$graphics" in
    gles)
        mkdir -p Content/shaders || fail 'Не вдалося підготувати каталог шейдерів.'
        for entry in "$source_game/Content/"*; do
            if [[ ${entry##*/} != shaders ]]; then ln -s "$entry" Content/ || fail "Не вдалося під’єднати $entry."; fi
        done
        for entry in "$source_game/Content/shaders/"*; do
            case ${entry##*/} in
                PSHeader.glsl|VSHeader.glsl)
                    grep -q '^#version 330 core' "$entry" || fail "Невідомий формат шейдера ${entry##*/}."
                    { printf '#version 320 es\nprecision highp float;\nprecision highp int;\n'; tail -n +2 "$entry"; } > "Content/shaders/${entry##*/}" || fail 'Не вдалося адаптувати GLSL.'
                    ;;
                *) ln -s "$entry" Content/shaders/ || fail "Не вдалося під’єднати $entry." ;;
            esac
        done
        ;;
    desktop) ln -s "$source_game/Content" . || fail 'Не вдалося під’єднати Content.' ;;
    *) fail 'LCBBS_GRAPHICS має бути gles або desktop.' ;;
esac
compiler="$session/mono/lib/mono/4.5/mcs.exe"
cecil="$session/mono/lib/mono/gac/Mono.Cecil/0.11.1.0__0738eb9f132ed756/Mono.Cecil.dll"
"$mono" "$compiler" -target:library -out:GraphicsBridge.dll "$port/GraphicsBridge.cs" "$port/AudioBridge.cs" \
    || fail 'Не вдалося зібрати модуль графіки й звуку.'
"$mono" "$compiler" -r:"$cecil" -out:"$session/patch.exe" "$port/RendererPatch.cs" \
    || fail 'Не вдалося зібрати адаптер гри.'
MONO_PATH="${cecil%/*}" "$mono" "$session/patch.exe" "$source_game/LastCallBBS.exe" GraphicsBridge.dll LastCallBBS.exe "$graphics" \
    || fail 'Не вдалося підготувати графіку цієї версії гри. Перегляньте log.txt.'
printf 'Графічний режим %s\n' "$graphics"
if [ "$mode" = --check ]; then
    printf 'Встановлення, робочий каталог і запуск Mono перевірено.\n'
    exit 0
fi

if [ "$mode" = menu ]; then
    if declare -F get_controls >/dev/null; then get_controls; fi
    export SDL_GAMECONTROLLERCONFIG="${sdl_controllerconfig:-}"
    if [ -n "${GPTOKEYB2:-}" ]; then
        $GPTOKEYB2 "mono" -c "$port/controls.ini" 9>&- &
        input_pid=$!
    elif [ -n "${GPTOKEYB:-}" ]; then
        $GPTOKEYB "mono" -c "$port/controls.gptk" textinput 9>&- &
        input_pid=$!
    fi
    if declare -F pm_platform_helper >/dev/null; then pm_platform_helper "$mono"; fi
fi

export XDG_DATA_HOME="$port/savedata" LANG="${LANG:-C.UTF-8}"
unset MONO_PATH MONO_ENV_OPTIONS
export MONO_LOG_LEVEL="${MONO_LOG_LEVEL:-warning}" MONO_LOG_MASK="${MONO_LOG_MASK:-dll}"
export SDL_NO_SIGNAL_HANDLERS=1
if [ -n "${LCBBS_AUDIO_DRIVER:-}" ]; then
    export SDL_AUDIODRIVER="$LCBBS_AUDIO_DRIVER"
elif [[ ${CFW_NAME:-} = UnofficialOS && ${SDL_AUDIODRIVER:-pulseaudio} = pulseaudio ]]; then
    # На перевіреній збірці UnofficialOS ініціалізація PulseAudio через SDL зависає.
    export SDL_AUDIODRIVER=alsa
fi
mono_arguments=()
if [ -n "${LCBBS_MONO_TRACE:-}" ]; then mono_arguments+=("--trace=$LCBBS_MONO_TRACE"); fi
if [ "${LCBBS_MONO_INTERPRET:-0}" = 1 ]; then mono_arguments+=(--interp); fi
debugger=()
if [ "${LCBBS_GDB:-0}" = 1 ]; then
    debugger=(gdb -nx -batch -ex 'handle SIG35 SIG36 SIG37 SIGPWR SIGXCPU nostop noprint pass' -ex run -ex 'thread apply all bt 12' --args)
fi
printf 'Запуск гри через ARM64 Mono\n'
"${debugger[@]}" "$mono" "${mono_arguments[@]}" LastCallBBS.exe "$@" 9>&- &
game_pid=$!
wait "$game_pid"
rc=$?
game_pid=
printf 'Код завершення гри %s\n' "$rc"
exit "$rc"
