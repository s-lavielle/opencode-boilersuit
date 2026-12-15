# Plugins OpenCode : chargement et options

> Fiche de knowledge — comment OpenCode charge les plugins (entrées de
> config, options, rechargement) et où se déclare le vocabulaire des
> plugins agnostiques. Source : doc V2 `opencode.ai/docs/build/plugins`,
> constats de session 2026-12-14 et 2026-12-15.

## Entrées du tableau `plugins`

Deux formes acceptées dans `opencode.json(c)` :

- une **chaîne** : chemin local (`./plugins/mon-plugin`), paquet npm,
  chemin absolu ou `file://` — sans options ;
- un **objet** `{"package": <spécificateur>, "options": {...}}` — la
  **seule forme qui transmette des options** au plugin, lues dans
  `ctx.options` côté serveur.

⚠ La forme couple `["./plugins/mon-plugin", {...}]` **n'est pas reconnue** :
le plugin est chargé, mais les options n'arrivent jamais dans
`ctx.options` — sans le moindre signal (constaté en session : le volet
retombait sur des clés brutes). C'est `tools/plugin_config/plugin_entries()`
qui écrit les entrées des plugins cœur ; les options de `session-info`
y sont déclarées.

## Rechargement à chaud

OpenCode surveille ses configs : un changement de `opencode.json(c)`
recharge agents, commandes, skills, serveurs MCP et plugins **sans
redémarrage**. Une modification du code d'un plugin installé
(`<config-dir>/plugins/<nom>/`) est elle aussi reprise en quelques
secondes ; les bundles GUI sont servis à la demande
(`GET /api/plugin/gui?id=`).

## Plugins agnostiques : le vocabulaire vient de l'instance

`opencode-session-info` (le volet « Informations de session ») n'impose
ni section, ni libellé, ni nature de données : son vocabulaire
d'affichage est déclaré dans les options de l'entrée (`sections`
ordonnées + `labels`), et la **nature des données** (clés `git.*`, états
du lot) vit dans `rules/info-session.md`. Ne jamais mener de vocabulaire
métier dans le plugin amont (copie vendorisée de
`github.com/s-lavielle/opencode-session-info`, voir son `PROVENANCE.md`).
