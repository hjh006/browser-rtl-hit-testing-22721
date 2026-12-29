# Environment & Reproducibility (`ENVIRONMENT.md`) — Order #22721 / Bid #93461

- **Runtime**: Python `3.12` (verified on Ubuntu 24.04 host Python `3.12.16` and offline `python:3.12-slim` Docker container).
- **Dependencies**: Python 3.12 standard library only (`stdlib_only = true`, `network = false`).
- **Offline Harbor Docker Verification**:
  ```bash
  docker build -t b6-22721:latest -f environment/Dockerfile .

  # Starter control (MUST FAIL with exit 1, reward 0):
  docker run --rm --network=none \
    -v "$PWD/tests:/tests:ro" \
    -v "$PWD/starter:/starter:ro" \
    b6-22721:latest bash /tests/test.sh /workspace

  # Solution control (MUST PASS with exit 0, reward 1):
  docker run --rm --network=none \
    -v "$PWD/tests:/tests:ro" \
    -v "$PWD/solution:/solution:ro" \
    -v "$PWD/starter:/starter:ro" \
    b6-22721:latest bash -c "bash /solution/solve.sh && bash /tests/test.sh /workspace && cat /logs/verifier/reward.txt"
  ```
- **Direct Linux Host Verification**:
  ```bash
  python3 verify.py --all --report-out evidence/report.json
  sha256sum -c SHA256SUMS
  ```
