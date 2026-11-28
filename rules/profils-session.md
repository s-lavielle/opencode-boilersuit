---
description: Profils de session — demander et activer le profil de travail au début de la session
default: true
bundle: true
---

# Profils de session

> ⚠️ **OBLIGATOIRE — AU DÉBUT DE LA SESSION**, avant de commencer le
> travail demandé : si cette règle s'applique (voir « Condition »),
> demander le profil de travail, l'activer, puis continuer.

## Condition

Ne s'applique que si les outils `profile_list` et `profile_activate` sont
disponibles dans la session (plugin `profiles` de l'instance).

Sinon, ignorer cette règle : ne rien demander et continuer normalement.

## Ouverture de session

Au premier message de l'utilisateur de la session, avant de commencer le
travail demandé :

- Si la demande contient déjà un nom de profil ou la mention « pas de
  profil » : ne pas poser la question, appliquer directement ce choix ;
- sinon, appeler `profile_list` et demander à l'utilisateur avec quel
  profil il souhaite fonctionner (outil `question`, choix dans la liste).

Cette question ne doit être posée qu'une seule fois par session.

Un profil **`minimal`** (socle, sans module) est actif par défaut à
l'ouverture : gabarit de démarrage, il masque les outils des modules et
ne dispense **pas** de la question ci-dessus. « pas de profil » ou
« minimal » conserve ce profil minimal (aucune activation) ; seul un
profil nommé appelle `profile_activate`.

Quelle que soit la formulation (« relance la session », « on
continue », « reprends »…), une interruption suivie d'une reprise est
une reprise de travail, pas un redémarrage : le profil déjà actif est
conservé et cette question ne revient jamais. Seule une demande
explicite de changement de profil la relance (voir « Changement de
profil »).

## Activation

- Appeler `profile_activate` avec le profil choisi.
- Résumer à l'utilisateur ce qui est chargé, ainsi que les avertissements
  éventuels (asset inconnu, en attente, module non actif).
- Si un profil **choisi par l'utilisateur** est déjà actif dans la
  session (bloc `<context key="profil-actif">`, y compris après une
  reprise) : ne pas reposer la question. Le profil `minimal` par défaut
  ne compte pas comme un choix.

## Changement de profil

Sur demande explicite de l'utilisateur, appeler `profile_activate` avec le
nouveau profil : les assets du profil précédent sont retirés
automatiquement (les suppressions sont annoncées dans la session).
