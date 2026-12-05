#!/usr/bin/env bash

set -uo pipefail

SCENARIO="${1:?Indiquer le scenario}"
RUN_ID="$(date -u +%Y%m%dT%H%M%S)"
NAMESPACE="urban-mobility"

K=(sudo k3s kubectl -n "$NAMESPACE")

echo "=========================================="
echo "CASSANDRA CONSISTENCY TESTS"
echo "Scenario: $SCENARIO"
echo "Run ID: $RUN_ID"
echo "Date UTC: $(date -u)"
echo "Replication Factor: 3"
echo "=========================================="

"${K[@]}" get pods -l app=cassandra -o wide

"${K[@]}" exec cassandra-0 -- \
    nodetool status urban_mobility

run_cql() {
    local query="$1"
    local expected="${2:-}"
    local output
    local rc

    echo "CQL: $query"

    output=$("${K[@]}" exec cassandra-0 -- \
        cqlsh -e "$query" 2>&1)
    rc=$?

    printf '%s\n' "$output"
    echo "Exit code: $rc"

    if grep -Eqi 'Unavailable|Cannot achieve consistency' <<< "$output"; then
        echo "RESULT: UNAVAILABLE"

    elif [ "$rc" -ne 0 ] || \
         grep -Eqi 'SyntaxException|WriteTimeout|ReadTimeout|WriteFailure|ReadFailure|Error|Exception' <<< "$output"; then
        echo "RESULT: ERROR"

    elif [ -n "$expected" ] && \
         ! grep -Fq "$expected" <<< "$output"; then
        echo "RESULT: VALUE_NOT_FOUND"

    else
        echo "RESULT: SUCCESS"
    fi

    echo "------------------------------------------"
}

for CL in ONE QUORUM ALL; do
    TEST_ID="${SCENARIO}-${RUN_ID}-${CL}"

    echo
    echo "===== WRITE AT $CL ====="

    run_cql "CONSISTENCY $CL; INSERT INTO urban_mobility.consistency_tests (test_id, scenario, value, written_at) VALUES ('$TEST_ID', '$SCENARIO', 'write-$CL', toTimestamp(now()));"

    echo "===== READ AT $CL ====="

    run_cql "CONSISTENCY $CL; SELECT * FROM urban_mobility.consistency_tests WHERE test_id = '$TEST_ID';" "write-$CL"

    echo "===== READ EXISTING BASELINE AT $CL ====="

    run_cql "CONSISTENCY $CL; SELECT * FROM urban_mobility.consistency_tests WHERE test_id = 'baseline-reference';" "reference-data"
done

echo "END OF SCENARIO: $SCENARIO"
