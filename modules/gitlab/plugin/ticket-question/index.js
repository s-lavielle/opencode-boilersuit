// Question d'ouverture « ticket GitLab » — plugin OpenCode v2.
//
// Porté par le module gitlab (modules/gitlab/plugin/). Le plugin complète la
// règle modules/gitlab/rules/session-gitlab.md (chargée via AGENTS.md) par un
// rappel MÉCANIQUE au premier tour de session :
//
// - au premier prompt de l'utilisateur, si son message ne contient ni numéro
//   de ticket ni « pas de ticket », un rappel (message synthétique, ou prompt
//   de repli) enjoint l'agent de poser la question d'ouverture et d'attendre
//   la réponse AVANT de commencer le travail demandé ;
// - si la demande contient un numéro de ticket : aucun rappel, la session est
//   renommée « #<iid> — <titre du ticket> » (API GitLab) ;
// - si le ticket ne ressortit pas du projet de la session (absence de dépôt
//   GitLab dans le contexte projet, ou ticket introuvable dans ce dépôt) :
//   pas de renommage et rappel « périmètre » injecté
//   (règle config/rules/perimetre-projet.md) ;
// - si la demande contient « pas de ticket » : rien n'est injecté ;
// - une seule fois par session (garde persistante `ctx.storage`) ;
// - jamais pour les sous-sessions (agents explore/plan, fork) ;
// - respecte la « Condition » de la règle : projet avec `repository.gitlab.url`
//   renseigné ET serveur MCP `gitlab` actif.
//
// La question est posée par l'agent via son outil `question` : elle s'affiche
// sous forme de liste de choix dans l'interface complète. Le texte de la
// question est celui de la règle session-gitlab.md (les deux doivent rester
// alignés).
//
// Renommage : outil `set_session_title` (pour l'agent, dès qu'il connaît le
// ticket) + renommage direct quand le numéro figure dans le premier prompt.
// Les deux écrivent le titre souhaité dans `ctx.storage` et le ré-imposent si
// l'auto-titre d'OpenCode venait l'écraser (événement `session.renamed`).
import { existsSync, readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import path from "node:path"

// La question d'ouverture n'est PAS dupliquée ici : son texte unique vit dans
// la règle modules/gitlab/rules/session-gitlab.md (source de vérité).

// La demande contient-elle déjà une réponse ? (numéro de ticket ou refus)
const ANSWERED = /\bticket\b\D{0,6}\d|\bpas\s+de\s+ticket\b|\bsans\s+ticket\b|\baucun(e)?\s+ticket\b/i

// Extraction du numéro de ticket depuis la demande.
const TICKET_NUM = /\bticket\b\D{0,6}(\d+)/i

function log(...args) {
  try {
    console.log("[ticket-question]", ...args)
  } catch {}
}

// Condition 1 : le contexte projet référence un dépôt GitLab.
// Le contexte vit à la racine projet (`agent/context/` n'est pas tracké :
// absent des worktrees) — on cherche donc depuis plusieurs racines
// candidates, puis en remontant depuis la location courante.
function findProjectContext(location) {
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
    try {
      const p = c + "/agent/context/project-context.yaml"
      return { path: p, text: readFileSync(p, "utf8") }
    } catch {}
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

function projectHasGitlab(text) {
  return fieldValue((repositorySection(text).match(/^\s*url:\s*(\S+)/m) || [])[1]) !== ''
}

// Valeur d'un champ YAML : guillemets retirés, chaîne vide si absente.
// Le squelette de contexte porte `url: ""` : une valeur vide vaut absence
// de dépôt GitLab déclaré.
function fieldValue(value) {
  return (value || '').trim().replace(/^["']+|["']+$/g, '')
}

// Condition 1 (tri-état : true / false / null = indéterminé).
function gitlabContext(location) {
  const found = findProjectContext(location)
  if (!found) return null
  return projectHasGitlab(found.text)
}

// Référence projet + base API depuis le contexte (project_id ou chemin d'URL).
function gitlabTarget(location) {
  const found = findProjectContext(location)
  if (!found) return null
  const sec = repositorySection(found.text)
  const url = fieldValue((sec.match(/url:\s*(\S+)/) || [])[1])
  const id = fieldValue((sec.match(/project_id:\s*(\S+)/) || [])[1])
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
}

export default {
  id: "gitlab-ticket-question",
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

    const setDesiredTitle = async (sessionID, title) => {
      try {
        await ctx.storage.set("title:" + sessionID, title)
      } catch {}
      try {
        await ctx.session.update({ sessionID, title })
        log("session renommée (" + sessionID + ") : " + title)
      } catch (e) {
        log("échec de renommage :", String(e))
      }
    }

    // Vérifie le périmètre du ticket et retourne son titre (règle
    // « Périmètre de session », config/rules/perimetre-projet.md) :
    // - 'ok'        : le ticket appartient au projet de la session ;
    // - 'no-repo'   : aucun dépôt GitLab n'est déclaré dans le contexte
    //                 projet — un ticket n'a rien à faire ici ;
    // - 'not-found' : le ticket n'existe pas dans le projet de la session ;
    // - 'unverified': vérification impossible (absence de token, erreur API).
    const checkTicket = async (iid) => {
      const target = gitlabTarget(ctx.location)
      const token = process.env.MCP_GITLAB_TOKEN || process.env.GITLAB_PERSONAL_ACCESS_TOKEN
      if (!target) return { status: "no-repo" }
      if (!token) return { status: "unverified", ref: target.ref }
      try {
        const res = await fetch(
          target.base + "/projects/" + encodeURIComponent(target.ref) + "/issues/" + encodeURIComponent(iid),
          { headers: { "PRIVATE-TOKEN": token } },
        )
        if (res.status === 404) return { status: "not-found", ref: target.ref }
        if (!res.ok) return { status: "unverified", ref: target.ref }
        const data = await res.json()
        return {
          status: "ok",
          ref: target.ref,
          title: data && data.title ? data.title : null,
        }
      } catch {
        return { status: "unverified", ref: target.ref }
      }
    }

    // Rappel « périmètre » quand le ticket ne ressortit pas du projet.
    const deliverScopeWarning = async (sessionID, iid, status, ref) => {
      const note = status === "no-repo"
        ? "⚠️ Périmètre — aucun dépôt GitLab n’est déclaré dans le contexte " +
          "projet de cette session : le ticket " + iid + " n’y a pas sa place. " +
          "Ne traite pas ce sujet ici ; signale-le à l’utilisateur (règle " +
          "« Périmètre de session »)."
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
      const check = await checkTicket(iid)
      if (check.status === "no-repo" || check.status === "not-found") {
        const via = await deliverScopeWarning(sessionID, iid, check.status, check.ref)
        log("ticket " + iid + " hors périmètre (" + check.status + ") : rappel injecté via " + via)
        return check
      }
      const title = check.title
      const short = title && title.length > 56 ? title.slice(0, 55) + "…" : title
      await setDesiredTitle(sessionID, "#" + iid + " — " + (short || "ticket GitLab"))
      return check
    }

    // Outil agent : renommage dès que le ticket est connu (couvre le cas
    // « réponse à la question » où le numéro n'est pas dans un prompt).
    // L'agent ne fournit que le NUMÉRO : le titre vient de l'API GitLab,
    // jamais d'une invention de l'agent.
    try {
      await ctx.tool.transform((editor) => {
        editor.add({
          name: "set_session_title",
          description:
            "Renomme la session en cours (titre d'onglet) d'après le ticket GitLab. À utiliser dès qu'un ticket est identifié. Fournir uniquement le numéro (iid) du ticket : le titre est récupéré automatiquement.",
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
                  "Aucun dépôt GitLab n’est déclaré dans le contexte projet : " +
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

    // Garde anti-écrasement : l'auto-titre d'OpenCode peut renommer la session
    // après nous ; on ré-impose le titre souhaité une fois.
    const ctrl = new AbortController()
    void (async () => {
      try {
        for await (const ev of ctx.event.subscribe({ signal: ctrl.signal })) {
          if (String(ev && ev.type) !== "session.renamed") continue
          const data = (ev && ev.data) || {}
          const sid = data.sessionID || (ev.durable && ev.durable.aggregateID)
          if (!sid) continue
          const wanted = await desiredTitle(sid)
          if (wanted && data.title !== wanted) {
            log("auto-titre détecté (" + sid + ") : ré-imposition de « " + wanted + " »")
            await setDesiredTitle(sid, wanted)
          }
        }
      } catch (e) {
        log("flux d'événements interrompu :", String(e))
      }
    })()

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

    // Condition 2 : MCP gitlab disponible.
    const gitlabMcpActive = async () => {
      try {
        const out = await ctx.mcp.list()
        const list = (out && out.data) || out || []
        const names = list.map((s) => (Array.isArray(s) ? s[0] : (s && (s.name || s.id)) || ""))
        return names.includes("gitlab")
      } catch {
        return false
      }
    }

    // Condition 3 : ouverture non orchestrée par les profils. Quand le
    // plugin `profiles` gère l'instance, la question du ticket n'a de
    // sens qu'APRÈS le choix du profil (sa règle session-gitlab arrive
    // avec lui) : le rappel post-activation de `profiles` déclenche alors
    // les ouvertures des règles du profil. Résultat : jamais de question
    // ticket avant le choix, ni pour un profil sans gitlab, ni en « pas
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
    const deliver = async (sid) => {
      const note =
        "⚠️ Rappel d'ouverture — applique maintenant la règle « Contexte de " +
        "session GitLab » : si la demande de l'utilisateur ne contient ni numéro " +
        "de ticket ni « pas de ticket », pose la question d'ouverture (outil de " +
        "question si disponible) et attends sa réponse AVANT de commencer le " +
        "travail. Sinon, ignore ce rappel."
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
      if (!(await gitlabMcpActive())) {
        log("rappel ignoré (" + sid + ") : MCP gitlab inactif")
        return
      }
      const ctxGitlab = gitlabContext(ctx.location)
      if (ctxGitlab === false) {
        log("rappel ignoré (" + sid + ") : pas de repository.gitlab.url")
        return
      }
      if (profilesManaged()) {
        log("rappel différé (" + sid + ") : ouverture orchestrée par les profils")
        return
      }
      await markAsked(sid)
      const via = await deliver(sid)
      log("rappel d'ouverture injecté (" + sid + ") via " + via)
    })
  },
}
