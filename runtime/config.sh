#!/usr/bin/env bash

validate_config() {
    if [[ -n ${VNC_PASSWORD_FILE:-} ]]; then
        if [[ -n ${VNC_PASSWORD:-} ]]; then
            echo 'Set only one of VNC_PASSWORD or VNC_PASSWORD_FILE.' >&2
            return 2
        fi
        if [[ ! -r $VNC_PASSWORD_FILE ]]; then
            echo 'VNC_PASSWORD_FILE is not readable by UID 10001.' >&2
            return 2
        fi
        VNC_PASSWORD=$(cat -- "$VNC_PASSWORD_FILE")
    fi
    if ! (export LC_ALL=C; [[ ${VNC_PASSWORD:-} =~ ^[[:print:]]{6,8}$ ]]); then
        echo 'VNC_PASSWORD must contain 6-8 printable ASCII characters.' >&2
        return 2
    fi
    SCREEN_SIZE=${SCREEN_SIZE:-1440x900}
    if [[ ! $SCREEN_SIZE =~ ^([1-9][0-9]{2,3})x([1-9][0-9]{2,3})$ ]]; then
        echo 'SCREEN_SIZE must be WIDTHxHEIGHT, for example 1440x900.' >&2
        return 2
    fi
    local width=${BASH_REMATCH[1]} height=${BASH_REMATCH[2]}
    if (( width < 800 || width > 7680 || height < 600 || height > 4320 )); then
        echo 'SCREEN_SIZE range: 800x600 through 7680x4320.' >&2
        return 2
    fi
    export SCREEN_SIZE
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    validate_config
fi
