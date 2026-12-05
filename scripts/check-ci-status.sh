#!/usr/bin/env bash
# Fail unless every job in NEEDS, the workflow's toJSON(needs), succeeded or was skipped.
# Usage: NEEDS='{"quality":{"result":"success"}}' bash scripts/check-ci-status.sh
set -euo pipefail

escape_data() {
    local value=${1//%/%25}
    value=${value//$'\r'/%0D}
    printf '%s' "${value//$'\n'/%0A}"
}

# A workflow command on stdout annotates the run's checks page; a property also escapes : and ,
annotate() {
    if [[ ${GITHUB_ACTIONS:-} == true ]]; then
        local title
        title=$(escape_data "$1")
        title=${title//:/%3A}
        echo "::error title=${title//,/%2C}::$(escape_data "$2")"
    fi
}

main() {
    local results="" job result failed=0
    # Fail closed: unreadable or empty input must not pass as "nothing failed".
    # jq reads empty input as no values and exits 0, hence the -z check
    if [[ -z ${NEEDS:-} ]] || ! results=$(jq -r 'if type == "object" and length > 0
            then to_entries[] | [.key, .value.result // "missing"] | @tsv
            else error("expected a non-empty object") end' <<<"$NEEDS" 2>&1); then
        annotate "Unreadable job results" "NEEDS must be a non-empty JSON object of job results: $results"
        echo "❌ NEEDS must be a non-empty JSON object of job results: $results" >&2
        return 1
    fi
    while IFS=$'\t' read -r job result; do
        case $result in
        success) echo "✅ $job passed" ;;
        skipped) echo "⏭️ $job skipped" ;;
        *)
            annotate "Job $job failed" "$job finished with result: $result"
            echo "❌ $job failed (result: $result)"
            failed=1
            ;;
        esac
    done <<<"$results"
    return "$failed"
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    main "$@"
fi
