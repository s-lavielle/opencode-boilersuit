"""Sorties (rapport, synthèse, fichier d'état) — code déplacé de tools/project_context.py."""

# ============================================================
# Sorties
# ============================================================

import datetime
import os

STATE_COMPLETE = "complete"
STATE_INCOMPLETE = "incomplete"
STATE_ABSENT = "absent"
STATE_INVALID = "invalid"


def print_report(label, required, recommended):
    print("Contexte projet : %s" % label)
    print()

    for path, present in required:
        print("%s %s" % ("✓" if present else "✗", path))

    for path, present in recommended:
        print("%s %s" % ("✓" if present else "⚠", path))

    print()

    missing_required = [p for p, ok in required if not ok]
    missing_recommended = [p for p, ok in recommended if not ok]

    if missing_required:
        print("Contexte projet incomplet.")
    elif missing_recommended:
        print("Contexte projet valide avec avertissements.")
    else:
        print("Contexte projet complet.")


def print_summary(state, missing_required=None, error=None):
    markers = {
        STATE_COMPLETE: "✓ valide",
        STATE_INCOMPLETE: "⚠ incomplet",
        STATE_ABSENT: "✗ absent",
        STATE_INVALID: "✗ invalide",
    }

    print("Contexte projet :")
    print(markers[state])

    if state == STATE_INCOMPLETE:
        for path in missing_required or []:
            print("  - %s" % path)

    if state == STATE_INVALID and error:
        print("  %s" % error)


def write_status_file(path, state, project, missing_required, missing_recommended):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)

    generated_at = datetime.datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    content = "".join([
        "state=%s\n" % state,
        "project=%s\n" % project,
        "missing_required=%s\n" % ",".join(missing_required),
        "missing_recommended=%s\n" % ",".join(missing_recommended),
        "generated_at=%s\n" % generated_at,
    ])

    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)
