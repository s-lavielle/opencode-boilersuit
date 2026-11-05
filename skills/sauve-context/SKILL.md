---
name: sauve-context
description: Sauvegarde le contexte de la session courante dans un fichier associé au ticket GitLab en cours
---

# Sauvegarde du contexte de session

## Prérequis obligatoire

La sauvegarde n'est possible QUE si un ticket GitLab est identifié pour cette session.

- Si aucun ticket GitLab n'a été fourni en début de session, arrête-toi ici :
  informe l'utilisateur que la sauvegarde est impossible sans ticket, et propose-lui
  de donner le numéro du ticket. N'écris AUCUN fichier.
- Si un ticket a été fourni, utilise son IID GitLab comme identifiant de fichier.

## Chemin de destination

Écris le fichier dans le projet courant (OPENCODE_PROJECT) :

    <projet>/agent/context/<issue-iid>.md

Crée les répertoires manquants si nécessaire (`agent/context/`).

Si le fichier existe déjà, mets à jour son contenu (remplace-le intégralement),
ne crée pas de fichier dupliqué avec un suffixe.

## Contenu du fichier

Le contenu doit porter EXCLUSIVEMENT sur des points techniques, fonctionnels
ou métier liés au projet (ce que fait le projet, comment il fonctionne,
décisions de conception, état de l'avancement du code et des fonctionnalités).

Le fichier existant a été rechargé en début de session : le nouveau contenu
doit être cumulatif — conserve les informations pertinentes du contexte
précédent (décisions, état, infos utiles) en y intégrant les nouveautés de la
session, avec « État actuel » et « Points restants » mis à jour. L'objectif
est un contexte aussi complet que possible, pas un journal de la session seule.

N'y insère JAMAIS de contenu relatif à la manière de travailler de la session :
pas de méthodologie, pas d'organisation de la session, pas de ressenti sur
l'échange, pas de commentaires sur le fonctionnement de l'agent ou de l'outil.

Structure le contexte ainsi :

    # Contexte — issue #<iid> : <titre de l'issue>

    - Date de sauvegarde : <date ISO>
    - Ticket GitLab : <lien complet vers l'issue>

    ## Résumé de l'avancement
    < Ce qui a été fait sur le projet pendant cette session : fonctionnalités
      implémentées, corrections apportées, en quelques lignes >

    ## Décisions techniques / fonctionnelles / métier
    < Décisions de conception, choix fonctionnels ou métier validés
      par l'utilisateur >

    ## État actuel
    < Où en est le travail : fonctionnalités terminées ou non, ce qui est
      utilisable, ce qui ne l'est pas encore. NE PAS mentionner l'état git
      des fichiers (modifié / commité / non commité) : cet état change
      fréquemment et n'est pas pertinent dans le contexte. >

    ## Points restants / prochaines étapes
    < Ce qui reste à faire sur le projet pour avancer sur ce ticket >

    ## Informations utiles
    < Commandes, chemins, URLs, identifiants non sensibles, tout contexte utile
      au projet pour reprendre le travail dans une prochaine session >

## Après l'écriture

1. Confirme à l'utilisateur le chemin exact du fichier écrit.
2. Rappelle que la prochaine session pourra récupérer ce contexte en liant
   la session au même ticket GitLab.
