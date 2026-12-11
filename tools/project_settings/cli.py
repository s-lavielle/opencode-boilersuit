"""Validation deterministe des settings du projet OpenCode.

Lit un schema JSON Schema (types, formats, structure ; presence via les
extensions `x-required` / `x-recommended`, listes de chemins) et un
settings du projet YAML, puis determine si les settings sont complets, incomplets,
absent ou invalide.

Le schema est fourni de deux facons :
- `--schema` : fichier monolithique (reference, tests) ;
- sinon : assemblage des fragments du catalogue `settings/` (sections et
  extensions, voir project_settings/catalog.py et assembly.py), selon
  l'etat des fragments (`--config-dir`, manifeste settings.yaml ; sans
  manifeste, dérivé des actifs). Les sections des fragments inactifs sont
  tolerees mais non validees, avec avertissement.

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
  0   settings complets (avertissements eventuels)
  1   settings incomplets (information obligatoire manquante)
  2   settings absents (project-settings.yaml inexistant)
  3   settings invalides (YAML illisible, violation de schema, schema
      manquant ou illisible, ...)
"""

# ============================================================
# CLI
# ============================================================

import argparse
import os

from common.errors import CommandError

from .assembly import assemble
from .report import (
    STATE_ABSENT,
    STATE_COMPLETE,
    STATE_INCOMPLETE,
    STATE_INVALID,
    print_report,
    print_summary,
    write_status_file,
)
from .schema import check_paths, check_schema, inactive_warnings, load_schema, project_label
from .state import effective_state
from .yaml import YamlError, load_yaml_file

from common.sources import family_sources

EXIT_COMPLETE = 0
EXIT_INCOMPLETE = 1
EXIT_ABSENT = 2
EXIT_ERROR = 3


def load_effective_schema(args):
    """(schema, required, recommended, actifs, inactifs, catalogue).

    Monolithique si `--schema` est fourni, assemblage des fragments sinon.
    L'état des fragments est **dérivé** : fermeture des assets actifs du
    projet (modules, skills, règles — leurs catalogues sont lus via
    `--modules-dir` etc., par défaut ceux du dépôt) et dérogations du
    manifeste `settings.yaml` — voir `project_settings.state`.
    """
    if args.schema:
        schema, required, recommended = load_schema(args.schema)
        return schema, required, recommended, [], {}, {}
    try:
        from deps.apply import load_snapshot

        snap = load_snapshot(
            args.config_dir,
            args.modules_dir or family_sources("modules"),
            args.skills_dir or family_sources("skills"),
            args.rules_dir or family_sources("rules"),
            args.fragments_dir or family_sources("settings"),
        )
    except CommandError as exc:  # catalogue cassé = erreur de validation
        raise YamlError(str(exc))
    fragments = snap.settings
    if not fragments:
        raise YamlError("catalogue de fragments introuvable (settings/)")
    if args.config_dir:
        active_names = snap.wanted["settings"]
    else:
        # Sans instance : aucun actif connu, seul le socle est exigé.
        active_names = effective_state(None, fragments)
    active = {n: f for n, f in fragments.items() if n in active_names}
    inactive = {n: f for n, f in fragments.items() if n not in active_names}
    schema = assemble(active, inactive)
    return (schema,
            schema.get("x-required") or [],
            schema.get("x-recommended") or [],
            sorted(active),
            inactive,
            fragments)


def run(args):
    label = ""
    state = STATE_ABSENT
    missing_required = []
    missing_recommended = []
    violations = []
    warnings = []
    fragments_active = []
    error_message = ""
    exit_code = EXIT_ABSENT

    if not os.path.isfile(args.settings):
        if args.summary:
            print_summary(state)
        else:
            print("Settings du projet indisponible.")
            print(
                "Le fichier project-settings.yaml n'est pas configure "
                "(%s)." % args.settings
            )
        exit_code = EXIT_ABSENT
    else:
        try:
            settings = load_yaml_file(args.settings)
            label = project_label(settings, args.settings)
            (schema, required_paths, recommended_paths,
             fragments_active, inactive, fragments) = load_effective_schema(args)
            required_results = check_paths(required_paths, settings)
            recommended_results = check_paths(recommended_paths, settings)
            violations = check_schema(settings, schema)
            warnings = inactive_warnings(settings, inactive, fragments)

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
                print_summary(state, missing_required, violations,
                              warnings=warnings)
            else:
                print_report(
                    label, required_results, recommended_results, violations,
                    warnings
                )
        except YamlError as exc:
            state = STATE_INVALID
            error_message = str(exc)
            exit_code = EXIT_ERROR

            if not args.summary:
                print("Settings du projet invalide.")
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
            fragments=fragments_active,
            warnings=warnings,
        )

    return exit_code


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Valide les settings du projet OpenCode de maniere deterministe."
    )
    parser.add_argument(
        "--schema",
        help="Schema JSON monolithique (defaut : assemblage des fragments "
             "du catalogue settings/)",
    )
    parser.add_argument(
        "--settings", required=True, help="Chemin de project-settings.yaml"
    )
    parser.add_argument(
        "--fragments-dir",
        action="append",
        help="Source de fragments « id=chemin » (defaut : catalogue du depot)",
    )
    parser.add_argument(
        "--modules-dir", action="append",
        help="Source de modules « id=chemin » (defaut : catalogues du depot ; "
             "sert a la derivation de l'etat des fragments)",
    )
    parser.add_argument(
        "--skills-dir", action="append",
        help="Source de skills « id=chemin » (defaut : catalogues du depot)",
    )
    parser.add_argument(
        "--rules-dir", action="append",
        help="Source de regles « id=chemin » (defaut : catalogues du depot)",
    )
    parser.add_argument(
        "--config-dir",
        help="Config d'instance portant le manifeste settings.yaml "
             "(ecarts ; l'etat reel est derive des assets actifs)",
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
            print("Settings du projet invalide.")
            print(str(exc))

        if args.status_file:
            write_status_file(args.status_file, STATE_INVALID, "", [], [])

        return EXIT_ERROR
