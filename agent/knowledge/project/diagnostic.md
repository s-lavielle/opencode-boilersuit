# Diagnostic : isoler avant de modifier

> Première rédaction : 2026-11-26 (réintégration de `CONTEXT.md`,
> octobre 2026). Concerne le diagnostic de l'infrastructure : instance
> OpenCode, runners MCP.

## En bref

Ne jamais modifier plusieurs composants pendant un diagnostic : isoler
d'abord, modifier ensuite. Un test plus simple qui isole le problème vaut
mieux qu'une reconstruction d'architecture — et la chaîne se vérifie
couches par couches, en partant du bas.

## En détail

### Problème OpenCode

1. vérifier la version ;
2. vérifier `boilersuit status` ;
3. vérifier les MCP : connectés, **et** visibles par l'agent (deux
   choses différentes — voir `errata.md`, « MCP connecté mais tool
   invisible ») ;
4. vérifier la configuration de l'instance ;
5. tester le MCP directement si nécessaire ;
6. seulement ensuite modifier le code.

### Problème `project-runner`

1. vérifier le socket ;
2. vérifier le PID du runner (et son log — voir
   `architecture-execution.md`, « Exploitation du runner ») ;
3. tester `tools/list` ;
4. tester `tools/call` ;
5. seulement ensuite tester l'agent OpenCode.

### Ressources connexes

- « Diagnostiquer une session d'une instance » :
  `opencode-contexte-session.md` — la base `opencode.db` montre ce qu'une
  session a **réellement** vu (instructions chargées, outils, messages) ;
- état du conteneur `app` et mode dégradé : `architecture-execution.md` ;
- leçons d'incidents passés : `errata.md`.
