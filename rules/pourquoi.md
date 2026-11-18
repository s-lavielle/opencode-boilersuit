---
description: "Documentation du pourquoi (commits, tests, incidents)"
default: true
---

# Documenter le pourquoi

Le code montre ce qu'il fait, pas pourquoi il est fait comme ça. Les
contraintes, les arbitrages et les leçons d'incident se perdent s'ils ne sont
pas écrits : l'agent (comme un nouveau développeur) invente alors des
explications fausses, supprime des garde-fous qui ont l'air inutiles, ou
redécouvre les mêmes problèmes. Documenter le pourquoi, pas seulement le
quoi.

Règles :

- **Messages de commit** — le sujet dit ce qui change ; le corps explique
  pourquoi : problème résolu ou risque levé, contraintes et arbitrages,
  alternatives écartées. Un futur lecteur (humain ou agent) doit comprendre
  la décision sans fouiller l'historique.
- **Tests de non-régression** — un test qui protège d'un incident passé ou
  d'une contrainte non évidente le dit dans sa docstring : ce qu'il protège,
  pourquoi il existe, et la référence à l'incident ou au commit d'origine
  quand il y en a un.
- **Incident corrigé** — la correction laisse un artefact durable qui garde
  le pourquoi : un test de non-régression, une documentation, ou une règle.
  Un correctif sans explication est à moitié fait.

Ces conventions valent pour opencode-boilersuit lui-même (ses commits,
`tools/tests/`) et pour les projets gérés (leurs commits, leurs suites de tests), dans leur
langage et leurs outils de test. Elles complètent `commits.md` (validation du
découpage et du contenu), `style-doc.md` (lisibilité) et `repertoire-agent.md`
/ le skill `maj-knowledge` (documentation projet).
