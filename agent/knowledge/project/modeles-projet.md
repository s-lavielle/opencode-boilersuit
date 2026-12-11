# Modèles IA par projet

> Première rédaction : 2026-12-11. Concerne la disponibilité des modèles
> IA par projet : configuration OpenCode propre au projet et settings
> (`project-settings.yaml`).

## En bref

Un projet peut rendre des modèles IA indisponibles **chez lui** sans les
retirer des autres projets : la configuration OpenCode est scopée par
projet. Deux leviers natifs — `disabled: true` sur un modèle,
`policies` + `provider.use` sur un fournisseur entier — et une piste
d'intégration aux settings du projet (**non implémentée**). La
configuration projet est une consigne éditable : elle oriente, elle ne
contraint pas ; un refus qui doit résister passe par la configuration
managée ou Console.

## En détail

### Le besoin

Pour certains projets sensibles, l'usage de certains modèles est
déconseillé ou proscrit : ils doivent **rester disponibles dans les
autres projets**, mais ne pas l'être pour celui-ci — y compris dans la
liste de sélection (`/models`) des sessions du projet.

### Côté OpenCode (leviers natifs)

Configuration standard d'OpenCode — renvoi vers la documentation
officielle ([Modèles](https://opencode.ai/docs/models),
[Config](https://opencode.ai/docs/config),
[Policies](https://opencode.ai/docs/policies)) plutôt que détaillée ici :

- **`disabled: true`** sur une entrée de modèle
  (`providers.<fournisseur>.models.<modèle>`) dans l'`opencode.jsonc` du
  projet : le modèle sort du catalogue **de ce projet** ; les autres
  projets ne sont pas affectés.
- **`policies` + `provider.use: deny`** : retire un **fournisseur
  entier** du catalogue et de la sélection des modèles. Le grain est le
  fournisseur, pas le modèle individuel.
- **`model`** : le modèle par défaut du projet.
- **Limite** : la configuration projet est éditable par l'utilisateur —
  elle oriente, elle ne contraint pas. Un refus qui résiste s'exprime
  dans la configuration managée/système ou une policy Console
  (priorité inversée : la configuration la plus large gagne).

### Côté settings du projet (piste, non implémentée)

`project-settings.yaml` ne porte **pas** de section `models` au
2026-12-11. Pistes étudiées :

- un **fragment de schéma** `settings/models/` (sur le modèle de
  `settings/exchange-dir`) déclarant une section `models` (ex.
  `discouraged`, `denied`, `recommended`) ;
- une **règle d'agent** qui l'applique en session : ne pas proposer ni
  choisir ces modèles, signaler si le modèle courant en fait partie ;
- un **pont optionnel** : générer les entrées `disabled: true` de
  l'`opencode.jsonc` du projet à partir des settings — la convention
  devient alors mécanique.

### Repères

- Une liste de modèles déconseillés sont des faits publics sur le
  projet : ils relèvent des settings, jamais d'un secret (règle
  settings).
- Le mécanisme des fragments de schéma : `settings-projet.md`.
