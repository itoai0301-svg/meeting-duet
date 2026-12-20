#!/bin/sh
set -eu
network=$(docker network create --internal "duet-test-$$")
trap 'docker network rm "$network" >/dev/null' EXIT
docker run --network "$network" --rm -i --init --shm-size=1g meeting-duet python - < check_rtc.py
