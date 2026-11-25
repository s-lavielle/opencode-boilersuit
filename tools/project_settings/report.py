"""Sorties (rapport, synthèse, fichier d'état) — code déplacé de tools/project_settings.py."""

# ============================================================
# Sorties
# ============================================================

import datetime
import os

STATE_COMPLETE = "complete"
STATE_INCOMPLETE = "incomplete"
STATE_ABSENT = "absent"
STATE_INVALID = "invalid"


def print_report(label, required, recommended, violations=None, warnings=None):
    print("Settings du projet : %s" % label)
    print()

    for path, present in required:
        print("%s %s" % ("✓" if present else "✗", path))

    for path, present in recommended:
        print("%s %s" % ("✓" if present else "⚠", path))

    if violations:
        print()
        for path, message in violations:
            print("✗ %s : %s" % (path, message))

    if warnings:
        print()
        for path, message in warnings:
            print("⚠ %s : %s" % (path, message))

    print()

    missing_required = [p for p, ok in required if not ok]
    missing_recommended = [p for p, ok in recommended if not ok]

    if violations:
        print("Settings du projet invalide.")
    elif missing_required:
        print("Settings du projet incomplet.")
    elif missing_recommended:
        print("Settings du projet valide avec avertissements.")
    else:
        print("Settings du projet complet.")


def print_summary(state, missing_required=None, violations=None, error=None,
                  warnings=None):
    markers = {
        STATE_COMPLETE: "✓ valide",
        STATE_INCOMPLETE: "⚠ incomplet",
        STATE_ABSENT: "✗ absent",
        STATE_INVALID: "✗ invalide",
    }

    print("Settings du projet :")
    print(markers[state])

    if state == STATE_INCOMPLETE:
        for path in missing_required or []:
            print("  - %s" % path)

    for path, message in violations or []:
        print("  - %s : %s" % (path, message))

    for path, message in warnings or []:
        print("  ⚠ %s : %s" % (path, message))

    if state == STATE_INVALID and error:
        print("  %s" % error)


def write_status_file(
    path,
    state,
    project,
    missing_required,
    missing_recommended,
    violations=None,
    fragments=None,
    warnings=None,
):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)

    generated_at = datetime.datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    content = "".join([
        "state=%s\n" % state,
        "project=%s\n" % project,
        "fragments=%s\n" % ",".join(fragments or []),
        "missing_required=%s\n" % ",".join(missing_required),
        "missing_recommended=%s\n" % ",".join(missing_recommended),
        "errors=%s\n" % " ; ".join(
            "%s: %s" % (item_path, message)
            for item_path, message in (violations or [])
        ),
        "warnings=%s\n" % " ; ".join(
            "%s: %s" % (item_path, message)
            for item_path, message in (warnings or [])
        ),
        "generated_at=%s\n" % generated_at,
    ])

    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)
