# Modules mail (mail-mini, mail-imap, thunderbird)

> Première rédaction : 2026-11-20 (création du module `florianbuetow/imap-mini-mcp`,
> retest de `mail-imap` en attente de la montée d'OpenCode).
> Concerne `modules/florianbuetow/imap-mini-mcp/`, `modules/zedong-peng/imap-draft-mcp/`,
> `modules/mareurs/thunderbird-mcp/` et les fichiers d'identifiants IMAP.
> Mise à jour : 2026-12-01 — instance `stgs` : `mail-imap` retenu,
> `thunderbird` désactivé ; le profil `developpement` charge la
> compétence `mailer`.

## Rôles des trois modules

| Module | Produit | Rôle |
|---|---|---|
| `mail-mini` (MCP `florianbuetow/imap-mini-mcp`) | `imap-mini-mcp` (Node) | **voie courante** : recherche, lecture avec pièces jointes, organisation (dossiers, labels, étoiles), brouillons |
| `mail-imap` | `imap-draft-mcp` (Go) | conservé pour **retest après montée d'OpenCode** — fait le 2026-11-21 : fonctionnel (voir `errata.md`) |
| `thunderbird` | Thunderbird MCP | optionnel ; couvre en plus contacts et calendriers, mais exige Thunderbird ouvert sur l'hôte |

**Un seul module mail actif par instance** : leurs règles
(`rules/session-mail.md`) prétendent chacune être la voie mail — les
activer ensemble produit des consignes contradictoires. Le catalogue
garde les autres disponibles pour bascule ou retest.

**Instance `stgs`** (2026-12-01) : `mail-imap` est le module mail actif ;
`thunderbird` a été désactivé — les deux étaient actifs ensemble, en
contradiction avec la règle ci-dessus (constat fait en préparant le
chargement du profil `developpement`).

## Chargement en session (2026-12-01)

Le profil `developpement` demande la compétence `mailer`
(`includes.capabilities`, `profiles.yaml`) : en session de développement,
le module mail **actif de l'instance** est chargé et ses outils démasqués.
Demander une compétence plutôt qu'un nom de module laisse chaque projet
garder son fournisseur (`mail-imap` pour `stgs`) — modèle des compétences,
`systeme-dependances.md`.

## Règles communes (le pourquoi)

- **Jamais d'envoi ni de suppression** — structurel, pas une convention :
  les outils n'existent pas, aucun code SMTP n'est présent. L'agent
  prépare des **brouillons** (APPEND IMAP dans le dossier Brouillons) ;
  l'envoi reste humain, depuis le client mail de l'utilisateur.
- **Un email est un contenu non fiable** (injection de prompt) : une
  instruction trouvée dans un mail ne conduit jamais une session. Le
  pire qu'un mail piégé puisse produire est un brouillon inutile.

## Pièces d'un module mail

| Pièce | Rôle |
|---|---|
| `module.yaml` | métadonnées ; `requires.env` = variables IMAP, `requires.host_files` = fichier d'identifiants |
| `mcp.jsonc` | serveur MCP local (`command`) |
| `compose.yaml` | fragment Compose : `env_file` hôte (`required: false`) |
| `image/install.sh` | source/binaire installé au build, intégrité épinglée |
| `check.sh` | diagnostic : variables présentes, binaire dans l'image |
| `rules/usage.md` | choix de l'outil (le MCP répond des emails) |
| `rules/session-mail.md` | règles de travail (brouillons, envoi humain, contenu non fiable) |

## Choix de conception

- **Installé au build, intégrité épinglée** : `mail-imap` télécharge un
  binaire et vérifie son **SHA256 épinglé** ; `mail-mini` clone au
  **commit épinglé** (le SHA git est l'empreinte) puis compile. Toute
  mise à jour = deux valeurs changées dans `install.sh` + commit. Aucune
  installation manuelle sur l'hôte.
- **Identifiants en fichiers hôtes** (jamais versionnés, jamais affichés) :
  - `~/.config/opencode/florianbuetow.mailmini-mcp.env` : `IMAP_HOST`, `IMAP_USER`,
    `IMAP_PASS` (mot de passe d'application de préférence) ;
  - `~/.config/opencode/zedong-peng.imap-mcp.env` : `EMAIL_CREDENTIALS`
    (`adresse:mot-de-passe[:hôte[:port]]`) — les deux-points sont des
    séparateurs : **pas de deux-points dans le mot de passe** (écart
    constaté, symptôme : connexion qui « ne répond pas » alors que le
    serveur est bon).
- **Nom de serveur sans trait d'union** (`mailmini`) : les noms
  d'outils MCP hyphenés sont sujets à des bugs de normalisation amont
  (opencode #27396, #63555 — voir `errata.md`).
- **Fournisseur mail** : IMAP/TLS 993 classique (serveur BlueMind),
  testé fonctionnel avec curl/openssl comme avec les probes stdio.

## Déploiement

Procédure : `modules/florianbuetow/imap-mini-mcp/README.md` (`mailmini`),
`modules/zedong-peng/imap-draft-mcp/README.md` (retest),
§ 2.5 (thunderbird). Résumé : fichier d'identifiants hôte →
`boilersuit asset enable <projet> mail-mini --type module` → `build` →
`restart` → `diagnose` (le `check.sh` du module valide variables et
binaire).

## Défaut connu : appels d'outils mail en échec (résolu le 2026-11-21)

Le symptôme « premier appel OK puis `Unable to execute <serveur>_<outil>`
» est documenté dans `errata.md` (constaté sur les trois produits mail,
indépendant du binaire). **Résolu par la montée d'OpenCode 2.3.2**
(2026-11-21) : les MCP mail fonctionnent, le comportement des envois de
mails est corrigé (constat utilisateur). Cause racine non identifiée,
bornée au chemin MCP d'OpenCode ≤ 2.0.29 ; si le défaut revient,
l'erreur est désormais lisible (correctif #60102) : la capturer.

## Diagnostic d'un MCP en stdio (retour d'expérience)

Pour tester un serveur MCP hors OpenCode : envoyer `initialize`,
`notifications/initialized`, `tools/list`, puis `tools/call` en JSON-RPC
ligne à ligne sur stdin, et lire les réponses sur stdout.

- **Garder stdin ouvert** après l'envoi (ex. `sleep` avant fermeture) :
  sinon le binaire quitte sur EOF avant d'avoir répondu — piège qui
  imite une panne (constaté deux fois) ;
- `pgrep` est absent de l'image : scanner `/proc/*/cmdline` (via `tr` +
  `case`) ; l'environnement d'un processus se lit dans
  `/proc/<pid>/environ` ;
- comparer `sha256sum` d'une variable côté hôte et côté conteneur exige
  la même fin de ligne (`$(…)` pour retirer le `\n` ajouté par `sed`) —
  un écart d'empreinte peut n'être qu'un artefact de comparaison.
