// Plugin `profiles` — profils de session.
//
// Installé par `boilersuit profile generate <projet>` (ou la
// synchro) dans `<config-dir>/plugins/profiles/`, avec son `data.json` :
// profils, fermetures de dépendances précalculées, table des serveurs
// MCP par module. Le plugin ne dépend ni du checkout opencode-boilersuit ni
// de la CLI : sûr en mode container.
//
// `profile_activate` charge les dispositifs du profil en entrées
// d'instructions par session (clé `profil-<type>-<nom>`) :
// - règle    -> `data/rules/<nom>.md` (charge générée) ;
// - module   -> `data/modules/<nom>/*.md` ;
// - skill    -> `data/skills/<nom>/SKILL.md` (contenu complet, la
//               session ne dépend d'aucune copie d'instance) ;
// - fragment -> rien à charger (validation des settings du projet).
// La charge `data/` est écrite par `profile generate` : le contenu
// voyage avec le profil, indépendamment de l'état d'activation (le
// veto `disabled` est appliqué à la génération).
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
// retirés du catalogue Code Mode (bloc système et messages catalogue),
// de la carte d'outils de chaque requête et des blocs
// `<mcp_instructions>` (le texte de présentation d'un serveur hors
// profil ne doit pas entrer dans la session) ; leur invocation est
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

// Retire des blocs `<mcp_instructions>` les sections `<server name="…">`
// des espaces de noms masqués : le texte de présentation d'un serveur
// MCP hors profil ne doit pas entrer dans la session. Un bloc regroupe
// plusieurs serveurs : seules les sections concernées partent, puis le
// bloc entier quand il ne reste aucun serveur. Hors bloc, une section
// isolée est traitée de même.
function stripServerInstructions(text: string, namespaces: string[]): string {
  if (!text.includes("<server name=")) return text
  const cleaned = text.replace(
    /[ \t]*<server name="([\w.-]+)">[\s\S]*?<\/server>\n?/g,
    (section, ns) => (namespaces.includes(ns) ? "" : section),
  )
  return cleaned.replace(/<mcp_instructions>\s*<\/mcp_instructions>\n?/g, "")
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

    // Contenu à injecter pour un asset (null = rien à charger) — lu
    // dans la charge du plugin (data/), jamais dans l'instance.
    async function contentFor(kind: string, name: string): Promise<string | null> {
      if (kind === "rule") {
        return safeRead(path.join(HERE, "data", "rules", `${name}.md`))
      }
      if (kind === "module") {
        const dir = path.join(HERE, "data", "modules", name)
        let files: string[] = []
        try {
          files = (await readdir(dir)).filter((f) => f.endsWith(".md")).sort()
        } catch {
          return null
        }
        const parts: string[] = []
        for (const f of files) {
          const text = await safeRead(path.join(dir, f))
          if (text) parts.push(text)
        }
        return parts.length ? parts.join("\n\n") : null
      }
      if (kind === "skill") {
        return safeRead(path.join(HERE, "data", "skills", name, "SKILL.md"))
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

      // Rappel post-activation : les règles du profil sont en contexte,
      // leurs consignes d'ouverture (ex. question du ticket GitLab) se
      // posent maintenant — jamais avant le choix du profil. Générique :
      // chaque règle porte sa propre ouverture.
      const nudge =
        `⚠️ Profil ${name} activé — ses règles sont maintenant en contexte. ` +
        "Avant de poursuivre la demande, applique leurs consignes d'ouverture " +
        "éventuelles (par exemple une question d'ouverture si une règle du " +
        "profil l'exige) — pose-les avec l'outil `question` si disponible " +
        "(affichage structuré), sauf si la demande en cours y répond déjà."
      try {
        if (typeof ctx.session.synthetic === "function") {
          await ctx.session.synthetic({ sessionID, text: nudge })
        } else {
          await ctx.session.prompt({ sessionID, text: nudge, delivery: "queue" })
        }
      } catch {
        /* jamais bloquant */
      }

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
        if (typeof part.text !== "string") continue
        if (isCatalog(part.text)) part.text = stripToolBlocks(part.text, mask)
        part.text = stripServerInstructions(part.text, mask)
      }
      // Les changements de catalogue arrivent aussi en messages système
      // (« supersedes the previous Code Mode tool catalog ») : masqués eux
      // aussi. Seuls les messages système sont touchés — jamais les propos
      // de l'agent ou de l'utilisateur, qui peuvent citer un catalogue.
      for (const msg of event.messages ?? []) {
        if (msg.role !== "system") continue
        for (const part of msg.content ?? []) {
          if (typeof part.text !== "string") continue
          if (isCatalog(part.text)) part.text = stripToolBlocks(part.text, mask)
          part.text = stripServerInstructions(part.text, mask)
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
