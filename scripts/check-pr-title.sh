#!/usr/bin/env bash
# Fail unless a title is a Conventional Commit with a type this project allows, spelled right.
# CI:   TITLE='feat(api): add lookup' uv run bash scripts/check-pr-title.sh
# Hook: uv run bash scripts/check-pr-title.sh <commit-msg-file>  (pre-commit commit-msg stage)
# Needs codespell on PATH; uv run puts the project's locked copy there.
set -euo pipefail

TYPES="feat fix docs style refactor perf test build ci chore revert"
PATTERN="^(${TYPES// /|})(\([A-Za-z0-9._/-]+\))?!?: [^[:space:]]"
# Git writes these for fixups, reverts and merges, so the hook passes them; they never reach main
# as a squash title, and CI checks every PR title strictly, so reword a Revert "..." title to revert: ...
GENERATED="^(fixup! |squash! |amend! |Revert \"|Reapply \"|Merge (branch|branches|remote-tracking branch|tag|commit) '|Merge pull request #)"
# git commit -v appends the staged diff below this line, after any comment character
SCISSORS=' -{24} >8 -{24}$'

escape_data() {
    local value=${1//%/%25}
    value=${value//$'\r'/%0D}
    printf '%s' "${value//$'\n'/%0A}"
}

# A workflow command on stdout annotates the PR's checks page; a property also escapes : and ,
annotate() {
    if [[ ${GITHUB_ACTIONS:-} == true ]]; then
        local title
        title=$(escape_data "$1")
        title=${title//:/%3A}
        echo "::error title=${title//,/%2C}::$(escape_data "$2")"
    fi
}

# Git runs commit-msg before its own cleanup, so cut the -v diff and apply that cleanup first.
# commit.cleanup=whitespace or scissors keeps comment lines and verbatim keeps everything.
# Unset (git's default) strips comments only when an editor ran, which a hook can't see
clean_message() {
    local mode line kept=""
    mode=$(git config commit.cleanup || true)
    if [[ $mode == verbatim ]]; then
        cat "$1"
        return
    fi
    while IFS= read -r line || [[ -n $line ]]; do
        if [[ $line =~ $SCISSORS ]]; then
            break
        fi
        kept+="$line"$'\n'
    done <"$1"
    if [[ $mode == whitespace || $mode == scissors ]]; then
        printf '%s' "$kept" | git stripspace
    else
        printf '%s' "$kept" | git stripspace --strip-comments
    fi
}

check_spelling() {
    local typos
    if ! command -v codespell >/dev/null; then
        echo "❌ codespell not found: run this script with uv run" >&2
        return 1
    fi
    if typos=$(printf '%s\n' "$1" | codespell - 2>&1); then
        return 0
    fi
    annotate "Spelling" "$typos"
    echo "❌ spelling errors:" >&2
    printf '%s\n' "$typos" >&2
    return 1
}

main() {
    local text title
    if [[ $# -gt 0 ]]; then
        if [[ ! -r $1 ]]; then
            echo "❌ cannot read commit message file: $1" >&2
            return 1
        fi
        text=$(clean_message "$1")
        title=${text%%$'\n'*}
        if [[ $title =~ $GENERATED ]]; then
            return 0
        fi
    else
        title=${TITLE:-}
        text=$title
    fi
    if [[ ! $title =~ $PATTERN ]]; then
        local expected="Expected <type>[(scope)][!]: <description>, type one of: $TYPES"
        annotate "Not a Conventional Commit" "'$title'. $expected"
        echo "❌ not a Conventional Commit title: '$title'" >&2
        echo "   $expected" >&2
        return 1
    fi
    check_spelling "$text" || return 1
    echo "✅ $title"
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    main "$@"
fi
