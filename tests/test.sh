#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
CANDIDATE_DIR="${1:-/workspace}"

write_reward() {
  local val="$1"
  if [[ -d "/logs/verifier" ]] || mkdir -p /logs/verifier 2>/dev/null; then
    echo "${val}" > /logs/verifier/reward.txt
  fi
}

if [[ ! -f "${CANDIDATE_DIR}/engine.py" ]]; then
  if [[ -f "${BENCH_ROOT}/solution/engine.py" && "${CANDIDATE_DIR}" == "/workspace" ]]; then
    CANDIDATE_DIR="${BENCH_ROOT}/solution"
  else
    echo "ERROR: engine.py not found in ${CANDIDATE_DIR}" >&2
    write_reward 0
    exit 1
  fi
fi

STARTER_DIR="${BENCH_ROOT}/starter"
if [[ ! -f "${STARTER_DIR}/test_base.py" ]]; then
  STARTER_DIR="${CANDIDATE_DIR}"
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT
cp "${CANDIDATE_DIR}/engine.py" "${TMP_DIR}/engine.py"
cp "${STARTER_DIR}/sample.json" "${TMP_DIR}/sample.json"
cp "${STARTER_DIR}/test_base.py" "${TMP_DIR}/test_base.py"

BASE_OK=0
if PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s "${TMP_DIR}" -p "test_base.py" -v; then
  BASE_OK=1
fi

HIDDEN_OK=0
if PYTHONDONTWRITEBYTECODE=1 python3 "${SCRIPT_DIR}/runner.py" --candidate "${CANDIDATE_DIR}"; then
  HIDDEN_OK=1
fi

if [[ "${BASE_OK}" -eq 1 && "${HIDDEN_OK}" -eq 1 ]]; then
  write_reward 1
  exit 0
else
  write_reward 0
  exit 1
fi
