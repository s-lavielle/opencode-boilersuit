---
name: audit-description-profile
description: Audite un profil de session — relit la demande pour lever les ambiguïtés de formulation, analyse les écarts entre la description textuelle (profiles/) et sa représentation profiles.yaml (assets ajoutés, retirés, faiblement justifiés), et pointe les demandes que les assets ne peuvent pas satisfaire (inadaptés ou inexistants). À utiliser après la rédaction ou la modification d'un profil textuel, avant ou après une composition, ou quand l'utilisateur demande d'auditer un profil de session.
---

# Audit d'un profil de session

Le skill `generer-profils` **compose** ; celui-ci **audite**. L'audit
relit une demande de profil sous trois angles : ce que le texte dit
vraiment (ambiguïtés), ce que le YAML en a fait (écarts), et ce que les
assets ne peuvent pas porter (couverture). C'est un travail de lecture
et d'analyse : rien n'est modifié sans validation de l'utilisateur.

## 1. Relire la demande — lever les ambiguïtés

Reprendre le texte du profil (ou la demande initiale) phrase à phrase :

- **Ambiguïtés de formulation** — un terme qui se lit de plusieurs
  façons (« périmètre » : de session ou fonctionnel ? « livraison » :
  merge ou push ?), une tournure dont le sens flotte, une phrase qui
  décrit une contrainte là où un résumé était attendu.
- **Réformer avant de conclure** — proposer une lecture non ambiguë de
  chaque point douteux. Si l'ambiguïté change le sens du profil — et
  donc sa charge — la **poser** à l'utilisateur (outil `question`, par
  lots), jamais la trancher seul.
- La première phrase mérite une attention particulière : c'est elle qui
  porte la `description` du YAML.

Sortie : le texte reformulé (quand il y a corrections à proposer) et la
liste des ambiguïtés, tranchées ou posées.

## 2. Comparer le texte et le YAML — les écarts

Confronter la description textuelle du profil à son entrée dans
`profiles.yaml`, brique par brique, avec la même méthode que la
composition (comprendre, recouper — voir `generer-profils`) :

| Écart | Sens | Question posée |
|---|---|---|
| **Ajouté** | l'asset est dans le YAML, le texte ne le demande pas | le retirer, ou enrichir le texte ? |
| **Retiré** | le texte le demande, le YAML ne l'a pas | l'ajouter, ou assumer le manque ? |
| **Faiblement justifié** | présent, justification ténue | garder, en le portant clairement dans le texte ? |
| **Conforme** | présent et justifié | — |

Présenter le résultat sous forme de tableau (asset, écart,
justification, effet sur la charge). Le but est de montrer **ce que la
composition a induit** — jamais de l'appliquer silencieusement.

## 3. Pointer les demandes non satisfaites — la couverture

Pour chaque demande du texte, chercher la brique qui la porte
(catalogues `rules/`, `skills/`, `modules/`, `settings/`, compétences) :

- **couverte** — l'asset existe et porte cette demande ;
- **partiellement couverte** — un asset en approche, mais il ne va pas
  jusque-là : dire précisément ce qui manque ;
- **non satisfaite** — **inadapté** (l'asset existe mais porte autre
  chose) ou **inexistant** (rien ne la couvre).

Sortie : un tableau demande → couverture → manque, puis les pistes, sans
rien créer sans validation : nouvelle règle ou nouveau skill, extension
d'un asset existant, documentation (knowledge), ou périmètre assumé
(écrire dans le texte que le point est hors charge).

## Compte rendu

L'audit se termine par un compte rendu court, dans cet ordre :

1. ambiguïtés levées (et celles restées ouvertes) ;
2. écarts texte ↔ YAML (ajouts, retraits, justifications faibles) ;
3. demandes non satisfaites (inadaptés, inexistants) et pistes ;
4. propositions d'action, à valider — la suite suit les règles
   habituelles (`generer-profils` pour la composition, `commits` pour
   toute validation).

## Garde-fous

- L'audit **analyse** : ni le texte ni `profiles.yaml` ne sont modifiés
  sans accord explicite.
- Ne jamais deviner le sens d'une ambiguïté qui change la charge : la
  poser.
- Ne jamais inventer une brique : « inexistant » se dit tel quel, avec
  la piste qui va avec.
- Un audit ne remplace pas une composition : les deux se répondent
  (`generer-profils` compose, `audit-description-profile` vérifie).
