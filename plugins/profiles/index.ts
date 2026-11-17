// Plugin `profiles` — profils de session.
//
// Installé par `opencode-project-py profile generate <projet>` (ou la
// synchro) dans `<config-dir>/plugins/profiles/`, avec son `data.json` :
// profils, fermetures de dépendances précalculées, table des serveurs
// MCP par module. Le plugin ne dépend ni du checkout opencode-docker ni
// de la CLI : sûr en mode container.
//
// `profile_activate` charge les dispositifs du profil en entrées
// d'instructions par session (clé `profil-<type>-<nom>`) :
// - règle    -> `<config-dir>/rules/<nom>.md` (frontmatter déjà retiré) ;
// - module   -> `<config-dir>/modules/<nom>/rules/*.md` ;
// - skill    -> index : nom, description, chemin du SKILL.md (contenu à
//               charger à la demande) ;
// - fragment -> rien à charger (validation du contexte projet).
//
// Le changement de profil remplace les entrées du profil précédent ;
// les suppressions sont annoncées par OpenCode en frontière de step.
//
// Rappel d'ouverture : au premier prompt, si aucun profil n'est actif,
// un message synthétique relance la règle « Profils de session ». Une
// règle seule a été sautée en session réelle (non-compliance du modèle)
// ; les rappels synthétiques d'ouverture sont eux suivis (patron du
// plugin `ticket-question`).
//
// Masquage : les serveurs MCP des modules absents du profil sont
// retirés du catalogue Code Mode (bloc système et messages catalogue)
// et de la carte d'outils de chaque requête ; leur invocation est
// refusée par le hook de permissions. Le serveur reste connecté au
// niveau instance — c'est un masquage par session, pas une déconnexion.
// Limite connue : les outils apportés par les plugins de modules (ex.
// set_session_title) ne sont pas rattachés à leur module.
import { Plugin } from "@opencode/plugin"
import { execFile } from "node:child_process"
import { readFile, readdir } from "node:fs/promises"
import { fileURLToPath } from "node:url"
import path from "node:path"
import { promisify } from "node:util"

const exec = promisify(execFile)

// <config-dir>/plugins/profiles/index.ts -> <config-dir>.
const HERE = path.dirname(fileURLToPath(import.meta.url))
const CONFIG_DIR = path.resolve(HERE, "..", "..")
const DATA_FILE = path.join(HERE, "data.json")

const ENTRY_PREFIX = "profil-"
const ACTIVE_KEY = "profil-actif"

type ClosureItem = { kind: string; name: string }
type ProfileData = {
  description: string
  default: boolean
  available: boolean
  closure: ClosureItem[]
  unknown: string[]
  pending: Record<string, string[]>
}
type DataFile = {
  profiles: Record<string, ProfileData>
  servers: Record<string, string> // espace de noms MCP -> module
}

// Le ctx de plugin de la v2.0.29 n'expose pas session.instructions.entry :
// les entrées passent par l'API locale (route expérimentale, validée),
// le CLI `opencode api` gérant découverte et authentification.
async function apiCall(method: string, urlPath: string, body?: unknown): Promise<any> {
  const args = ["api", method, urlPath]
  if (body !== undefined) args.push("--data", JSON.stringify(body))
  const { stdout } = await exec("opencode", args, { cwd: CONFIG_DIR })
  return stdout.trim() ? JSON.parse(stdout) : null
}

const entriesPath = (sessionID: string, key?: string) =>
  `/api/experimental/session/${sessionID}/instructions/entries` +
  (key ? `/${encodeURIComponent(key)}` : "")

function stripFrontmatter(text: string): string {
  if (!text.startsWith("---")) return text
  const end = text.indexOf("\n---", 3)
  return end === -1 ? text : text.slice(end + 4).replace(/^\n+/, "")
}

async function safeRead(file: string): Promise<string | null> {
  try {
    return await readFile(file, "utf-8")
  } catch {
    return null
  }
}

