"""Graphe de dépendances entre assets enfichables.

Un asset est un couple (type, nom). Les dépendances suivent une
arborescence de couches :

    contexte <- module <- skill <- règle

un fragment de contexte ne dépend que de fragments, un module de modules
et de fragments, un skill de modules, de skills et de fragments, une
règle de modules, de skills, de règles et de fragments. Toute dépendance
vers le haut est refusée ; les cycles ne sont possibles qu'à l'intérieur
d'une couche (skill -> skill, règle -> règle, fragment -> fragment) et
sont toujours en erreur.

Les compétences (`depends.capabilities`) ne sont pas des arêtes du
graphe : leur satisfaction est un « OU » (un fournisseur actif suffit),
contre « ET » pour les dépendances — voir `deps/capabilities.py`.
"""

from __future__ import annotations

# Clé du vocabulaire `depends` -> type de asset cible. Le socle ne porte
# que la famille module : les dépendances vers les familles de l'outillage
# complémentaire (skills, rules, settings) sont **tolérées mais non
# évaluées** (SOFT_KEYS) — elles ne pendent ni ne bloquent rien ici.
KEYS = {"modules": "module"}
SOFT_KEYS = {"skills", "rules", "settings"}

# Couches : un asset ne dépend que de sa couche ou des couches en dessous.
ALLOWED = {
    "module": {"modules"},
}

# (type, nom)
Node = tuple[str, str]

# Étiquettes d'affichage des types de assets.
KIND_LABEL = {"module": "module", "skill": "skill", "rule": "règle",
              "settings": "fragment"}


class DepError(Exception):
    """Dépendance inconnue, bloquante ou cyclique."""


def fmt(node: Node) -> str:
    """Étiquette lisible d'un asset : « skill maj-knowledge »."""
    return f"{KIND_LABEL.get(node[0], node[0])} {node[1]}"


def fmt_depends(depends: dict[str, list[str]]) -> list[str]:
    """Étiquettes des dépendances d'un asset : « module zereight/mcp-gitlab »…"""
    return [fmt((KEYS[key], name)) for key, names in depends.items() for name in names]


def parse_depends(meta: dict, kind: str, label: str) -> dict[str, list[str]]:
    """Dépendances normalisées {clé: [noms]}, une entrée par clé de KEYS.

    Formes acceptées :
    - unifiée  : `depends: {modules: [], skills: [], rules: []}` ;
    - historique module.yaml : `depends: [a, b]` (liste de modules) ;
    - historique skill.yaml  : `requires: {modules: [...]}`.

    Une clé inconnue ou hors couche lève DepError.
    """
    allowed = ALLOWED.get(kind, set())
    out = {key: [] for key in KEYS}
    raw = meta.get("depends")
    if raw is None:
        # Historique skill.yaml : `requires.modules` était une dépendance.
        req = meta.get("requires")
        if isinstance(req, dict) and req.get("modules"):
            raw = {"modules": req.get("modules")}
    if raw is None:
        return out
    if isinstance(raw, list):
        raw = {"modules": raw}
    if not isinstance(raw, dict):
        raise DepError(f"{label}: `depends` invalide (attendu : mapping ou liste)")
    for key, names in raw.items():
        if key == "capabilities":
            # Demande de compétence : consommée par
            # capabilities.parse_depends_capabilities, hors arêtes de graphe.
            continue
        if key in SOFT_KEYS:
            # Familles de l'outillage complémentaire (hors socle) :
            # déclarées pour la convergence, jamais évaluées ici.
            continue
        if key not in KEYS:
            raise DepError(
                f"{label}: clé `depends.{key}` inconnue "
                f"(clés : {', '.join(sorted(set(KEYS) | SOFT_KEYS))})"
            )
        if key not in allowed:
            raise DepError(
                f"{label}: un {kind} ne peut pas dépendre de {KEYS[key]}s "
                f"(couches : module)"
            )
        out[key] = [str(n) for n in (names or [])]
    return out


