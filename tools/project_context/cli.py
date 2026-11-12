"""Validation deterministe du contexte projet OpenCode.

Lit un schema JSON Schema (types, formats, structure ; presence via les
extensions `x-required` / `x-recommended`, listes de chemins) et un
contexte projet YAML, puis determine si le contexte est complet, incomplet,
absent ou invalide.

La presence (chemins obligatoires / recommandes) et la conformite au schema
sont deux controles complementaires : une valeur vide est consideree comme
absente et releve de la presence, jamais de la typisation.

Cette validation est volontairement deterministe : elle n'utilise aucun modele
statistique. L'agent OpenCode se contente ensuite de l'etat produit ici.

Sous-ensemble YAML pris en charge (volontairement restreint) :
  - mappings imbriques par indentation ;
  - sequences block (`- valeur`, `- cle: valeur`) ;
  - scalaires simples et quotes (simple/double guillemets) ;
  - commentaires `#` en fin de ligne ou sur une ligne dediee ;
  - `null`, `~` ou valeur vide -> donnee absente.

Constructs rejetes explicitement (aucun parsing silencieux approximatif) :
  ancres et alias (`&`, `*`), tags (`!!`), scalaires multi-lignes (`|`, `>`),
  collections flow (`{}`, `[]`), tabulations d'indentation, cles dupliquees.

Codes de sortie :
  0   contexte complet (avertissements eventuels)
  1   contexte incomplet (information obligatoire manquante)
  2   contexte absent (project-context.yaml inexistant)
  3   contexte invalide (YAML illisible, violation de schema, schema
      manquant ou illisible, ...)
"""

# ============================================================
# CLI
# ============================================================

import argparse
import os

from .report import (
    STATE_ABSENT,
    STATE_COMPLETE,
    STATE_INCOMPLETE,
    STATE_INVALID,
    print_report,
    print_summary,
    write_status_file,
)
from .schema import check_paths, check_schema, load_schema, project_label
from .yaml import YamlError, load_yaml_file

EXIT_COMPLETE = 0
EXIT_INCOMPLETE = 1
EXIT_ABSENT = 2
EXIT_ERROR = 3


def run(args):
    label = ""
    state = STATE_ABSENT
    missing_required = []
    missing_recommended = []
    violations = []
    error_message = ""
    exit_code = EXIT_ABSENT

    if not os.path.isfile(args.context):
        if args.summary:
            print_summary(state)
        else:
            print("Contexte projet indisponible.")
            print(
                "Le fichier project-context.yaml n'est pas configure "
                "(%s)." % args.context
            )
        exit_code = EXIT_ABSENT
    else:
        try:
            context = load_yaml_file(args.context)
            label = project_label(context, args.context)
            schema, required_paths, recommended_paths = load_schema(args.schema)
            required_results = check_paths(required_paths, context)
            recommended_results = check_paths(recommended_paths, context)
            violations = check_schema(context, schema)

            missing_required = [p for p, ok in required_results if not ok]
            missing_recommended = [p for p, ok in recommended_results if not ok]

            if violations:
                state = STATE_INVALID
                exit_code = EXIT_ERROR
            elif missing_required:
                state = STATE_INCOMPLETE
                exit_code = EXIT_INCOMPLETE
            else:
                state = STATE_COMPLETE
                exit_code = EXIT_COMPLETE

            if args.summary:
                print_summary(state, missing_required, violations)
            else:
                print_report(
                    label, required_results, recommended_results, violations
                )
        except YamlError as exc:
            state = STATE_INVALID
            error_message = str(exc)
            exit_code = EXIT_ERROR

            if not args.summary:
                print("Contexte projet invalide.")
                print(error_message)
            else:
                print_summary(state, error=error_message)

    if args.status_file:
        write_status_file(
            args.status_file,
            state,
            label,
            missing_required,
            missing_recommended,
            violations,
        )

    return exit_code


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Valide le contexte projet OpenCode de maniere deterministe."
    )
    parser.add_argument("--schema", required=True, help="Chemin du schema YAML")
    parser.add_argument(
        "--context", required=True, help="Chemin de project-context.yaml"
    )
    parser.add_argument(
        "--status-file",
        help="Fichier d'etat genere pour l'agent OpenCode",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Affiche uniquement l'etat synthetique",
    )
    args = parser.parse_args(argv)

    try:
        return run(args)
    except YamlError as exc:
        # Schema illisible, entre autres.
        if args.summary:
            print_summary(STATE_INVALID, error=str(exc))
        else:
            print("Contexte projet invalide.")
            print(str(exc))

        if args.status_file:
            write_status_file(args.status_file, STATE_INVALID, "", [], [])

        return EXIT_ERROR
