#!/usr/bin/env bash

set -uo pipefail

K=(sudo k3s kubectl -n urban-mobility)
RUN_ID="$(date -u +%Y%m%dT%H%M%S)"

echo "===== SCENARIO 5: CONSISTENCY MATRIX ====="
date -u
echo "Replication Factor: 3"

"${K[@]}" exec cassandra-0 -- \
    nodetool status urban_mobility

run_cql() {
    local node="$1"
    local query="$2"
    local expected="${3:-}"
    local output
    local rc

    echo "Coordinator: $node"
    echo "CQL: $query"

    output=$("${K[@]}" exec "$node" -- \
        cqlsh -e "$query" 2>&1)
    rc=$?

    printf '%s\n' "$output"
    echo "Exit code: $rc"

    if grep -Eqi 'Cannot achieve consistency|Unavailable exception' <<< "$output"; then
        echo "RESULT: UNAVAILABLE"
        return 1
    elif [ "$rc" -ne 0 ] || \
         grep -Eqi 'Error|Exception|Timeout' <<< "$output"; then
        echo "RESULT: ERROR"
        return 1
    elif [ -n "$expected" ] && \
         ! grep -Fq "$expected" <<< "$output"; then
        echo "RESULT: VALUE_NOT_FOUND"
        return 1
    else
        echo "RESULT: SUCCESS"
        return 0
    fi
}

echo "===== RECOVERY OF ONE WRITE ====="

for R in ONE QUORUM ALL; do
    echo "READ LEVEL: $R"

    run_cql cassandra-2 \
        "CONSISTENCY $R; SELECT * FROM urban_mobility.consistency_tests WHERE test_id = 'scenario5-one-outage';" \
        "written-with-one-node"
done

echo "===== WRITE/READ MATRIX ====="

for W in ONE QUORUM ALL; do

    TEST_ID="matrix-${RUN_ID}-${W}"
    VALUE="matrix-value-${W}"

    echo "===== WRITE AT $W ====="

    if ! run_cql cassandra-0 \
        "CONSISTENCY $W; INSERT INTO urban_mobility.consistency_tests (test_id, scenario, value, written_at) VALUES ('$TEST_ID', 'scenario5', '$VALUE', toTimestamp(now()));"; then

        echo "Skipping reads after failed write"
        continue
    fi

    for R in ONE QUORUM ALL; do

        echo "===== MATRIX W=$W R=$R ====="

        run_cql cassandra-1 \
            "CONSISTENCY $R; SELECT * FROM urban_mobility.consistency_tests WHERE test_id = '$TEST_ID';" \
            "$VALUE"

    done
done

echo "===== END OF SCENARIO 5 ====="