class DepGraph:
    """Graphe orienté des dépendances, cibles connues et inconnues.

    Construit à partir de {Node: dépendances normalisées} (sortie de
    parse_depends). Une cible absente du graphe est « inconnue » : elle
    compte toujours comme dépendance non satisfaite.
    """

    def __init__(self, devices: dict[Node, dict[str, list[str]]],
                 capability_needs: dict[Node, list[str]] | None = None):
        self.devices = dict(devices)
        self._cap_needs = {n: list(caps)
                           for n, caps in (capability_needs or {}).items()}
        self._deps: dict[Node, set[Node]] = {}
        self._unknown: dict[Node, list[Node]] = {}
        self._dependents: dict[Node, set[Node]] = {n: set() for n in devices}
        for node, depends in self.devices.items():
            known: set[Node] = set()
            unknown: list[Node] = []
            for key, names in depends.items():
                for name in names:
                    target = (KEYS[key], name)
                    if target in self.devices:
                        known.add(target)
                        self._dependents[target].add(node)
                    else:
                        unknown.append(target)
            self._deps[node] = known
            self._unknown[node] = unknown

    def deps(self, node: Node) -> set[Node]:
        """Dépendances directes connues."""
        return self._deps.get(node, set())

    def unknown(self, node: Node) -> list[Node]:
        """Dépendances directes absentes du catalogue."""
        return self._unknown.get(node, [])

    def capability_needs(self, node: Node) -> list[str]:
        """Compétences demandées par l'asset (`depends.capabilities`).

        Satisfaction « OU » : un fournisseur actif suffit — le calcul
        vit côté plan (`resolvable`) et CLI (`capabilities.check_enable`).
        """
        return self._cap_needs.get(node, [])

    def closure_down(self, seeds: set[Node]) -> set[Node]:
        """Fermeture descendante (dépendances transitives), graines incluses."""
        seen: set[Node] = set()
        stack = list(seeds)
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            stack.extend(self.deps(node) - seen)
        return seen

    def closure_up(self, seeds: set[Node]) -> set[Node]:
        """Fermeture montante (dépendants transitifs), graines incluses.

        Les arêtes `settings` sont **souples** : un fragment est une
        dépendance de données, pas de fonctionnement. Ses consommateurs
        ne sont donc jamais emportés par sa désactivation (la dérogation
        reste possible) et ne la bloquent pas.
        """
        seen: set[Node] = set()
        stack = list(seeds)
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            if node[0] == "settings":
                continue
            stack.extend(self._dependents.get(node, set()) - seen)
        return seen

    def closure_settings(self, seeds: set[Node]) -> set[str]:
        """Noms de fragments tirés transitivement par `seeds`.

        Suit les arêtes `depends.settings`, y compris fragment ->
        fragment. C'est la « fermeture des assets actifs » du modèle de
        dérivation des settings (project_settings.state.effective_state).
        """
        seen: set[Node] = set()
        stack = list(seeds)
        out: set[str] = set()
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            for dep in self.deps(node):
                if dep[0] == "settings":
                    out.add(dep[1])
                stack.append(dep)
        return out

    def check_cycles(self, seeds: set[Node] | None = None) -> None:
        """Lève DepError si un cycle est atteint.

        Sans graines, tout le graphe est vérifié ; avec des graines,
        leur fermeture descendante seulement.
        """
        scope = self.closure_down(seeds) if seeds is not None else set(self.devices)
        state: dict[Node, bool] = {}
        path: list[Node] = []

        def visit(node: Node) -> None:
            if state.get(node):
                return
            if node in path:
                i = path.index(node)
                cycle = path[i:] + [node]
                raise DepError(
                    "cycle de dépendances : "
                    + " -> ".join(fmt(n) for n in cycle)
                )
            path.append(node)
            for dep in sorted(self.deps(node)):
                if dep in scope:
                    visit(dep)
            path.pop()
            state[node] = True

        for node in sorted(scope):
            visit(node)

    def topo(self, nodes: set[Node]) -> list[Node]:
        """Ordre stable, dépendances d'abord (appeler check_cycles avant)."""
        out: list[Node] = []
        seen: set[Node] = set()

        def visit(node: Node) -> None:
            if node in seen:
                return
            seen.add(node)
            for dep in sorted(self.deps(node)):
                if dep in nodes:
                    visit(dep)
            out.append(node)

        for node in sorted(nodes):
            visit(node)
        return out


def graph_with_leaves(
    devices: dict[Node, dict[str, list[str]]],
    actives: dict[str, set[str]],
) -> DepGraph:
    """Graphe enrichi de feuilles pour les types actifs externes.

    Une dépendance vers un type externe absent des actifs reste
    « inconnue » : non satisfaite, avec la même étiquette
    (« module zereight/mcp-gitlab ») qu'une dépendance connue mais inactive.
    """
    all_devices = dict(devices)
    for kind, names in actives.items():
        if kind not in KEYS.values():
            continue  # pseudo-familles (compétences couvertes) : pas des nœuds
        for name in names:
            all_devices.setdefault((kind, name), {key: [] for key in KEYS})
    return DepGraph(all_devices)
