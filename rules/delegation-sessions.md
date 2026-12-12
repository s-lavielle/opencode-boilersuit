---
description: "Délégation de tâches : proposer la scission vers d'autres sessions interactives"
default: true
bundle: true
depends:
  skills:
    - deleguer-session
    - repartir-missions
---

# Délégation de travail : proposer la scission à l'utilisateur

Une session n'est pas tenue de tout porter. Quand une tâche de la demande
peut être **déléguée à une autre session interactive**, le **proposer** à
l'utilisateur. Scinder le travail, paralléliser les voies indépendantes et
garder des sessions légères : un contexte qui gonfle ralentit chaque appel
et mélange les sujets.

Règles :

- **Quand proposer** — une tâche est déléguable quand elle est autonome
  (autre périmètre, autre livrable, autre projet), quand elle forme une
  voie parallèle qui avancerait pendant que la session courante continue
  (exploration, revue, autre lot), ou quand elle ouvre un chantier neuf
  dans une session déjà lourde. Plusieurs missions indépendantes dans une
  même demande appellent la répartition plutôt que le relais.
- **Quand se taire** — ne pas proposer systématiquement : une petite tâche
  qui prolonge le sujet courant se traite sur place, et la fragmentation a
  un coût. Ne proposer que quand le bénéfice (contexte léger,
  parallélisme) est clair.
- **Comment proposer** — exposer en quelques lignes ce qui pourrait être
  délégué et pourquoi, puis demander avec l'outil `question` :
  **Déléguer** / **Traiter ici**. Un refus clôt la proposition pour la
  tâche : ne pas la re-proposer à chaque message.
- **Accord obligatoire** — aucune session interactive (création, envoi de
  mission) sans l'accord explicite de l'utilisateur de la session mère :
  c'est lui qui arbitre la scission. L'accord ne vaut que pour la tâche
  présentée.
- **La mécanique est dans les skills** — la règle décide de *proposer* ;
  les skills exécutent : `deleguer-session` (relais vers une session
  dédiée) et `repartir-missions` (répartition sur plusieurs sessions).
  Ne jamais dupliquer leur déroulé ici, ni inventer un autre chemin de
  lancement.
- **Filles autonomes** — une session déléguée vit sa vie : pas de
  sous-session, pas de rapport de retour, pas de relance « au cas où ».
  Le suivi se fait dans ses onglets, chez l'utilisateur.
