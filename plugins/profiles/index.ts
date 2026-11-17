// Plugin `profiles` — profils de session (lot « profils de session »).
//
// En début de session, l'utilisateur choisit un profil (catalogue
// profiles.yaml du dépôt opencode-docker) : la session ne charge que les
// dispositifs prévus par ce profil — plus leurs dépendances transitives
// (fermeture calculée par `opencode-project-py profile info <nom> --json`).
//
// Chargement = entrées d'instructions par session
// (`ctx.session.instructions.entry`), clé `profil:<type>:<nom>` :
// - règle    -> son texte (frontmatter retiré) ;
// - module   -> ses règles (fichiers modules/<nom>/rules/*.md) ;
// - skill    -> index : nom, description, chemin du SKILL.md (le contenu
//               se charge à la demande, comme d'habitude) ;
// - fragment -> rien à charger (validation du contexte projet).
//
// Le changement de profil remplace les entrées du profil précédent ;
// les suppressions sont annoncées par OpenCode en frontière de step.
//
// Masquage (sous-étape b) : les serveurs MCP des modules absents du
// profil sont retirés du catalogue Code Mode et des outils de chaque
// requête, et leur invocation est refusée par le hook de permissions.
// Limite connue : les outils apportés par les plugins de modules (ex.
// set_session_title) ne sont pas rattachés à leur module et restent
// visibles — à rattacher dans module.yaml si le besoin se confirme.
import { Plugin } from "@opencode/plugin"
import { execFile } from "node:child_process"
import { existsSync } from "node:fs"
import { readFile, readdir } from "node:fs/promises"
import { fileURLToPath } from "node:url"
import path from "node:path"
import { promisify } from "node:util"

const exec = promisify(execFile)

// Racine du dépôt opencode-docker : remontée depuis l'emplacement du
// plugin jusqu'au répertoire portant le catalogue et la CLI (le plugin
// est copié dans l'instance, le checkout reste la source de vérité).
const HERE = path.dirname(fileURLToPath(import.meta.url))

function findCheckout(): string {
  let dir = HERE
  for (let i = 0; i < 8; i++) {
    if (existsSync(path.join(dir, "profiles.yaml"))) return dir
    const parent = path.dirname(dir)
    if (parent === dir) break
    dir = parent
  }
  return path.resolve(HERE, "..", "..", "..")
}

const CHECKOUT = findCheckout()
const CLI = path.join(CHECKOUT, "opencode-project-py")

// Le ctx de plugin de la v2.0.29 n'expose pas session.instructions.entry :
// les entrées passent par l'API locale (route expérimentale, validée),
// le CLI `opencode api` gérant découverte et authentification.
async function apiCall(method: string, urlPath: string, body?: unknown): Promise<any> {
  const args = ["api", method, urlPath]
  if (body !== undefined) args.push("--data", JSON.stringify(body))
  const { stdout } = await exec("opencode", args, { cwd: CHECKOUT })
  return stdout.trim() ? JSON.parse(stdout) : null
}

const entriesPath = (sessionID: string, key?: string) =>
  `/api/experimental/session/${sessionID}/instructions/entries` +
  (key ? `/${encodeURIComponent(key)}` : "")

const ENTRY_PREFIX = "profil-"
const ACTIVE_KEY = "profil-actif"
const FAMILIES = ["modules", "skills", "rules", "contexts"] as const
type Family = (typeof FAMILIES)[number]

type Profile = { description: string; includes: Record<Family, string[]> }
type ClosureReport = {
  closure: string[] // étiquettes « module x », « skill y », « règle z », « fragment f »
  unknown: string[]
  pending: Record<string, string[]>
  inactive: string[]
}

// « module x » -> (type, nom) — étiquettes de deps.graph.fmt().
const KIND_OF: Record<string, string> = {
  module: "module",
  skill: "skill",
  "règle": "rule",
  fragment: "context",
}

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

