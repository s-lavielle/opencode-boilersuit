# Guide MCP github/github-mcp-server/github-mcp-server (condensé)

> Règle de module : chargée **avec le profil qui porte `github`**. Elle
> porte la conduite d'usage du MCP, retirée de la présentation du
> serveur — une définition ne doit jamais embarquer de règle de session
> (convention `guide-mcp.md`, voir `agent/knowledge/project/modules-forge.md`).
> Le détail (Projects, syntaxe de requêtage) vit dans le skill
> `github-requetage`, chargé à la demande avec l'outil `skill`.

- **Choix de l'outil** : `list_*` pour les listes simples et la
  pagination (lots de 5-10, `minimal_output` quand le détail n'est pas
  utile) ; `search_*` pour les requêtes ciblées.
- **`search_*`** : `sort` et `order` en paramètres dédiés, jamais dans la
  chaîne de requête (qui ne porte que des critères, ex.
  `org:google language:python`) ; appeler `get_me` d'abord pour connaître
  les permissions du compte.
- **Issues** : `list_issue_types` d'abord (organisations) ;
  `search_issues` avant toute création, pour éviter les doublons ;
  toujours `state_reason` à la fermeture.
- **Discussions** : `list_discussion_categories` avant de créer, filtrer
  par catégorie.
- **Pull requests** : revue via `pull_request_review_write` — `create`
  (pending) → `add_comment_to_pending_review` (commentaires) →
  `submit_pending`. Avant de créer une PR, chercher son modèle
  (`pull_request_template.md` ou `.github/PULL_REQUEST_TEMPLATE/`) et
  structurer la description avec.
- **Projects** : IDs de champs, requêtage, pagination — voir le skill
  `github-requetage`.
