// Question d'ouverture de session « ticket GitLab » — plugin OpenCode v2.
//
// Porté par le module gitlab (modules/gitlab/plugin/). Le module charge ce
// plugin en même temps que son MCP ; il pose mécaniquement la question
// d'ouverture dès la création de chaque session, sans saisie utilisateur.
//
// Comportement :
// - à la création d'une session (événement `session.created`), injecte un
//   rappel qui force l'agent à poser la question d'ouverture ;
// - filet de sécurité : hook `prompt`, si l'événement a été raté ;
// - une seule fois par session (garde persistante `ctx.storage`) ;
// - jamais pour les sous-sessions (agents explore/plan, fork) ni si la
//   session hérite déjà d'un historique ;
// - respecte la « Condition » de la règle session-gitlab.md : projet avec
//   `repository.gitlab.url` renseigné ET serveur MCP `gitlab` actif.
//
// Le texte de la question est celui de la règle
// modules/gitlab/rules/session-gitlab.md (les deux doivent rester alignés).
import { readFileSync } from "node:fs"

const QUESTION =
  "Cette session est-elle liée à un ticket GitLab ? Si oui, donne-moi son numéro. Sinon, dis-moi simplement qu'il n'y a pas de ticket."

const DIRECTIVE =
  "⚠️ Ouverture de session (rappel automatique) — AVANT toute autre action, " +
  "pose à l'utilisateur la question d'ouverture ci-dessous (outil de question " +
  "si disponible), puis attends sa réponse avant de commencer quoi que ce soit " +
  "d'autre. Si l'utilisateur fournit déjà un ticket ou « pas de ticket » dans " +
  "son message, ne re-pose pas la question.\n\n« " + QUESTION + " »"

function log(...args) {
  try {
    console.log("[ticket-question]", ...args)
  } catch {}
}

// Condition 1 : le contexte projet référence un dépôt GitLab.
function projectHasGitlab(location) {
  try {
    const dir = (location && location.directory) || (location && location.project && location.project.directory)
    if (!dir) return false
    const text = readFileSync(dir + "/agent/context/project-context.yaml", "utf8")
    const idx = text.indexOf("\nrepository:")
    if (idx === -1) return false
    // Section `repository` : jusqu'à la prochaine clé de premier niveau.
    const rest = text.slice(idx + 1)
    const m = rest.match(/^repository:[\s\S]*?(?=\n\S|$)/)
    const section = m ? m[0] : rest
    return /gitlab:\s*\n(?:[^\n]*\n)*?\s*url:\s*["']?\S/.test(section)
  } catch {
    return false
  }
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

    // Garde : session « normale » uniquement (pas de sous-session ni fork).
    const isEligible = async (sessionID) => {
      try {
        const info = await ctx.session.get({ sessionID })
        if (!info) return false
        const parent = info.parentID || info.parent_id
        if (parent) return false // sous-agent, session enfant
        const history = await ctx.session.context({ sessionID })
        if (history && history.length > 0) return false // fork / reprise
        return true
      } catch {
        return true // en cas de doute, laisser la garde « une seule fois » trancher
      }
    }

    // Condition 2 : MCP gitlab disponible (nom « gitlab » dans la liste).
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

    const fire = async (sessionID, via) => {
      if (!sessionID) return
      if (await alreadyAsked(sessionID)) return
      if (!(await isEligible(sessionID))) return
      if (!(await gitlabMcpActive())) {
        log("question ignorée (" + via + ", " + sessionID + ") : MCP gitlab inactif")
        return
      }
      if (!projectHasGitlab(ctx.location)) {
        log("question ignorée (" + via + ", " + sessionID + ") : pas de repository.gitlab.url")
        return
      }
      await markAsked(sessionID)
      try {
        await ctx.session.prompt({ sessionID, text: DIRECTIVE, delivery: "queue" })
        log("question d'ouverture posée (" + via + ", " + sessionID + ")")
      } catch (e) {
        log("échec d'injection (" + via + "):", String(e))
      }
    }

    // 1) Déclenchement principal : création de session, sans saisie.
    const ctrl = new AbortController()
    void (async () => {
      try {
        for await (const ev of ctx.event.subscribe({ signal: ctrl.signal })) {
          if (String(ev && ev.type) !== "session.created") continue
          const sid = (ev.data && ev.data.sessionID) || (ev.durable && ev.durable.aggregateID)
          await fire(sid, "session.created")
        }
      } catch (e) {
        log("flux d'événements interrompu:", String(e))
      }
    })()

    // 2) Filet : si l'événement de création a été raté, insérer le rappel
    //    dans le premier prompt de la session (garantit la priorité de la
    //    question sur la demande de l'utilisateur).
    await ctx.session.hook("prompt", async (event) => {
      const sid = event && event.sessionID
      if (!sid || (await alreadyAsked(sid)) || !(await isEligible(sid))) return
      if (!(await gitlabMcpActive()) || !projectHasGitlab(ctx.location)) return
      await markAsked(sid)
      const original = (event.prompt && event.prompt.text) || ""
      event.prompt.text = DIRECTIVE + "\n\n---\n\n" + original
      log("question d'ouverture posée (prompt, " + sid + ")")
    })

    return () => ctrl.abort()
  },
}