function indentOf(line: string): number {
  return line.length - line.trimStart().length
}

// Retire les commentaires // d'un JSONC, en préservant les chaînes
// (les URLs en contiennent — naïvement strippées, le JSON casse).
function stripJsonComments(text: string): string {
  let out = ""
  let inString = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (inString) {
      out += c
      if (c === "\\") out += text[++i] ?? ""
      else if (c === '"') inString = false
      continue
    }
    if (c === '"') {
      inString = true
      out += c
    } else if (c === "/" && text[i + 1] === "/") {
      while (i < text.length && text[i] !== "\n") i++
      out += "\n"
    } else out += c
  }
  return out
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
        const next = lines[j] ?? ""
        if (/^- [\w.-]+ \(\d+ tools/.test(next)) continue // vide entre blocs
        skipping = false
      } else {
        continue
      }
    }
    out.push(line)
  }
  return out.join("\n")
}

// Lecture légère du catalogue (description + includes, listes en forme
// bloc). Le YAML complet est validé par `opencode-project-py profile`.
function parseCatalogue(text: string): Map<string, Profile> {
  const out = new Map<string, Profile>()
  let current: Profile | null = null
  let family: Family | null = null
  for (const raw of text.split("\n")) {
    const line = raw.replace(/#.*$/, "").trimEnd()
    if (!line.trim()) continue
    const indent = indentOf(line)
    const body = line.trim()
    if (indent === 2 && /^[^ :]+:$/.test(body)) {
      current = { description: "", includes: { modules: [], skills: [], rules: [], contexts: [] } }
      out.set(body.slice(0, -1), current)
      family = null
    } else if (current && indent === 4) {
      const m = body.match(/^([^ :]+):\s*(.*)$/)
      if (!m) continue
      if (m[1] === "description") current.description = m[2].replace(/^["']|["']$/g, "")
      family = null
    } else if (current && indent === 6) {
      const m = body.match(/^([^ :]+):\s*$/)
      if (m && (FAMILIES as readonly string[]).includes(m[1])) family = m[1] as Family
    } else if (current && family && indent >= 8) {
      const m = body.match(/^-\s+(.+?)\s*$/)
      if (m) current.includes[family].push(m[1])
    }
  }
  return out
}

export default Plugin.define({
  id: "profiles",
  async setup(ctx) {
    async function loadCatalogue(): Promise<Map<string, Profile>> {
      const text = await safeRead(path.join(CHECKOUT, "profiles.yaml"))
      return text ? parseCatalogue(text) : new Map()
    }

    // Fermeture de dépendances via la CLI (source de vérité du moteur deps).
    // `opencode-project-py` est un lanceur bash : on l'exécute tel quel.
    async function closureOf(name: string): Promise<ClosureReport> {
      const { stdout } = await exec(CLI, ["profile", "info", name, "--json"], {
        cwd: CHECKOUT,
      })
      return JSON.parse(stdout)
    }

    // Contenu à injecter pour un dispositif (null = rien à charger).
    async function contentFor(kind: string, name: string): Promise<string | null> {
      if (kind === "rule") {
        const text = await safeRead(path.join(CHECKOUT, "rules", `${name}.md`))
        return text ? stripFrontmatter(text) : null
      }
      if (kind === "module") {
        const dir = path.join(CHECKOUT, "modules", name, "rules")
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
        const file = path.join(CHECKOUT, "skills", name, "SKILL.md")
        const text = await safeRead(file)
        if (!text) return null
        const desc = text.match(/^description:\s*(.+)$/m)?.[1] ?? ""
        return `Skill ${name} — ${desc}\nCharger le contenu à la demande (outil skill) : ${file}`
      }
      return null // fragment de contexte : rien à charger en session.
    }

    // ---- masquage : serveurs MCP des modules absents du profil
    // (module -> espaces de noms, lus dans modules/<nom>/mcp.jsonc).
    async function moduleServers(): Promise<Map<string, string>> {
      const map = new Map<string, string>()
      let mods: string[] = []
      try {
        mods = await readdir(path.join(CHECKOUT, "modules"))
      } catch {
        return map
      }
      for (const mod of mods) {
        const text = await safeRead(path.join(CHECKOUT, "modules", mod, "mcp.jsonc"))
        if (!text) continue
        try {
          for (const key of Object.keys(JSON.parse(stripJsonComments(text)))) {
            map.set(key, mod)
          }
        } catch {
          /* mcp.jsonc illisible pour nous : espaces de noms laissés visibles */
        }
      }
      return map
    }

    const servers = await moduleServers()
    const maskCache = new Map<string, string[]>()

    async function maskFor(profileName: string): Promise<string[]> {
      const cached = maskCache.get(profileName)
      if (cached) return cached
      const report = await closureOf(profileName)
      const mods = new Set(
        report.closure
          .map((l) => l.match(/^module (.+)$/)?.[1])
          .filter((n): n is string => !!n),
      )
      const mask = [...servers.entries()]
        .filter(([ns, mod]) => !mods.has(mod))
        .map(([ns]) => ns)
      maskCache.set(profileName, mask)
      return mask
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

    async function activate(sessionID: string, name: string): Promise<string> {
      const catalogue = await loadCatalogue()
      const profile = catalogue.get(name)
      if (!profile) {
        const known = [...catalogue.keys()].join(", ")
        return `Profil inconnu : ${name}. Profils disponibles : ${known}`
      }
      const report = await closureOf(name)

      const loaded = new Set<string>()
      const loadedLabels: string[] = []
      const skipped: string[] = []
      for (const label of report.closure) {
        const m = label.match(/^(module|skill|règle|fragment) (.+)$/)
        if (!m) continue
        const kind = KIND_OF[m[1]]
        const text = await contentFor(kind, m[2])
        if (text == null) {
          if (kind !== "context") skipped.push(label)
          continue
        }
        const key = `${ENTRY_PREFIX}${kind}-${m[2]}`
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
        ...report.unknown.map((u) => `dispositif inconnu : ${u}`),
        ...Object.entries(report.pending).map(([label, causes]) =>
          `en attente ${label} : nécessite ${causes.join(", ")}`),
        ...report.inactive.map((n) => `module non actif dans le projet : ${n}`),
        ...skipped.map((s) => `contenu introuvable : ${s}`),
      ]
      return [
        `Profil actif : ${name} — ${profile.description}`,
        `Chargé (${loadedLabels.length}) : ${loadedLabels.join(", ") || "—"}`,
        ...(warnings.length ? ["Avertissements :"] : []),
        ...warnings.map((w) => `- ${w}`),
      ].join("\n")
    }

    // ---- masquage par requête : outils directs et catalogue Code Mode.
    await ctx.session.hook("context", async (event: any) => {
      const profile = await activeProfile(event.sessionID)
      if (!profile) return
      const mask = await maskFor(profile)
      if (!mask.length) return
      for (const name of Object.keys(event.tools ?? {})) {
        if (mask.some((ns) => name === ns || name.startsWith(`${ns}_`))) {
          delete event.tools[name]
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
      const profile = await activeProfile(event.sessionID)
      if (!profile) return
      const mask = await maskFor(profile)
      if (mask.some((ns) => event.action === ns || event.action.startsWith(`${ns}_`))) {
        event.effect = "deny"
        event.message = `outil hors profil actif (${profile})`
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
          const catalogue = await loadCatalogue()
          const lines = [...catalogue.entries()].map(([name, p]) => {
            const inc = (Object.entries(p.includes) as [string, string[]][])
              .flatMap(([k, names]) => names.map((n) => `${k.slice(0, -1)} ${n}`))
            return `- ${name} : ${p.description}\n  charge : ${inc.join(", ") || "—"}`
          })
          return { content: lines.join("\n") || "(aucun profil dans profiles.yaml)" }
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
