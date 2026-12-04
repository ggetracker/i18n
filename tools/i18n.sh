#!/usr/bin/env bash
# =============================================================================
# i18n.sh - GGE Tracker translation toolchain
#
# Entry point for all translation management tasks.
# Can be run from the project root or from the tools/ directory.
#
# Usage:
#   bash tools/i18n.sh <command> [arguments]
#
# Commands:
#   init    <lang-code>            Scaffold a new <lang>.json from GGE game data
#   fill    <lang-code>            Fill the empty values the game already translates
#   missing <lang-code>            List the empty values, with fr/en, as JSON
#   merge   <lang-code> <file>     Write a translated 'missing' list back
#   sync    <gge-key> <local-key>  Pull a GGE in-game key into all language files
#   sheet   <lang> <start> <count> fr/en/<lang> side by side as JSON lines, in-game keys flagged, frontend usage as ctx
#   context <key>... | --unused  Where a key is used in the frontend (file:line, role, code, nearby keys)
#   batch   <lang> [--base <ref>]  Write .review/<lang>.batch.jsonl: keys new or changed in fr.json since <ref>, to review
#   lint    <lang> [key...]        Flag glossary and register drift (tools/data/review-rules.json)
#   apply   <lang> <edits.json>    Write reviewed values back, refusing locked keys and placeholder changes
#   check                          Validate all .json files against fr.json
#   sort                           Sort all .json keys alphabetically (in-place)
#
# Examples:
#   bash tools/i18n.sh init es
#   bash tools/i18n.sh missing es > todo.json
#   bash tools/i18n.sh merge es todo.json
#   bash tools/i18n.sh sync dialog_inbox_sender Sender
#   bash tools/i18n.sh check
#   bash tools/i18n.sh sort
#
# Requirements: curl, jq
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$SCRIPT_DIR/bin"
export PYTHONDONTWRITEBYTECODE=1

case "${1:-}" in
    init)    "$BIN/init-language.sh"        "${@:2}" ;;
    fill)    "$BIN/fill-from-game.sh"       "${@:2}" ;;
    missing) "$BIN/missing-keys.sh"         "${@:2}" ;;
    merge)   "$BIN/merge-translations.sh"   "${@:2}" ;;
    sync)    "$BIN/sync-gge-key.sh"         "${@:2}" ;;
    sheet)   python3 "$BIN/review-sheet.py" "${@:2}" ;;
    context) python3 "$BIN/key_context.py"  "${@:2}" ;;
    batch)   python3 "$BIN/review-batch.py" "${@:2}" ;;
    lint)    python3 "$BIN/review-lint.py"  "${@:2}" ;;
    apply)   python3 "$BIN/apply-edits.py"  "${@:2}" && "$BIN/check-translations.sh" | tail -1 ;;
    check)   "$BIN/check-translations.sh"            ;;
    sort)    "$BIN/sort-keys.sh"                     ;;
    *)
        echo "Usage: $(basename "$0") {init|fill|missing|merge|sync|sheet|context|batch|lint|apply|check|sort}"
        echo "Run 'bash tools/i18n.sh <command>' with no arguments for per-command help."
        exit 1
        ;;
esac
