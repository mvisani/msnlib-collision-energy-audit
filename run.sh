#!/usr/bin/env bash
# Compile check_collision_energy.cs against Thermo RawFileReader (shipped in the
# ThermoRawFileParser biocontainer, which also provides mono/mcs) and run it on
# every .raw in DATA_DIR. Output: one TSV line per file, or one per HCD scan
# with --scans (./run.sh DATA_DIR --scans).
set -euo pipefail
DATA_DIR=$(realpath "${1:-data}")
HERE=$(cd "$(dirname "$0")" && pwd)
IMAGE=quay.io/biocontainers/thermorawfileparser:1.4.5--ha8f3691_0
docker run --rm -v "$DATA_DIR":/data -v "$HERE":/src:ro -w /data "$IMAGE" sh -c '
  NS=$(find / -name netstandard.dll -path "*Facades*" 2>/dev/null | head -1)
  mcs -r:"$NS" -r:/usr/local/bin/ThermoFisher.CommonCore.Data.dll \
      -r:/usr/local/bin/ThermoFisher.CommonCore.RawFileReader.dll \
      -out:/tmp/check.exe /src/check_collision_energy.cs >&2
  MONO_PATH=/usr/local/bin mono /tmp/check.exe "$@" *.raw' sh "${@:2}"
