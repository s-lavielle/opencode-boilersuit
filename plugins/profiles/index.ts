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
// - module   -> `data/modules/<auteur>/<bibliotheque>/*.md` ;
// - skill    -> corps **seulement en repli** (skill absent de
//               l'instance) ; installé dans `<config-dir>/skills/`, le
//               skill est en chargement paresseux : sa description est
//               déjà au catalogue (`available_skills`) et l'outil
//               `skill` charge son corps à l'invocation. Pourquoi : le
//               corps complet (~20 ko sur un profil developpement)
//               était relu à chaque appel LLM sans servir tant que le
//               skill n'était pas invoqué ;
// - fragment -> rien à charger (validation des settings du projet).
// Une règle `bundle: true` est sautée : déjà livrée par `instructions`
// du opencode.jsonc, elle ne doit jamais entrer deux fois en contexte.
// La charge `data/` est écrite par `profile generate` : le contenu
// voyage avec le profil, indépendamment de l'état d'activation (le
// veto `disabled` est appliqué à la génération).
//
// Le changement de profil remplace les entrées du profil précédent ;
// les suppressions sont annoncées par OpenCode en frontière de step.
//
// Profil par défaut : le premier profil socle (`default: true`)
// disponible est activé silencieusement à la première demande, tant que
// l'utilisateur n'a pas choisi — le masquage des modules s'applique
// donc dès le premier tour (« pas de profil » garde ce profil minimal).
//
// Rappel d'ouverture : au premier prompt, si l'utilisateur n'a pas
// encore choisi de profil, un message synthétique relance la règle
// « Profils de session ». Une règle seule a été sautée en session
// réelle (non-compliance du modèle) ; les rappels synthétiques
// d'ouverture sont eux suivis (patron du plugin `session-status-to-title`).
//
// Masquage : les serveurs MCP des modules absents du profil sont
// retirés du catalogue Code Mode (bloc système et messages catalogue),
// de la carte d'outils de chaque requête et des blocs
// `<mcp_instructions>` (le texte de présentation d'un serveur hors
// profil ne doit pas entrer dans la session) ; leur invocation est
// refusée par le hook de permissions. Le serveur reste connecté au
// niveau instance — c'est un masquage par session, pas une déconnexion.
// Les serveurs dont le module porte un `guide-mcp.md` (data.guidance)
// voient leur texte de présentation remplacé par ce contenu, ou
// supprimé quand il est vide : une définition MCP ne porte jamais de
// règles de session (les règles vivent dans `rules/` du module, chargées
// avec le profil). Limite connue : les outils apportés par les plugins
// de modules (ex. set_session_title) ne sont pas rattachés à leur
// module.
//
// Informations de session : le volet « Informations » est fourni par le
// plugin `session-info` (copie vendorisée, voir plugins/session-info/).
// Ce plugin n'en porte qu'une pièce : le profil actif, publié là-bas
// comme valeur suivie (section `session`, clé `profil`) à chaque
// activation — voir publishProfileInfo.
import { Plugin } from "@opencode/plugin"
import { Profiles } from "./rpc"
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
  // Motifs d'actions d'outils masqués dans la session (permissions de
  // session) — outils de confort qui n'y sont pas listés : disponibles.
  hide_tools?: string[]
  unknown: string[]
  pending: Record<string, string[]>
}
type DataFile = {
  profiles: Record<string, ProfileData>
  servers: Record<string, string> // espace de noms MCP -> module
  // Règles `bundle: true`, déjà livrées par `instructions` du
  // opencode.jsonc : jamais ré-injectées par les entrées de profil.
  bundle?: string[]
  // Guides MCP condensés, espace de noms -> texte (convention
  // `guide-mcp.md` du module) : ils remplacent la présentation du
  // serveur dans les blocs `<mcp_instructions>`.
  guidance?: Record<string, string>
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

// Clé d'entrée d'instructions, conforme au pattern exigé par l'API
// (^[a-z0-9][a-z0-9._-]*$ — sinon HTTP 400 InvalidRequestError). Les
// identifiants d'assets portent pourtant des `/` (modules
// auteur/bibliotheque, ex. boilersuit/host-runner) et parfois des
// majuscules : la clé est normalisée. Quand la normalisation modifie le
// nom, un court suffixe dérivé du nom d'origine évite les collisions
// (boilersuit/host-runner ≠ boilersuit-host-runner). Pourquoi : incident
// STGS 2026-12-18 — l'activation d'un profil tombait en HTTP 400 sur la
// règle du module boilersuit/host-runner, sans rapport fiable de ce qui
// était chargé.
function entryKey(kind: string, name: string): string {
  const norm = name.toLowerCase().replace(/[^a-z0-9._-]+/g, "-")
  let suffix = ""
  if (norm !== name) {
    // FNV-1a 32 bits, réduit à 4 hex — assez pour distinguer les rares
    // noms qui retomberaient sur la même clé normalisée.
    let h = 0x811c9dc5
    for (let i = 0; i < name.length; i++) {
      h ^= name.charCodeAt(i)
      h = (h + ((h << 1) + (h << 4) + (h << 7) + (h << 8) + (h << 24))) >>> 0
    }
    suffix = "-" + h.toString(16).padStart(8, "0").slice(0, 4)
  }
  return `${ENTRY_PREFIX}${kind}-${norm}${suffix}`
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
    const m = line.match(/^- ([\w./-]+) \(\d+ tools/)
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
        if (/^- [\w./-]+ \(\d+ tools/.test(lines[j] ?? "")) continue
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
    /[ \t]*<server name="([\w./-]+)">[\s\S]*?<\/server>\n?/g,
    (section, ns) => (namespaces.includes(ns) ? "" : section),
  )
  return cleaned.replace(/<mcp_instructions>\s*<\/mcp_instructions>\n?/g, "")
}

// Remplace le texte de présentation d'un serveur par son guide condensé
// (data.guidance, convention `guide-mcp.md` du module) ; un guide vide
// supprime la présentation — une définition ne porte jamais de règles de
// session. À appeler après `stripServerInstructions` : un serveur masqué
// est déjà retiré. Les serveurs sans entrée conservent leur présentation
// d'origine.
function replaceServerInstructions(
  text: string,
  guidance: Record<string, string>,
): string {
  if (!guidance || !Object.keys(guidance).length) return text
  if (!text.includes("<server name=")) return text
  const cleaned = text.replace(
    /[ \t]*<server name="([\w./-]+)">[\s\S]*?<\/server>\n?/g,
    (section, ns) => {
      const repl = guidance[ns]
      if (repl == null) return section
      return repl ? `<server name="${ns}">\n${repl}\n</server>\n` : ""
    },
  )
  return cleaned.replace(/<mcp_instructions>\s*<\/mcp_instructions>\n?/g, "")
}

// Profil activé à l'ouverture : le premier socle (`default: true`)
// disponible (ordre du catalogue `profiles.yaml`). C'est le profil
// `minimal` : gabarit de démarrage tant que l'utilisateur n'a pas
// choisi — lui seul tranche (« pas de profil » le conserve).
function defaultProfile(data: DataFile): string | null {
  for (const [name, p] of Object.entries(data.profiles ?? {})) {
    if (p.default && p.available) return name
  }
  return null
}

// Injection du corps d'un skill — chargement paresseux. Installé dans
// l'instance (`<config-dir>/skills/<nom>/SKILL.md`), le corps n'est pas
// injecté : la description est déjà au catalogue (`available_skills`) et
// l'outil `skill` charge le corps à l'invocation. Sinon, repli sur
// l'injection du corps — seul chemin pour un skill non installé.
// Pourquoi : le corps complet des skills (~20 ko sur un profil
// developpement, ~6 000 tokens) était relu à chaque appel LLM sans
// servir tant que le skill n'était pas invoqué (constat de session
// ses_dc98b3383ffeKrbM9ieSC16W18, instruction_entry).
type SkillInject = { text: string | null; lazy: boolean }
function skillInject(
  instanceText: string | null,
  dataText: string | null,
): SkillInject {
  if (instanceText != null) return { text: null, lazy: true }
  return { text: dataText, lazy: false }
}

// Règles de permissions de session : hors profil, un serveur MCP n'a ni
// outils, ni présentation, ni resources dans cette session. OpenCode
// fait le ménage lui-même — il omet les instructions d'un serveur dont
// tous les outils sont refusés, et le listing des resources filtre par
// serveur (action `opencode_list_mcp_resources`, ressource = nom du
// serveur). Zéro coût de contexte : ces règles ne vont pas dans le
// prompt, elles gouvernent la session. Complément du masquage par
// requête (garde-fou), jamais un remplaçant.
function sessionRules(data: DataFile, profile?: ProfileData): object[] {
  const mods = new Set(
    profile
      ? profile.closure.filter((c) => c.kind === "module").map((c) => c.name)
      : [],
  )
  const rules: object[] = []
  for (const [ns, mod] of Object.entries(data.servers ?? {})) {
    if (mods.has(mod)) continue
    rules.push({ action: `${ns}_*`, resource: "*", effect: "deny" })
    rules.push({ action: "opencode_list_mcp_resources", resource: ns, effect: "deny" })
    rules.push({ action: "opencode_read_mcp_resource", resource: `${ns}:*`, effect: "deny" })
  }
  // Outils de confort masqués par le profil (`hide_tools` de
  // profiles.yaml) : usage observé à l'appui, la session ne porte que
  // les outils dont son travail a besoin.
  for (const pat of profile?.hide_tools ?? []) {
    rules.push({ action: pat, resource: "*", effect: "deny" })
  }
  return rules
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

    async function activate(
      sessionID: string,
      name: string,
      explicit = true,
    ): Promise<string> {
      const data = await loadData()
      const profile = data.profiles[name]
      if (!profile) {
        const known = Object.keys(data.profiles).join(", ")
        return `Profil inconnu : ${name}. Profils disponibles : ${known}`
      }
      if (!profile.available) {
        return `Profil ${name} non disponible pour ce projet (profile enable ${name} pour l'activer).`
      }
      // Seul un choix explicite de l'utilisateur ferme la question
      // d'ouverture : l'activation du profil par défaut ne la dispense
      // pas (règle « Profils de session »).
      if (explicit) await ctx.storage.set(chosenKey(sessionID), true)

      const loaded = new Set<string>()
      const loadedLabels: string[] = []
      const lazyLabels: string[] = []
      const fallbackLabels: string[] = []
      const bundled: string[] = []
      const skipped: string[] = []
      const failed: string[] = []
      for (const item of profile.closure) {
        const label = `${item.kind} ${item.name}`
        if (item.kind === "rule" && (data.bundle ?? []).includes(item.name)) {
          // Déjà en contexte via `instructions` : jamais deux fois.
          bundled.push(label)
          continue
        }
        let text = await contentFor(item.kind, item.name)
        if (item.kind === "skill") {
          // Chargement paresseux (voir skillInject) : installé dans
          // l'instance, le corps n'est pas injecté — sinon repli.
          const instance = await safeRead(
            path.join(CONFIG_DIR, "skills", item.name, "SKILL.md"),
          )
          const inject = skillInject(instance, text)
          text = inject.text
          if (inject.lazy) {
            lazyLabels.push(label)
            continue
          }
          if (text != null) fallbackLabels.push(label)
        }
        if (text == null) {
          if (item.kind !== "context") skipped.push(label)
          continue
        }
        const key = entryKey(item.kind, item.name)
        try {
          await apiCall("put", entriesPath(sessionID, key), { value: text })
        } catch (exc) {
          // Un asset qui échoue n'arrête pas les autres : le résumé
          // rapporte l'échec — l'activation ne se déclare jamais « peut-être
          // chargée » (incident STGS 2026-12-18, échec partiel non rapporté).
          const detail = String((exc as any)?.stderr ?? (exc as any)?.message ?? exc)
            .trim()
            .replace(/\s+/g, " ")
          failed.push(`${label} — ${detail.slice(0, 200)}`)
          continue
        }
        loaded.add(key)
        loadedLabels.push(label)
      }

      // Retrait des entrées du profil précédent (les suppressions sont
      // annoncées par OpenCode en frontière de step). Ni la liste ni un
      // retrait qui échoue ne sont bloquants : la prochaine activation
      // les retente.
      let entries: any[] = []
      try {
        entries = (await apiCall("get", entriesPath(sessionID)))?.data ?? []
      } catch {
        entries = []
      }
      for (const entry of entries) {
        const key = String(entry.key)
        if (key.startsWith(ENTRY_PREFIX) && key !== ACTIVE_KEY && !loaded.has(key)) {
          try {
            await apiCall("delete", entriesPath(sessionID, key))
          } catch {
            /* jamais bloquant */
          }
        }
      }
      await apiCall("put", entriesPath(sessionID, ACTIVE_KEY), { value: name })
      activeProfiles.set(sessionID, name)
      await ctx.storage.set(activeKey(sessionID), name)
      // Le volet latéral (plugin session-info) montre le profil actif.
      try {
        await rpcReg?.events.emit("changed", { sessionID, profile: name })
      } catch {
        /* jamais bloquant */
      }
      await publishProfileInfo(sessionID, name, profile.description ?? "")

      // Permissions de session : hors profil, les serveurs MCP des
      // modules n'ont ni outils, ni présentation, ni resources dans
      // cette session (voir sessionRules). Écrit à chaque activation —
      // `update` remplace les règles de la session.
      try {
        await ctx.session.update({
          sessionID,
          permissions: sessionRules(data, profile),
        })
      } catch {
        /* jamais bloquant : le masquage par requête reste en place */
      }

      // Rappel post-activation : les règles du profil sont en contexte,
      // leurs consignes d'ouverture (ex. question du ticket GitLab) se
      // posent maintenant — jamais avant le choix du profil. Générique :
      // chaque règle porte sa propre ouverture. Jamais pour l'activation
      // silencieuse du profil par défaut : c'est le rappel d'ouverture
      // qui porte la question du profil.
      if (explicit) {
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
        ...(lazyLabels.length
          ? [`Différés (skills, corps à l'invocation) : ${lazyLabels.join(", ")}`]
          : []),
        ...(fallbackLabels.length
          ? [`Repli (corps injecté, skill absent de l'instance) : ${fallbackLabels.join(", ")}`]
          : []),
        ...(bundled.length
          ? [`Déjà en contexte (bundle) : ${bundled.join(", ")}`]
          : []),
        ...(failed.length ? ["Échecs de chargement :"] : []),
        ...failed.map((f) => `- ${f}`),
        ...(warnings.length ? ["Avertissements :"] : []),
        ...warnings.map((w) => `- ${w}`),
      ].join("\n")
    }

    // Profil actif par session (persisté : un rechargement de plugin
    // repart de l'état enregistré). `chosen` marque un profil choisi par
    // l'utilisateur — le profil par défaut, lui, ne ferme pas la
    // question d'ouverture.
    const activeProfiles = new Map<string, string>()
    const activeKey = (sid: string) => `active:${sid}`
    const chosenKey = (sid: string) => `chosen:${sid}`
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

    // Profil par défaut : activé silencieusement à la première demande,
    // tant que l'utilisateur n'a pas choisi. Le masquage des modules
    // s'applique dès le premier tour ; « pas de profil » le conserve.
    // `activate` pose aussi les règles de permissions de la session.
    async function ensureDefault(sessionID: string): Promise<void> {
      if (await activeProfile(sessionID)) return
      const data = await loadData()
      const name = defaultProfile(data)
      if (!name) return
      await activate(sessionID, name, false)
    }

    // ---- profil actif publié dans le volet « Informations » (plugin
    // `session-info`, copie vendorisée). Canal : la route RPC du plugin,
    // appelée comme le ferait une session (`opencode api post` — le
    // patron de session-tabs). Jamais bloquant : sans session-info, le
    // profil s'affiche simplement nulle part.
    async function publishProfileInfo(
      sessionID: string,
      name: string,
      description: string,
    ): Promise<void> {
      const value = description ? `${name} — ${description}` : name
      try {
        await exec("opencode", [
          "api",
          "post",
          "/api/rpc/session-info/set",
          "--data",
          JSON.stringify({
            input: { sessionID, section: "session", key: "profil", value },
          }),
        ])
      } catch {
        /* jamais bloquant */
      }
    }

    // ---- pont RPC (profil actif) : source de vérité du profil
    // (map + storage), pas l'historique de session.
    let rpcReg: any = null
    try {
      rpcReg = await ctx.rpc.register(Profiles, {
        activeProfile: async (input: any) => {
          const sid = String(input.sessionID)
          const name = await activeProfile(sid)
          const profile = name ? (await loadData()).profiles[name] : undefined
          return {
            active: !!name,
            profile: name ?? "",
            description: profile?.description ?? "",
            chosen: !!(await ctx.storage.get(chosenKey(sid))),
          }
        },
      })
    } catch {
      /* RPC indisponible : rien d'autre ne casse */
    }

    // ---- rappel d'ouverture : premier prompt, aucun profil choisi.
    const nudgedKey = (sid: string) => `nudged:${sid}`
    await ctx.session.hook("prompt", async (event: any) => {
      const sid = event?.sessionID
      if (!sid) return
      await ensureDefault(sid)
      if (await ctx.storage.get(chosenKey(sid))) return
      if (await ctx.storage.get(nudgedKey(sid))) return
      await ctx.storage.set(nudgedKey(sid), true)
      const note =
        "⚠️ Rappel d'ouverture — un profil minimal est actif par défaut " +
        "(aucun module). Applique la règle « Profils de session » : demande " +
        "à l'utilisateur avec quel profil de travail il souhaite fonctionner " +
        "(outil question ; profile_list donne la liste) ; « pas de profil » " +
        "ou « minimal » garde le profil minimal, sinon active le profil " +
        "choisi avec profile_activate."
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
    // Le remplacement des guides MCP (data.guidance) s'applique même sans
    // profil actif : c'est un allègement, pas un périmètre.
    await ctx.session.hook("context", async (event: any) => {
      const data = await loadData()
      const name = await activeProfile(event.sessionID)
      const profile = name ? data.profiles[name] : undefined
      const mask = profile ? maskFor(data, profile) : []
      if (mask.length) {
        for (const toolName of Object.keys(event.tools ?? {})) {
          if (mask.some((ns) => toolName === ns || toolName.startsWith(`${ns}_`))) {
            delete event.tools[toolName]
          }
        }
      }
      const guidance = data.guidance ?? {}
      const isCatalog = (t: string) => /(^|\n)- [\w./-]+ \(\d+ tools/.test(t)
      const scrub = (text: string): string => {
        let out = text
        if (mask.length) {
          if (isCatalog(out)) out = stripToolBlocks(out, mask)
          out = stripServerInstructions(out, mask)
        }
        return replaceServerInstructions(out, guidance)
      }
      for (const part of event.system ?? []) {
        if (typeof part.text !== "string") continue
        part.text = scrub(part.text)
      }
      // Les changements de catalogue arrivent aussi en messages système
      // (« supersedes the previous Code Mode tool catalog ») : masqués eux
      // aussi. Seuls les messages système sont touchés — jamais les propos
      // de l'agent ou de l'utilisateur, qui peuvent citer un catalogue.
      for (const msg of event.messages ?? []) {
        if (msg.role !== "system") continue
        for (const part of msg.content ?? []) {
          if (typeof part.text !== "string") continue
          part.text = scrub(part.text)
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
          const def = defaultProfile(data)
          const lines = Object.entries(data.profiles).map(([name, p]) => {
            const inc = p.closure.map((c) => `${c.kind} ${c.name}`)
            const state = p.available ? "" : "  [non disponible pour ce projet]"
            const tag = name === def ? "  [activé par défaut]" : ""
            const masque = (p.hide_tools ?? []).join(", ") || "—"
            return `- ${name} : ${p.description}${state}${tag}\n  charge : ${inc.join(", ") || "—"}\n  masque : ${masque}`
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