// Retire du catalogue Code Mode les blocs « - <ns> (N tools … » des
// espaces de noms masqués. Un bloc va de son en-tête jusqu'au prochain
// en-tête de bloc : les signatures d'outils sont multi-lignes et
// ramènent des lignes en colonne 0 (« }): Promise<…> »). Une ligne
// vide suivie d'une ligne non-indentée marque la fin de section.
function stripToolBlocks(text: string, namespaces: string[]): string {
  const lines = text.split("\n")
  const out: string[] = []
  let skipping = false
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const m = line.match(/^- ([\w.-]+) \(\d+ tools/)
    if (m) {
      skipping = namespaces.includes(m[1])
      if (!skipping) out.push(line)
      continue
    }
    if (skipping) {
      if (!line.trim()) {
        // Fin de section si la suite n'est pas un nouveau bloc.
        let j = i + 1
        while (j < lines.length && !lines[j].trim()) j++
        if (/^- [\w.-]+ \(\d+ tools/.test(lines[j] ?? "")) continue
        skipping = false
      } else {
        continue
      }
    }
    out.push(line)
  }
  return out.join("\n")
}

export default Plugin.define({
  id: "profiles",
  async setup(ctx) {
    async function loadData(): Promise<DataFile> {
      const text = await safeRead(DATA_FILE)
      if (!text) return { profiles: {}, servers: {} }
      try {
        return JSON.parse(text) as DataFile
      } catch {
        return { profiles: {}, servers: {} }
      }
    }

    // Contenu à injecter pour un dispositif (null = rien à charger).
    async function contentFor(kind: string, name: string): Promise<string | null> {
      if (kind === "rule") {
        const text = await safeRead(path.join(CONFIG_DIR, "rules", `${name}.md`))
        return text ? stripFrontmatter(text) : null
      }
      if (kind === "module") {
        const dir = path.join(CONFIG_DIR, "modules", name, "rules")
        let files: string[] = []
        try {
          files = (await readdir(dir)).filter((f) => f.endsWith(".md")).sort()
        } catch {
          return null
        }
        const parts: string[] = []
        for (const f of files) {
          const text = await safeRead(path.join(dir, f))
          if (text) parts.push(stripFrontmatter(text))
        }
        return parts.length ? parts.join("\n\n") : null
      }
      if (kind === "skill") {
        const file = path.join(CONFIG_DIR, "skills", name, "SKILL.md")
        const text = await safeRead(file)
        if (!text) return null
        const desc = text.match(/^description:\s*(.+)$/m)?.[1] ?? ""
        return `Skill ${name} — ${desc}\nCharger le contenu à la demande (outil skill) : ${file}`
      }
      return null // fragment de contexte : rien à charger en session.
    }

    // Masquage : espaces de noms MCP des modules absents du profil.
    function maskFor(data: DataFile, profile: ProfileData): string[] {
      const mods = new Set(
        profile.closure.filter((c) => c.kind === "module").map((c) => c.name),
      )
      return Object.entries(data.servers)
        .filter(([, mod]) => !mods.has(mod))
        .map(([ns]) => ns)
    }

    async function activate(sessionID: string, name: string): Promise<string> {
      const data = await loadData()
      const profile = data.profiles[name]
      if (!profile) {
        const known = Object.keys(data.profiles).join(", ")
        return `Profil inconnu : ${name}. Profils disponibles : ${known}`
      }
      if (!profile.available) {
        return `Profil ${name} non disponible pour ce projet (profile enable ${name} pour l'activer).`
      }

      const loaded = new Set<string>()
      const loadedLabels: string[] = []
      const skipped: string[] = []
      for (const item of profile.closure) {
        const text = await contentFor(item.kind, item.name)
        const label = `${item.kind} ${item.name}`
        if (text == null) {
          if (item.kind !== "context") skipped.push(label)
          continue
        }
        const key = `${ENTRY_PREFIX}${item.kind}-${item.name}`
        await apiCall("put", entriesPath(sessionID, key), { value: text })
        loaded.add(key)
        loadedLabels.push(label)
      }

      // Retrait des entrées du profil précédent (les suppressions sont
      // annoncées par OpenCode en frontière de step).
      const entries = (await apiCall("get", entriesPath(sessionID)))?.data ?? []
      for (const entry of entries) {
        const key = String(entry.key)
        if (key.startsWith(ENTRY_PREFIX) && key !== ACTIVE_KEY && !loaded.has(key)) {
          await apiCall("delete", entriesPath(sessionID, key))
        }
      }
      await apiCall("put", entriesPath(sessionID, ACTIVE_KEY), { value: name })
      activeProfiles.set(sessionID, name)
      await ctx.storage.set(activeKey(sessionID), name)

      const warnings: string[] = [
        ...profile.unknown.map((u) => `dispositif inconnu : ${u}`),
        ...Object.entries(profile.pending).map(([label, causes]) =>
          `en attente ${label} : nécessite ${causes.join(", ")}`),
        ...skipped.map((s) => `contenu introuvable : ${s}`),
      ]
      return [
        `Profil actif : ${name} — ${profile.description}`,
        `Chargé (${loadedLabels.length}) : ${loadedLabels.join(", ") || "—"}`,
        ...(warnings.length ? ["Avertissements :"] : []),
        ...warnings.map((w) => `- ${w}`),
      ].join("\n")
    }

    // Profil actif par session (persisté : un rechargement de plugin
    // repart de l'état enregistré).
    const activeProfiles = new Map<string, string>()
    const activeKey = (sid: string) => `active:${sid}`
    async function activeProfile(sessionID: string): Promise<string | null> {
      const cached = activeProfiles.get(sessionID)
      if (cached) return cached
      const stored = await ctx.storage.get(activeKey(sessionID))
      if (typeof stored === "string" && stored) {
        activeProfiles.set(sessionID, stored)
        return stored
      }
      return null
    }

    // ---- rappel d'ouverture : premier prompt, aucun profil actif.
    const nudgedKey = (sid: string) => `nudged:${sid}`
    await ctx.session.hook("prompt", async (event: any) => {
      const sid = event?.sessionID
      if (!sid) return
      if (await activeProfile(sid)) return
      if (await ctx.storage.get(nudgedKey(sid))) return
      await ctx.storage.set(nudgedKey(sid), true)
      const note =
        "⚠️ Rappel d'ouverture — applique maintenant la règle « Profils de " +
        "session » : avant toute chose, demande à l'utilisateur avec quel profil " +
        "de travail il souhaite fonctionner (outil question ; profile_list donne " +
        "la liste), puis active ce profil avec profile_activate."
      try {
        if (typeof ctx.session.synthetic === "function") {
          await ctx.session.synthetic({ sessionID: sid, text: note })
        } else {
          await ctx.session.prompt({ sessionID: sid, text: note, delivery: "queue" })
        }
      } catch {
        /* jamais bloquant */
      }
    })

    // ---- masquage par requête : outils directs et catalogue Code Mode.
    await ctx.session.hook("context", async (event: any) => {
      const name = await activeProfile(event.sessionID)
      if (!name) return
      const data = await loadData()
      const profile = data.profiles[name]
      if (!profile) return
      const mask = maskFor(data, profile)
      if (!mask.length) return
      for (const toolName of Object.keys(event.tools ?? {})) {
        if (mask.some((ns) => toolName === ns || toolName.startsWith(`${ns}_`))) {
          delete event.tools[toolName]
        }
      }
      const isCatalog = (t: string) => /(^|\n)- [\w.-]+ \(\d+ tools/.test(t)
      for (const part of event.system ?? []) {
        if (typeof part.text === "string" && isCatalog(part.text)) {
          part.text = stripToolBlocks(part.text, mask)
        }
      }
      // Les changements de catalogue arrivent aussi en messages système
      // (« supersedes the previous Code Mode tool catalog ») : masqués eux
      // aussi. Seuls les messages système sont touchés — jamais les propos
      // de l'agent ou de l'utilisateur, qui peuvent citer un catalogue.
      for (const msg of event.messages ?? []) {
        if (msg.role !== "system") continue
        for (const part of msg.content ?? []) {
          if (typeof part.text === "string" && isCatalog(part.text)) {
            part.text = stripToolBlocks(part.text, mask)
          }
        }
      }
    })

    // Barrière d'exécution : un outil masqué ne s'exécute pas, même si
    // le modèle en devine le nom.
    await ctx.permission.hook("evaluate", async (event: any) => {
      const name = await activeProfile(event.sessionID)
      if (!name) return
      const data = await loadData()
      const profile = data.profiles[name]
      if (!profile) return
      const mask = maskFor(data, profile)
      if (mask.some((ns) => event.action === ns || event.action.startsWith(`${ns}_`))) {
        event.effect = "deny"
        event.message = `outil hors profil actif (${name})`
      }
    })

    await ctx.tool.transform((editor: any) => {
      editor.add({
        name: "profile_list",
        description:
          "Liste les profils de session disponibles (nom, description, dispositifs chargés). " +
          "À utiliser en début de session pour demander à l'utilisateur quel profil activer.",
        input: { type: "object", properties: {}, additionalProperties: false },
        options: { codemode: false },
        execute: async () => {
          const data = await loadData()
          const lines = Object.entries(data.profiles).map(([name, p]) => {
            const inc = p.closure.map((c) => `${c.kind} ${c.name}`)
            const state = p.available ? "" : "  [non disponible pour ce projet]"
            return `- ${name} : ${p.description}${state}\n  charge : ${inc.join(", ") || "—"}`
          })
          return { content: lines.join("\n") || "(aucun profil : lancer `profile generate`) " }
        },
      })
      editor.add({
        name: "profile_activate",
        description:
          "Active un profil de session : charge ses dispositifs (et leurs dépendances) " +
          "dans le contexte de la session, et retire ceux du profil précédent. " +
          "Rapport à résumer à l'utilisateur.",
        input: {
          type: "object",
          properties: { name: { type: "string", description: "nom du profil" } },
          required: ["name"],
          additionalProperties: false,
        },
        options: { codemode: false },
        execute: async (input: any, context: any) => ({
          content: await activate(context.sessionID, String(input.name)),
        }),
      })
    })
  },
})
