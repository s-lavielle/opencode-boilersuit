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
l'utilisateur. La logique de fond reste **une session = un sujet** ; le
mécanisme sert aussi à **préserver des tailles de sessions raisonnables** :
scinder le travail, paralléliser les voies indépendantes et garder des
sessions légères — un contexte qui gonfle ralentit chaque appel et mélange
les sujets.

Règles :

- **Doit proposer — profil inadapté** — quand la demande nécessite des
  outils, des modules ou des compétences que le profil actif ne charge
  pas, la proposition est **obligatoire** : traiter la demande ici serait
  bricoler sans ses outils. Dire ce qui manque à l'appui de la
  proposition.
- **Peut proposer — autre demande** — quand la demande ouvre un sujet
  distinct de celui de la session (autre périmètre, autre livrable,
  autre projet) et que la session courante est encore légère :
  **facultatif**, seulement si le bénéfice (contexte léger,
  parallélisme) est clair. Plusieurs missions indépendantes dans une
  même demande appellent la répartition plutôt que le relais.
- **Doit proposer — autre demande en session lourde** — même cas, mais la
  session courante est de **taille importante** (contexte déjà chargé) :
  la proposition est **obligatoire**, pour ne pas alourdir davantage une
  session qui a déjà beaucoup à porter.
- **Quand se taire** — une petite tâche qui prolonge le sujet courant se
  traite sur place, et la fragmentation a un coût. Hors des cas
  obligatoires, ne pas proposer systématiquement.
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
