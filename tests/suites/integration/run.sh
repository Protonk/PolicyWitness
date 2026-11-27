#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
source "${ROOT_DIR}/tests/lib/testlib.sh"

test_begin "integration" "cli.integration"

export PW_INTEGRATION=1

LOG_PATH="${PW_TEST_ARTIFACTS}/cargo-test-integration.log"

test_step "cargo_test_integration" "cargo test --test cli_contract"
set +e
env -u PW_BUILD_CONTRACT cargo test --manifest-path "${ROOT_DIR}/controller/Cargo.toml" --test cli_contract >"${LOG_PATH}" 2>&1
status=$?
set -e

if [[ ${status} -ne 0 ]]; then
  test_fail "cargo test --test cli_contract failed" "{\"log_path\":\"${LOG_PATH}\"}"
fi

test_step "timeout_cards" "compare the card defaults with the client argv, transport capture and direct client fallback"
test_check_python "${PW_TEST_ARTIFACTS}/timeout-cards.log" "timeout card differs from its client invocation" \
  "${ROOT_DIR}/tests/suites/integration/timeout_cards.py" "${PW_APP_DIR}" "${PW_TEST_ARTIFACTS}/timeouts"

test_pass "integration tests ok" "{\"log_path\":\"${LOG_PATH}\"}"
