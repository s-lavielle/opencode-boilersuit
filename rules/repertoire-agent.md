---
description: "Répertoire agent/ du projet (settings, contextes de session, knowledge)"
default: true
---

# Répertoire agent du projet

Chaque projet peut contenir un répertoire `agent/` à sa racine
(`<projet>/agent/`). Ce répertoire regroupe des informations utilisées par
les agents au cours des sessions.

Sous-répertoires :

- `agent/context/` : dédié à la sauvegarde de contexte (voir le skill
  `sauve-context`). Contient notamment `project-settings.yaml`,
  `project-settings.status` et les contextes de tickets `<issue-iid>.md`.
- `agent/knowledge/business/` : documentation maintenue par l'agent relative
  aux notions métiers du projet. Destinée à être lue par le client, les
  développeurs du projet et les agents de développement. Elle doit permettre
  aux développeurs de maîtriser les notions métier nécessaires au projet.
- `agent/knowledge/project/` : documentation fonctionnelle et technique du
  projet. Exclusivement à destination des développeurs et des agents IA. Elle
  doit couvrir ces aspects sur l'ensemble du projet.

Règles :

- Maintenir cette documentation à jour : en fin de session (ou sur demande),
  utiliser le skill `maj-knowledge` pour vérifier `knowledge/` à partir des
  informations collectées pendant la session et appliquer les ajouts /
  mises à jour nécessaires.
- `knowledge/business` est lisible par le client : pas d'informations
  internes sensibles.
- `knowledge/project` est interne : développeurs et agents uniquement.
