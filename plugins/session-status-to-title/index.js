// Question d'ouverture « ticket » — plugin OpenCode v2.
//
// Plugin CŒUR (plugins/ du dépôt) : installé sur toute instance, il ne se
// réveille que si les settings du projet déclare une forge (repository.gitlab /
// repository.github) et que son MCP est actif. Il complète les règles
// modules/zereight/mcp-gitlab/rules/session-gitlab.md et
// modules/github/github-mcp-server/rules/session-github.md (chargées via AGENTS.md) par un
// rappel MÉCANIQUE au premier tour de session :
//
// - au premier prompt de l'utilisateur, si son message ne contient ni numéro
//   de ticket ni « pas de ticket », un rappel (message synthétique, ou prompt
//   de repli) enjoint l'agent de poser la question d'ouverture et d'attendre
//   la réponse AVANT de commencer le travail demandé ;
// - si la demande contient un numéro de ticket : aucun rappel, la session est
//   renommée « #<numéro> — <titre du ticket> » (API de la forge) ;
// - si le ticket ne ressortit pas du projet de la session (absence de dépôt
//   dans les settings du projet, ou ticket introuvable dans ce dépôt) :
//   pas de renommage et rappel « périmètre » injecté
//   (règle config/rules/perimetre-projet.md) ;
// - si la demande contient « pas de ticket » : rien n'est injecté ;
// - une seule fois par session (garde persistante `ctx.storage`) ;
// - jamais pour les sous-sessions (agents explore/plan, fork) ;
// - respecte la « Condition » des règles : dépôt déclaré dans le contexte
//   projet ET serveur MCP de la forge actif.
//
// MULTI-FOURNISSEUR : le plugin est un consommateur « lire le ticket de la
// session », pas un client de forge. Chaque fournisseur (GitLab, GitHub)
// apporte son adaptateur (settings, API, jeton, libellés) ; la sélection est
// déterministe (gitlab puis github) et suit les settings du projet. Le modèle de
// compétences (knowledge/project/systeme-dependances.md) le décrit déjà
// comme un consommateur de la compétence `forge` : aucun couplage à un nom
// de module.
//
// La question d'ouverture n'est PAS dupliquée ici : son texte unique vit
// dans les règles session-gitlab.md / session-github.md (source de vérité).
//
// Renommage : outil `set_session_title` (pour l'agent, dès qu'il connaît le
// ticket) + renommage direct quand le numéro figure dans le premier prompt.
// Les deux écrivent le titre souhaité dans `ctx.storage` et le ré-imposent si
// l'auto-titre d'OpenCode venait l'écraser (événement `session.renamed`).
//
// MARQUEURS D'ÉTAT (règle `rules/titre-session.md`) : les préfixes « ▶ »
// (exécution en cours), « ? » (attente utilisateur), « ✕ » (interrompu)
// et « ✓ » (plus de sujet en cours) sont posés par CE plugin sur
// événements, jamais par la discipline de l'agent. Sémantique « cycle
// d'exécution » (arbitrage 2026-12-15) : le marqueur suit le cycle de
// l'exécution, pas les outils — ce qui couvre les questions posées en
// prose, invisibles pour l'outil `question` :
// - `▶` : `session.execution.started` — l'exécution tourne ;
// - `?`  : fin de tour (`execution.succeeded` / `failed`) — la session
//   attend l'utilisateur ; aussi l'outil `question`, retiré à sa réponse ;
// - `✕` : `session.execution.interrupted` (utilisateur ou agent) ;
// - `✓` : invocation du skill `fin-session` — DEUX déclencheurs : l'outil
//   `skill` (chemin réel de la session : il n'émet aucun événement,
//   constat 2026-12-14) et l'événement `session.skill.activated` (route
//   API /skill).
// Un nouveau sujet (prompt utilisateur après `✓`) retire le préfixe. Un
// renommage manuel reste possible : il tient l'intitulé (le marqueur
// courant est préservé) ou change d'état s'il porte un marqueur.
import { existsSync, readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import path from "node:path"

// La demande contient-elle déjà une réponse ? (numéro de ticket ou refus)
const ANSWERED = /\bticket\b\D{0,6}\d|\bpas\s+de\s+ticket\b|\bsans\s+ticket\b|\baucun(e)?\s+ticket\b/i

// Extraction du numéro de ticket depuis la demande.
const TICKET_NUM = /\bticket\b\D{0,6}(\d+)/i

function log(...args) {
  try {
    console.log("[session-status-to-title]", ...args)
  } catch {}
}

// Condition 1 : les settings du projet référencent un dépôt de forge.
// Le miroir vit dans `agent/settings/` (pas tracké partout :
// absent des worktrees) — on cherche donc depuis plusieurs racines
// candidates, puis en remontant depuis la location courante.
function findProjectSettings(location) {
  const candidates = []
  if (process.env.OPENCODE_PROJECT) candidates.push(process.env.OPENCODE_PROJECT)
  const proj = (location && location.project) || {}
  if (proj.canonical) candidates.push(proj.canonical)
  if (proj.directory) candidates.push(proj.directory)
  let dir = (location && location.directory) || proj.directory
  // Remonte jusqu'à la racine (les worktrees vivent dans <projet>/.worktrees/).
  for (let i = 0; i < 6 && dir; i++) {
    candidates.push(dir)
    const parent = dir.replace(/\/[^/]+\/?$/, "")
    if (parent === dir || !parent) break
    dir = parent
  }
  for (const c of candidates) {
    for (const p of [
      c + "/agent/settings/project-settings.yaml",
      // Repli de lecture (une version) : avant migration, l'ancien nom.
      c + "/agent/context/project-context.yaml",
    ]) {
      try {
        return { path: p, text: readFileSync(p, "utf8") }
      } catch {}
    }
  }
  return null
}

function repositorySection(text) {
  const idx = text.indexOf("\nrepository:")
  if (idx === -1) return ""
  const rest = text.slice(idx + 1)
  const m = rest.match(/^repository:[\s\S]*?(?=\n\S|$)/)
  return m ? m[0] : rest
}

// Sous-section d'un fournisseur dans `repository:` (`gitlab:` / `github:`).
// La section peut porter les deux forges : ne jamais prendre « le premier
// url: » — on découpe par clé de premier niveau.
function repositorySubsection(text, key) {
  const sec = repositorySection(text)
  if (!sec) return ""
  const out = []
  let inside = false
  for (const line of sec.split("\n")) {
    const m = line.match(/^  ([A-Za-z0-9_-]+):/)
    if (m) {
      inside = m[1] === key
      if (inside) out.push(line)
      continue
    }
    if (!inside) continue
    if (line.trim() === "" || /^\s+\S/.test(line)) {
      out.push(line)
      continue
    }
    inside = false
  }
  return out.join("\n")
}

// Valeur d'un champ YAML : guillemets retirés, chaîne vide si absente.
// Le squelette de contexte porte `url: ""` : une valeur vide vaut absence
// de dépôt déclaré.
function fieldValue(value) {
  return (value || '').trim().replace(/^["']+|["']+$/g, '')
}

function fieldOf(sec, name) {
  return fieldValue((sec.match(new RegExp(name + ":\\s*(\\S+)")) || [])[1])
}

// ---------------------------------------------------------- fournisseurs
//
// Chaque adaptateur décrit sa forge : libellés, MCP, jeton(s), dérivation de
// la cible API depuis les settings du projet, et appel du ticket. Rien d'autre
// du plugin ne connaît une forge.

const PROVIDERS = {
  gitlab: {
    label: "GitLab",
    ruleName: "Contexte de session GitLab",
    mcpName: "zereight/mcp-gitlab",
    fallbackTitle: "ticket GitLab",
    token: () =>
      process.env.MCP_GITLAB_TOKEN || process.env.GITLAB_PERSONAL_ACCESS_TOKEN,
    // Cible API : origin + /api/v4 ; référence = project_id ou chemin d'URL.
    target: (sec) => {
      const url = fieldOf(sec, "url")
      const id = fieldOf(sec, "project_id")
      if (!url && !id) return null
      let base = "https://gitlab.makina-corpus.net/api/v4"
      let ref = id
      try {
        const u = new URL(url)
        base = u.origin + "/api/v4"
        if (!ref) ref = decodeURIComponent(u.pathname.replace(/^\/+|\/+$/g, ""))
      } catch {}
      if (!ref) return null
      return { base, ref }
    },
    fetchIssue: async (target, iid, token) => {
      const res = await fetch(
        target.base + "/projects/" + encodeURIComponent(target.ref) +
          "/issues/" + encodeURIComponent(iid),
        { headers: { "PRIVATE-TOKEN": token } },
      )
      if (res.status === 404) return { status: "not-found" }
      if (!res.ok) return { status: "unverified" }
      const data = await res.json()
      return { status: "ok", title: data && data.title ? data.title : null }
    },
  },
  github: {
    label: "GitHub",
    ruleName: "Contexte de session GitHub",
    mcpName: "github/github-mcp-server",
    fallbackTitle: "ticket GitHub",
    token: () =>
      process.env.MCP_GITHUB_TOKEN || process.env.GITHUB_PERSONAL_ACCESS_TOKEN,
    // Cible API : api.github.com (ou <host>/api/v3 pour GHE) ;
    // référence = repo « compte/nom » ou chemin d'URL.
    target: (sec) => {
      const url = fieldOf(sec, "url")
      let repo = fieldOf(sec, "repo")
      if (!url && !repo) return null
      let base = "https://api.github.com"
      try {
        const u = new URL(url)
        if (u.hostname !== "github.com" && u.hostname !== "www.github.com") {
          base = u.origin + "/api/v3"
        }
        if (!repo) repo = decodeURIComponent(u.pathname.replace(/^\/+|\/+$/g, ""))
      } catch {}
      if (!repo) return null
      return { base, ref: repo }
    },
    fetchIssue: async (target, iid, token) => {
      const res = await fetch(
        target.base + "/repos/" + target.ref + "/issues/" + encodeURIComponent(iid),
        {
          headers: {
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
          },
        },
      )
      if (res.status === 404) return { status: "not-found" }
      if (!res.ok) return { status: "unverified" }
      const data = await res.json()
      return { status: "ok", title: data && data.title ? data.title : null }
    },
  },
}

// Ordre de priorité déterministe quand les deux forges sont déclarées
// (cas marginal) : jamais de devinette.
const ORDER = ["gitlab", "github"]

// Condition 1 (tri-état : true / false / null = indéterminé) par fournisseur.
// Le suivi n'a lieu que si `repository.<forge>.url` est renseigné (même
// sémantique que la « Condition » des règles session-*.md).
function providerContext(location, key) {
  const found = findProjectSettings(location)
  if (!found) return null
  return fieldOf(repositorySubsection(found.text, key), "url") !== ""
}

function targetOf(location, key) {
  const found = findProjectSettings(location)
  if (!found) return null
  return PROVIDERS[key].target(repositorySubsection(found.text, key))
}

// Fournisseurs déclarés dans les settings du projet (url renseignée).
function declaredProviders(location) {
  return ORDER.filter((k) => providerContext(location, k) === true)
}

// Fournisseur de résolution de ticket : le premier déclaré.
function ticketProvider(location) {
  return declaredProviders(location)[0] || null
}

export default {
  id: "session-status-to-title",
  async setup(ctx) {
    const alreadyAsked = async (sessionID) => {
      try {
        return Boolean(await ctx.storage.get("asked:" + sessionID))
      } catch {
        return false
      }
    }
    const markAsked = async (sessionID) => {
      try {
        await ctx.storage.set("asked:" + sessionID, true)
      } catch {}
    }

    // --- Renommage de session -------------------------------

    const desiredTitle = async (sessionID) => {
      try {
        return await ctx.storage.get("title:" + sessionID)
      } catch {
        return undefined
      }
    }

    const storeDesiredTitle = async (sessionID, title) => {
      try {
        await ctx.storage.set("title:" + sessionID, title)
      } catch {}
    }

    const setDesiredTitle = async (sessionID, title) => {
      await storeDesiredTitle(sessionID, title)
      try {
        await ctx.session.update({ sessionID, title })
        log("session renommée (" + sessionID + ") : " + title)
      } catch (e) {
        log("échec de renommage :", String(e))
      }
    }

    // --- Marqueurs d'état (règle `rules/titre-session.md`) -------
    //
    // Moteur de marqueurs : les préfixes « ▶ », « ? », « ✓ » sont posés
    // par le plugin sur événements (voir le bandeau d'en-tête). L'état
    // par session vit dans `ctx.storage` ; le titre affiché est
    // « <marqueur> <intitulé> », l'intitulé seul étant conservé en base.
    // L'ancien compteur d'étapes « [n/m] » est retiré de la règle : il
    // reste reconnu par STATUS_MARK pour normaliser les vieux titres.
    const MARKERS = { working: "▶", waiting: "?", interrupted: "✕", done: "✓" }
    const MODE_OF_MARKER = { "▶": "working", "?": "waiting", "✕": "interrupted", "✓": "done" }

    // Un préfixe d'état est un marqueur (espace optionnel — les formes
    // compactes « ▶[1/5] … », « ✓terminé » sont des renommages
    // volontaires, pas des auto-titres) ou un compteur hérité « [n/m] ».
    const STATUS_MARK = /^\s*(?:[✓?▶✕]\s*|\[\d+\/\d+\]\s*)+/

    const markState = async (sessionID) => {
      try {
        return (await ctx.storage.get("mark:" + sessionID)) || { mode: "idle", base: "" }
      } catch {
        return { mode: "idle", base: "" }
      }
    }
    const saveMark = async (sessionID, st) => {
      try {
        await ctx.storage.set("mark:" + sessionID, st)
      } catch {}
    }
    const baseOf = (title) => String(title || "").replace(STATUS_MARK, "").trim()
    const markerOf = (title) => {
      const m = String(title || "").match(/^\s*([✓?▶✕])/)
      return m ? m[1] : ""
    }

    // Titre réellement affiché de la session. Le plugin ne connaît que ce
    // qu'il a lui-même écrit (storage) : une session neuve — ou un titre
    // déjà écrasé — ne lui est connu qu'ici.
    const currentTitle = async (sessionID) => {
      try {
        const info = await ctx.session.get({ sessionID })
        return String((info && info.title) || "")
      } catch {
        return ""
      }
    }

    // Ré-écriture du titre à partir de l'état : « <marqueur> <intitulé> ».
    // Un marqueur SANS intitulé n'écrit jamais rien : écrire « ▶ » seul
    // supprimerait le titre de la session (constat 2026-12-12 : les
    // onglets se résumaient au caractère, l'intitulé détruit). Sans
    // intitulé en storage, on reprend celui réellement affiché.
    const applyMark = async (sessionID) => {
      const st = await markState(sessionID)
      const marker = MARKERS[st.mode] || ""
      const wanted = await desiredTitle(sessionID)
      let base = st.base || baseOf(wanted)
      if (!base) base = baseOf(await currentTitle(sessionID))
      const title = [marker, base].filter(Boolean).join(" ")
      if (!title || !base || title === wanted) return
      await setDesiredTitle(sessionID, title)
    }

    // Transition d'état (idle / working / waiting / done).
    const transition = async (sessionID, mode, opts) => {
      const st = await markState(sessionID)
      const o = opts || {}
      await saveMark(sessionID, {
        mode,
        base: o.base !== undefined ? o.base : st.base,
        resume: o.resume !== undefined ? o.resume : st.resume,
      })
      await applyMark(sessionID)
    }

    // Renommage volontaire par un outil (`session_rename`) : l'événement
    // `session.renamed` qui suit n'est pas un auto-titre à combattre. Un
    // renommage par outil marque le drapeau ; la garde le consomme.
    const voluntaryAt = new Map()
    const flagVoluntary = (sessionID) => {
      voluntaryAt.set(sessionID, Date.now())
    }
    const takeVoluntary = (sessionID) => {
      const t = voluntaryAt.get(sessionID)
      if (!t) return false
      voluntaryAt.delete(sessionID)
      return Date.now() - t < 10000
    }

    // Classification des outils pour les marqueurs. `question` est une
    // interaction attendue ; les outils de renommage ne sont pas du
    // travail ; `skill` charge des instructions (méta-outil, il ne pousse
    // pas « ▶ ») ; tout le reste (shell, fichiers, MCP, sous-agents…) l'est.
    const isQuestionTool = (name) => /(^|\.)question$/.test(String(name || ""))
    const isRenameTool = (name) =>
      /(^|\.)session_rename$|set_session_title$/.test(String(name || ""))
    const isSkillTool = (name) => /(^|\.)skill$/.test(String(name || ""))
    // `fin-session` = fin de sujet (« ✓ »). L'outil `skill` ne déclenche
    // AUCUN événement `session.skill.activated` (constat 2026-12-14) :
    // c'est ici, sur l'input de l'outil, que le déclencheur réel vit —
    // l'événement couvre le chemin API /skill (voir le bus d'événements).
    const isFinSessionSkill = (input) =>
      /(^|\/)fin-session$/.test(String((input && (input.id || input.name)) || ""))

    // Vérifie le périmètre du ticket et retourne son titre (règle
    // « Périmètre de session », config/rules/perimetre-projet.md) :
    // - 'ok'        : le ticket appartient au projet de la session ;
    // - 'no-repo'   : aucun dépôt de forge n'est déclaré dans le contexte
    //                 projet — un ticket n'a rien à faire ici ;
    // - 'not-found' : le ticket n'existe pas dans le projet de la session ;
    // - 'unverified': vérification impossible (absence de token, erreur API).
    const checkTicket = async (iid, key) => {
      const provider = PROVIDERS[key]
      const target = targetOf(ctx.location, key)
      const token = provider.token()
      if (!target) return { status: "no-repo", provider: key }
      if (!token) return { status: "unverified", ref: target.ref, provider: key }
      try {
        const r = await provider.fetchIssue(target, iid, token)
        return { ...r, ref: target.ref, provider: key }
      } catch {
        return { status: "unverified", ref: target.ref, provider: key }
      }
    }

    // Rappel « périmètre » quand le ticket ne ressortit pas du projet.
    const deliverScopeWarning = async (sessionID, iid, status, ref) => {
      const note = status === "no-repo"
        ? "⚠️ Périmètre — aucun dépôt de forge (GitLab / GitHub) n’est " +
          "déclaré dans les settings du projet de cette session : le ticket " +
          iid + " n’y a pas sa place. Ne traite pas ce sujet ici ; " +
          "signale-le à l’utilisateur (règle « Périmètre de session »)."
        : "⚠️ Périmètre — le ticket " + iid + " n’existe pas dans le projet de " +
          "cette session (" + ref + ") : il concerne probablement un autre " +
          "projet. Ne traite pas ce sujet ici ; signale-le à l’utilisateur " +
          "(règle « Périmètre de session »)."
      try {
        if (typeof ctx.session.synthetic === "function") {
          await ctx.session.synthetic({ sessionID, text: note })
          return "synthetic"
        }
      } catch (e) {
        log("synthetic échoué :", String(e))
      }
      try {
        await ctx.session.prompt({ sessionID, text: note, delivery: "queue" })
        return "prompt"
      } catch (e) {
        log("échec d’injection :", String(e))
        return "échec"
      }
    }

    const renameFromTicket = async (sessionID, iid) => {
      const key = ticketProvider(ctx.location)
      if (!key) {
        const via = await deliverScopeWarning(sessionID, iid, "no-repo", "")
        log("ticket " + iid + " hors périmètre (no-repo) : rappel injecté via " + via)
        return { status: "no-repo", provider: null }
      }
      const check = await checkTicket(iid, key)
      if (check.status === "no-repo" || check.status === "not-found") {
        const via = await deliverScopeWarning(sessionID, iid, check.status, check.ref)
        log("ticket " + iid + " hors périmètre (" + check.status + ") : rappel injecté via " + via)
        return check
      }
      const title = check.title
      const short = title && title.length > 56 ? title.slice(0, 55) + "…" : title
      // Le titre du ticket devient l'intitulé ; le marqueur d'état
      // courant est préservé (« ▶ #12 — … » en travail).
      const st = await markState(sessionID)
      await saveMark(sessionID, {
        ...st,
        base: "#" + iid + " — " + (short || PROVIDERS[key].fallbackTitle),
      })
      await applyMark(sessionID)
      return check
    }

    // Outil agent : renommage dès que le ticket est connu (couvre le cas
    // « réponse à la question » où le numéro n'est pas dans un prompt).
    // L'agent ne fournit que le NUMÉRO : le titre vient de l'API de la forge,
    // jamais d'une invention de l'agent.
    try {
      await ctx.tool.transform((editor) => {
        editor.add({
          name: "set_session_title",
          description:
            "Renomme la session en cours (titre d'onglet) d'après le ticket de la forge (GitLab ou GitHub). À utiliser dès qu'un ticket est identifié. Fournir uniquement le numéro du ticket : le titre est récupéré automatiquement.",
          input: {
            type: "object",
            properties: { iid: { type: "string" } },
            required: ["iid"],
            additionalProperties: false,
          },
          execute: async (input, context) => {
            const sid = context && context.sessionID
            if (!sid) return { content: "Session inconnue." }
            const iid = String(input.iid).replace(/^[#\s]+/, "")
            const check = await renameFromTicket(sid, iid)
            if (check.status === "no-repo") {
              return {
                content:
                  "Aucun dépôt de forge n’est déclaré dans les settings du projet : " +
                  "le ticket " + iid + " ne peut pas être traité dans cette " +
                  "session. Rappel « périmètre » injecté — signale-le à " +
                  "l’utilisateur (règle « Périmètre de session »).",
              }
            }
            if (check.status === "not-found") {
              return {
                content:
                  "Le ticket " + iid + " n’existe pas dans le projet de cette " +
                  "session (" + check.ref + ") : sujet probablement hors " +
                  "projet. Rappel « périmètre » injecté — signale-le à " +
                  "l’utilisateur (règle « Périmètre de session »).",
              }
            }
            return { content: "Session renommée d'après le ticket " + iid + "." }
          },
        })
      })
    } catch (e) {
      log("enregistrement de l'outil impossible :", String(e))
    }

    // --- Pose des marqueurs sur événements ----------------------
    //
    // `?` : l'outil `question` est une interaction attendue — posé à
    // l'appel, retiré à la réponse (retour au marqueur précédent).
    // `▶` : tout autre outil est un travail en cours.
    try {
      await ctx.tool.hook("execute.before", async (h) => {
        const sid = h && h.sessionID
        if (!sid) return
        if (isQuestionTool(h.tool)) {
          const st = await markState(sid)
          if (st.mode === "waiting") return
          await transition(sid, "waiting", { resume: st.mode })
          return
        }
        if (isRenameTool(h.tool)) {
          // `session_rename` (renommage agent) : volontaire. Le
          // renommage par ticket passe par notre propre écriture de
          // titre, déjà ignorée par la garde.
          if (/(^|\.)session_rename$/.test(String(h.tool || ""))) flagVoluntary(sid)
          return
        }
        if (isSkillTool(h.tool)) {
          // Méta-outil : pas de marqueur — sauf fin-session, fin de sujet.
          if (isFinSessionSkill(h.input)) {
            log("fin-session invoquée (" + sid + ") : fin de sujet")
            await transition(sid, "done")
          }
          return
        }
        // Rien d'autre : « ▶ » suit le cycle d'exécution (événement
        // `session.execution.started`), pas les outils.
      })
      await ctx.tool.hook("execute.after", async (h) => {
        const sid = h && h.sessionID
        if (!sid || !isQuestionTool(h.tool)) return
        const st = await markState(sid)
        if (st.mode !== "waiting") return
        // La réponse relance le travail : retour au marqueur précédent
        // (« ✓ » s'il s'agissait de la question de clôture, « ▶ » sinon —
        // l'exécution tourne de nouveau).
        const back = st.resume === "waiting" || !st.resume ? "working" : st.resume
        await transition(sid, back, { resume: undefined })
      })
    } catch (e) {
      log("hooks d'outils indisponibles :", String(e))
    }

    // `✓` : la clôture passe par le skill `fin-session` (règle
    // `rules/titre-session.md`). Hors skill (« la session est terminée »),
    // un renommage manuel « ✓ … » reste reconnu par la garde.
    //
    // Garde anti-écrasement : l'auto-titre d'OpenCode peut renommer la
    // session après nous ; il est distingué d'un renommage volontaire :
    // - un renommage par outil (`session_rename`) est volontaire : il tient
    //   l'intitulé (marqueur courant préservé) ou change d'état s'il porte
    //   un marqueur ;
    // - un titre marqué (« ✓ », « ? », « ▶ », compteur hérité « [n/m] »),
    //   même hors outil, est un renommage d'état : adopté ;
    // - un titre nu sans renommage volontaire est un auto-titre : son texte
    //   devient le nouvel intitulé, le marqueur courant est ré-imposé ;
    // - sans marqueur courant ni titre souhaité, le titre est adopté.
    const ctrl = new AbortController()
    void (async () => {
      try {
        for await (const ev of ctx.event.subscribe({ signal: ctrl.signal })) {
          const type = String(ev && ev.type)
          const data = (ev && ev.data) || {}
          const sid = data.sessionID || (ev.durable && ev.durable.aggregateID)
          if (!sid) continue

          if (type === "session.execution.started") {
            // L'exécution tourne : « ▶ ». « ✓ » tient jusqu'au prochain
            // sujet, il n'est pas remplacé par une exécution de clôture.
            const st = await markState(sid)
            if (st.mode !== "working" && st.mode !== "done") {
              await transition(sid, "working", { resume: undefined })
            }
            continue
          }
          if (type === "session.execution.succeeded" ||
              type === "session.execution.failed") {
            // Tour terminé (réussi ou en échec) : la session attend
            // l'utilisateur — « ? », y compris les questions posées en
            // prose que l'outil `question` ne voit pas (constat
            // 2026-12-15).
            const st = await markState(sid)
            if (st.mode !== "waiting" && st.mode !== "done") {
              log("tour terminé (" + sid + ") : attente utilisateur")
              await transition(sid, "waiting", { resume: undefined })
            }
            continue
          }
          if (type === "session.execution.interrupted") {
            // Interruption — utilisateur ou agent, cause quelconque.
            const st = await markState(sid)
            if (st.mode !== "interrupted") {
              log("exécution interrompue (" + sid + ", " + String(data.reason || "?") + ")")
              await transition(sid, "interrupted")
            }
            continue
          }
          if (type === "session.skill.activated") {
            // Chemin API /skill : l'outil `skill` de session ne déclenche
            // pas cet événement (son déclencheur vit dans le hook d'outils).
            if (/(^|\/)fin-session$/.test(String(data.name || data.id || ""))) {
              log("fin-session invoquée (" + sid + ") : fin de sujet")
              await transition(sid, "done")
            }
            continue
          }
          if (type !== "session.renamed") continue

          const wanted = await desiredTitle(sid)
          const title = String(data.title || "")
          const voluntary = takeVoluntary(sid)
          if (title === wanted) continue
          const st = await markState(sid)

          if (voluntary) {
            const mk = markerOf(title)
            log("renommage volontaire (" + sid + ") : « " + title + " »")
            await saveMark(sid, {
              mode: mk ? MODE_OF_MARKER[mk] : st.mode,
              base: baseOf(title),
            })
            await storeDesiredTitle(sid, title)
            continue
          }
          if (STATUS_MARK.test(title)) {
            const mk = markerOf(title)
            log("renommage d'état (" + sid + ") : « " + title + " »")
            await saveMark(sid, {
              mode: mk ? MODE_OF_MARKER[mk] : st.mode,
              base: baseOf(title),
            })
            await storeDesiredTitle(sid, title)
            continue
          }

          // Titre nu, non volontaire : auto-titre. Son texte devient le
          // nouvel intitulé et le marqueur courant est préservé.
          if (st.mode && MARKERS[st.mode]) {
            const base = baseOf(title) || st.base
            log("auto-titre (" + sid + ") : intitulé « " + base +
              " », marqueur « " + MARKERS[st.mode] + " » préservé")
            await saveMark(sid, { mode: st.mode, base })
            await applyMark(sid)
            continue
          }
          // Ré-imposition seulement si `wanted` porte un intitulé réel
          // (titre de ticket, renommage) : un titre souhaité réduit à un
          // marqueur nu (« ▶ », « ? » — reste d'un écrasement) n'a rien à
          // défendre, l'auto-titre devient l'intitulé (constat 2026-12-12 :
          // l'auto-titre était ré-écrasé par le marqueur nu).
          if (wanted && baseOf(wanted)) {
            log("auto-titre détecté (" + sid + ") : ré-imposition de « " + wanted + " »")
            await setDesiredTitle(sid, wanted)
            continue
          }
          await storeDesiredTitle(sid, title)
        }
      } catch (e) {
        log("flux d'événements interrompu :", String(e))
      }
    })()

    // Nouveau sujet : un prompt utilisateur qui suit « ✓ » retire le
    // préfixe — action du plugin, pas un effet attendu de l'agent. Une
    // reprise après « ✕ » retire le préfixe aussi, mais garde l'intitulé :
    // c'est le même sujet qui reprend, pas un nouveau.
    await ctx.session.hook("prompt", async (event) => {
      const sid = event && event.sessionID
      if (!sid) return
      const st = await markState(sid)
      if (st.mode === "done") {
        log("nouveau sujet (" + sid + ") : préfixe retiré")
        await transition(sid, "idle", { base: "", resume: undefined })
        return
      }
      if (st.mode === "interrupted") {
        log("reprise après interruption (" + sid + ") : préfixe retiré")
        await transition(sid, "idle", { resume: undefined })
      }
    })

    // --- Rappel d'ouverture (premier prompt) ----------------

    // Garde : premier message d'une session « normale » uniquement
    // (pas de sous-session ni fork, pas de session déjà en cours).
    const isEligible = async (sessionID) => {
      try {
        const info = await ctx.session.get({ sessionID })
        if (!info) return true
        const parent = info.parentID || info.parent_id
        if (parent) return false // sous-agent, session enfant
        // Le hook tourne AVANT admission : si l'historique contient déjà des
        // messages, ce n'est pas le premier tour de la session.
        const history = await ctx.session.context({ sessionID })
        if (history && history.length > 0) return false
        return true
      } catch {
        return true
      }
    }

    // Condition 2 : MCP de la forge disponible.
    const mcpActive = async (name) => {
      try {
        const out = await ctx.mcp.list()
        const list = (out && out.data) || out || []
        const names = list.map((s) => (Array.isArray(s) ? s[0] : (s && (s.name || s.id)) || ""))
        return names.includes(name)
      } catch {
        return false
      }
    }

    // Fournisseur du rappel d'ouverture : déclaré dans le contexte ET MCP
    // actif (la « Condition » des règles session-*.md).
    const activeProvider = async () => {
      for (const key of declaredProviders(ctx.location)) {
        if (await mcpActive(PROVIDERS[key].mcpName)) return key
      }
      return null
    }

    // Condition 3 : ouverture non orchestrée par les profils. Quand le
    // plugin `profiles` gère l'instance, la question du ticket n'a de
    // sens qu'APRÈS le choix du profil (sa règle session-*.md arrive avec
    // lui) : le rappel post-activation de `profiles` déclenche alors
    // les ouvertures des règles du profil. Résultat : jamais de question
    // ticket avant le choix, ni pour un profil sans forge, ni en « pas
    // de profil ».
    const profilesManaged = () => {
      try {
        let dir = path.dirname(fileURLToPath(import.meta.url))
        for (let i = 0; i < 6; i++) {
          if (existsSync(path.join(dir, "plugins", "profiles", "data.json"))) {
            return true
          }
          const parent = path.dirname(dir)
          if (parent === dir) break
          dir = parent
        }
      } catch {
        /* repli : comportement historique */
      }
      return false
    }

    // Rappel injecté au premier tour. Mécanisme : `synthetic` (message hors
    // conversation utilisateur) si disponible, sinon `prompt` (repli visible).
    const deliver = async (sid, key) => {
      const note =
        "⚠️ Rappel d'ouverture — applique maintenant la règle « " +
        PROVIDERS[key].ruleName + " » : si la demande de l'utilisateur ne " +
        "contient ni numéro de ticket ni « pas de ticket », pose la question " +
        "d'ouverture (outil de question si disponible) et attends sa réponse " +
        "AVANT de commencer le travail. Sinon, ignore ce rappel."
      try {
        if (typeof ctx.session.synthetic === "function") {
          await ctx.session.synthetic({ sessionID: sid, text: note })
          return "synthetic"
        }
      } catch (e) {
        log("synthetic échoué :", String(e))
      }
      try {
        await ctx.session.prompt({ sessionID: sid, text: note, delivery: "queue" })
        return "prompt"
      } catch (e) {
        log("échec d'injection :", String(e))
        return "échec"
      }
    }

    await ctx.session.hook("prompt", async (event) => {
      const sid = event && event.sessionID
      if (!sid || !(await isEligible(sid))) return
      const text = (event.prompt && event.prompt.text) || ""

      // Ticket fourni dans la demande : renommage, aucun rappel.
      const m = TICKET_NUM.exec(text)
      if (m) {
        if (!(await alreadyAsked(sid))) await markAsked(sid)
        await renameFromTicket(sid, m[1])
        log("ticket " + m[1] + " détecté dans la demande (" + sid + ") : rappel inutile")
        return
      }

      // Refus explicite : rien à faire.
      if (ANSWERED.test(text)) {
        log("rappel ignoré (" + sid + ") : « pas de ticket » dans la demande")
        return
      }

      // Sinon : rappel d'ouverture (si conditions réunies).
      if (await alreadyAsked(sid)) return
      const key = await activeProvider()
      if (!key) {
        log("rappel ignoré (" + sid + ") : aucune forge déclarée avec MCP actif")
        return
      }
      if (profilesManaged()) {
        log("rappel différé (" + sid + ") : ouverture orchestrée par les profils")
        return
      }
      await markAsked(sid)
      const via = await deliver(sid, key)
      log("rappel d'ouverture injecté (" + sid + ") via " + via + " (" + key + ")")
    })
  },
}
