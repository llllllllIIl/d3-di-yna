#!/bin/sh
# Restricted command for the dedicated Vacuula audio key. Never evaluate input.
export PATH=/proc/boot:/sbin:/bin:/usr/sbin:/usr/bin
export LD_LIBRARY_PATH=/proc/boot:/lib:/usr/lib:/lib/dll
umask 077
LOCK=/tmp/vacuula-audio.lock
WAV=/tmp/vacuula-audio-input.wav
PIDFILE=/tmp/vacuula-audio.pid
CANCEL=/tmp/vacuula-audio.cancel
valid_job() {
    [ "${#1}" -eq 32 ] || return 1
    case "$1" in *[!0-9a-f]*) return 1;; esac
}
is_cancelled() {
    [ -n "$JOB" ] && [ -f "$CANCEL" ] && [ "$(cat "$CANCEL")" = "$JOB" ]
}
case "$SSH_ORIGINAL_COMMAND" in
    status)
        [ -x /proc/boot/wave ] && [ -e /dev/snd/pcmC0D1p ] || exit 69
        if [ -f "$LOCK" ]; then echo 'd3-audio-v2 busy'; else echo 'd3-audio-v2 ready'; fi
        exit 0
        ;;
    stop|'stop '*)
        set -f
        set -- $SSH_ORIGINAL_COMMAND
        [ "$#" -le 2 ] || exit 64
        ACTIVE=$(cat "$LOCK" 2>/dev/null)
        JOB=${2:-$ACTIVE}
        if [ "$#" -eq 2 ]; then valid_job "$JOB" || exit 64; fi
        # A stop can arrive before the full WAV or even before the play connection.
        if valid_job "$JOB"; then echo "$JOB" > "$CANCEL" || exit 74; fi
        if [ "$JOB" = "$ACTIVE" ] && [ -f "$PIDFILE" ]; then
            AUDIO_PID=$(cat "$PIDFILE")
            case "$AUDIO_PID" in ''|*[!0-9]*) exit 65;; esac
            if pidin -p "$AUDIO_PID" ar 2>/dev/null | grep 'wave.*vacuula-audio-input.wav' >/dev/null; then
                kill "$AUDIO_PID" 2>/dev/null || true
            fi
        fi
        echo 'd3-audio-v1 stopped'
        exit 0
        ;;
    'play '*)
        set -f
        set -- $SSH_ORIGINAL_COMMAND
        [ "$1" = play ] || exit 64
        VOLUME=$2
        case "$VOLUME" in 0|[1-9]|[1-9][0-9]|100) ;; *) exit 64;; esac
        case "$#" in
            2) JOB=; EXPECTED= ;;
            4)
                EXPECTED=$3
                JOB=$4
                case "$EXPECTED" in ''|*[!0-9]*) exit 64;; esac
                [ "${#EXPECTED}" -le 7 ] && [ "$EXPECTED" -ge 46 ] && [ "$EXPECTED" -le 2646144 ] || exit 64
                valid_job "$JOB" || exit 64
                ;;
            *) exit 64;;
        esac
        ;;
    *) exit 64;;
esac

# QNX /tmp is the flat shared-memory filesystem; it cannot contain directories.
if ! ( set -C; echo "${JOB:-$$}" > "$LOCK" ) 2>/dev/null; then
    echo 'd3-audio-v1 busy'
    exit 75
fi
WAVE_PID=
WATCH_PID=
cleanup() {
    [ -n "$WATCH_PID" ] && kill "$WATCH_PID" 2>/dev/null
    [ -n "$WAVE_PID" ] && kill "$WAVE_PID" 2>/dev/null
    if is_cancelled; then rm -f "$CANCEL"; fi
    rm -f "$WAV" "$PIDFILE" "$LOCK"
}
trap 'cleanup' 0
trap 'exit 130' 1 2 15
if is_cancelled; then exit 130; fi
# This QNX shell lacks RLIMIT_FSIZE. Bound input in dd instead (maximum 4 MiB).
dd bs=1024 count=4096 of="$WAV" 2>/dev/null || exit 74
SIZE=$(ls -l "$WAV" | awk '{print $5}')
[ "$SIZE" -ge 46 ] && [ "$SIZE" -le 2646144 ] || exit 65
echo "d3-audio-v1 bytes=$SIZE"
if [ -n "$EXPECTED" ] && [ "$SIZE" -ne "$EXPECTED" ]; then exit 65; fi
if is_cancelled; then exit 130; fi
/proc/boot/wave -a 0:1 -p "$VOLUME" "$WAV" &
WAVE_PID=$!
echo "$WAVE_PID" > "$PIDFILE"
if is_cancelled; then kill "$WAVE_PID" 2>/dev/null; fi
# On QNX an orphaned long sleep keeps the SSH session open after wave exits.
# Poll in short sleeps so the watchdog cannot delay the next playback.
(
    LEFT=35
    while [ "$LEFT" -gt 0 ] && kill -0 "$WAVE_PID" 2>/dev/null; do
        sleep 1
        LEFT=$((LEFT - 1))
    done
    if [ "$LEFT" -eq 0 ] && pidin -p "$WAVE_PID" ar 2>/dev/null | grep 'wave.*vacuula-audio-input.wav' >/dev/null; then
        kill "$WAVE_PID" 2>/dev/null
    fi
) </dev/null >/dev/null 2>&1 &
WATCH_PID=$!
wait "$WAVE_PID"
RC=$?
WAVE_PID=
echo "d3-audio-v1 wave_exit=$RC"
exit "$RC"
