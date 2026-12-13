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
// Informations de session : le volet « Informations » ne se limite pas
// au profil — il rend un modèle structuré (sections fermées, `SECTIONS`
// de rpc.ts), alimenté pendant la session par l'agent (`publish`, voie
// RPC `/api/rpc/profiles/publish`). Le storage `info:<sid>` en est la
// source de vérité : le volet relit, il ne devine rien.
import { Plugin } from "@opencode/plugin"
import { Profiles, SECTIONS } from "./rpc"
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
    /[ \t]*<server name="([\w.-]+)">[\s\S]*?<\/server>\n?/g,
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
      // Le volet latéral (partie GUI) suit les activations.
      try {
        await rpcReg?.events.emit("changed", { sessionID, profile: name })
      } catch {
        /* jamais bloquant */
      }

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

    // ---- informations de session (volet « Informations »).
    // Deux mécanismes, deux usages — source de vérité : le storage du
    // plugin, insensible à la troncature d'historique.
    // - journal `info:<sid>` : entrées {id, section, content, time} en
    //   ordre de publication, append-only et plafonné ;
    // - valeurs suivies `state:<sid>` : champs {section, key, value, time}
    //   **remplacés à l'identique** (même section + même clé = même
    //   emplacement) — le mécanisme des informations qui changent.
    // Les clés à points (lot1.statut) portent les sous-niveaux du volet.
    // Une section inconnue est refusée : le rendu compte sur le
    // vocabulaire fermé de `rpc.ts`.
    const infoKey = (sid: string) => `info:${sid}`
    const stateKey = (sid: string) => `state:${sid}`
    const MAX_INFO_ENTRIES = 200
    const MAX_STATE_FIELDS = 200
    const MAX_INFO_CONTENT = 4000
    const KEY_PATTERN = /^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*$/
    type InfoEntry = { id: string; section: string; content: string; time: number }
    type StateField = { section: string; key: string; value: string; time: number }

    async function infoEntries(sessionID: string): Promise<InfoEntry[]> {
      const stored = await ctx.storage.get(infoKey(sessionID))
      const list = Array.isArray(stored) ? (stored as any[]) : []
      // Migration : les entrées antérieures aux identifiants n'en ont pas
      // — on en attribue un à la lecture et on persiste : l'identifiant
      // doit être stable, `unpublish` en a besoin.
      let changed = false
      const out = list.map((e, i) => {
        if (e && typeof e.id === "string") return e as InfoEntry
        changed = true
        const time = Number(e?.time ?? Date.now())
        return {
          id: `${time}-${i}`,
          section: String(e?.section ?? ""),
          content: String(e?.content ?? ""),
          time,
        }
      })
      if (changed) await ctx.storage.set(infoKey(sessionID), out)
      return out
    }

    async function stateFields(sessionID: string): Promise<StateField[]> {
      const stored = await ctx.storage.get(stateKey(sessionID))
      return Array.isArray(stored) ? (stored as StateField[]) : []
    }

    // Le volet suit les changements ; jamais bloquant pour l'agent.
    async function notifyInfo(sessionID: string): Promise<void> {
      try {
        await rpcReg?.events.emit("info.changed", { sessionID })
      } catch {
        /* jamais bloquant */
      }
    }

    async function publishInfo(
      sessionID: string,
      section: string,
      content: string,
    ): Promise<{ ok: boolean; count: number; error: string }> {
      const count = (await infoEntries(sessionID)).length
      if (!(SECTIONS as readonly string[]).includes(section)) {
        return {
          ok: false,
          count,
          error: `Section inconnue : ${section}. Sections : ${SECTIONS.join(", ")}`,
        }
      }
      const text = content.trim().slice(0, MAX_INFO_CONTENT)
      if (!text) return { ok: false, count, error: "Contenu vide" }
      const entries = await infoEntries(sessionID)
      const time = Date.now()
      const id = `${time}-${Math.random().toString(36).slice(2, 8)}`
      entries.push({ id, section, content: text, time })
      const capped = entries.slice(-MAX_INFO_ENTRIES)
      await ctx.storage.set(infoKey(sessionID), capped)
      await notifyInfo(sessionID)
      return { ok: true, count: capped.length, error: "" }
    }

    async function setField(
      sessionID: string,
      section: string,
      key: string,
      value: string,
    ): Promise<{ ok: boolean; count: number; error: string }> {
      const count = (await stateFields(sessionID)).length
      if (!(SECTIONS as readonly string[]).includes(section)) {
        return {
          ok: false,
          count,
          error: `Section inconnue : ${section}. Sections : ${SECTIONS.join(", ")}`,
        }
      }
      const k = key.trim()
      if (!KEY_PATTERN.test(k)) {
        return {
          ok: false,
          count,
          error:
            "Clé invalide : segments alphanumériques (tirets acceptés) " +
            "séparés par des points, ex. lot1.statut",
        }
      }
      const v = value.trim().slice(0, MAX_INFO_CONTENT)
      if (!v) return { ok: false, count, error: "Valeur vide" }
      const fields = await stateFields(sessionID)
      const entry: StateField = { section, key: k, value: v, time: Date.now() }
      const idx = fields.findIndex((f) => f.section === section && f.key === k)
      if (idx >= 0) {
        fields[idx] = entry // remplacement : même emplacement, valeur neuve
      } else {
        fields.push(entry)
      }
      const capped = fields.slice(-MAX_STATE_FIELDS)
      await ctx.storage.set(stateKey(sessionID), capped)
      await notifyInfo(sessionID)
      return { ok: true, count: capped.length, error: "" }
    }

    async function unsetField(
      sessionID: string,
      section: string,
      key: string,
    ): Promise<{ ok: boolean; error: string }> {
      const fields = await stateFields(sessionID)
      const k = key.trim()
      const next = fields.filter((f) => !(f.section === section && f.key === k))
      // Clé absente : rien à retirer, l'état demandé est déjà le bon.
      if (next.length === fields.length) return { ok: true, error: "" }
      await ctx.storage.set(stateKey(sessionID), next)
      await notifyInfo(sessionID)
      return { ok: true, error: "" }
    }

    async function unpublishEntry(
      sessionID: string,
      id: string,
    ): Promise<{ ok: boolean; error: string }> {
      const entries = await infoEntries(sessionID)
      const next = entries.filter((e) => e.id !== id)
      if (next.length === entries.length) {
        return { ok: false, error: `Entrée inconnue : ${id}` }
      }
      await ctx.storage.set(infoKey(sessionID), next)
      await notifyInfo(sessionID)
      return { ok: true, error: "" }
    }

    // Modèle de vue complet — le volet (et l'outil panel_info) ne lisent
    // que ça.
    async function infoModel(sessionID: string): Promise<any> {
      const name = await activeProfile(sessionID)
      const profile = name ? (await loadData()).profiles[name] : undefined
      return {
        profile: name ?? "",
        profile_description: profile?.description ?? "",
        chosen: !!(await ctx.storage.get(chosenKey(sessionID))),
        fields: await stateFields(sessionID),
        entries: await infoEntries(sessionID),
      }
    }

    // ---- pont RPC vers la partie GUI (volet latéral `gui-experimental`).
    // Seule source de vérité consultée par le volet : le profil actif
    // vit ici (map + storage), pas dans l'historique de session.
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
        publish: async (input: any) =>
          publishInfo(
            String(input.sessionID),
            String(input.section),
            String(input.content),
          ),
        info: async (input: any) => infoModel(String(input.sessionID)),
        set: async (input: any) =>
          setField(
            String(input.sessionID),
            String(input.section),
            String(input.key),
            String(input.value),
          ),
        unset: async (input: any) =>
          unsetField(String(input.sessionID), String(input.section), String(input.key)),
        unpublish: async (input: any) =>
          unpublishEntry(String(input.sessionID), String(input.id)),
      })
    } catch {
      /* RPC indisponible : le volet affiche son état d'erreur, rien d'autre ne casse */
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
      const isCatalog = (t: string) => /(^|\n)- [\w.-]+ \(\d+ tools/.test(t)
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
      editor.add({
        name: "panel_publish",
        description:
          "Publie une information de session dans le volet « Informations de session » " +
          "(onglet latéral) : section + contenu, horodatés automatiquement. " +
          "À utiliser au fil de l'eau, selon la règle info-session : jalon " +
          "d'avancement, décision validée, blocage, vie des worktrees, ticket, " +
          "friction, lien utile.",
        input: {
          type: "object",
          properties: {
            section: {
              type: "string",
              description: `section d'accueil, parmi : ${SECTIONS.join(", ")}`,
            },
            content: {
              type: "string",
              description: "information courte et fidèle (une phrase, ce qui est vrai)",
            },
          },
          required: ["section", "content"],
          additionalProperties: false,
        },
        execute: async (input: any, context: any) => {
          const r = await publishInfo(
            context.sessionID,
            String(input.section),
            String(input.content),
          )
          return {
            content: r.ok
              ? `Publié dans « ${input.section} » (${r.count} entrées).`
              : `Refusé : ${r.error}`,
          }
        },
      })
      editor.add({
        name: "panel_set",
        description:
          "Pose ou met à jour une valeur suivie du volet « Informations de session » : " +
          "même section + même clé = même emplacement, la valeur remplace la précédente. " +
          "Pour les informations qui changent (statut d'un lot, branche, étape) — à " +
          "l'inverse de panel_publish qui journalise. Clés à points pour les " +
          "sous-niveaux (ex. lot1.statut).",
        input: {
          type: "object",
          properties: {
            section: {
              type: "string",
              description: `section d'accueil, parmi : ${SECTIONS.join(", ")}`,
            },
            key: {
              type: "string",
              description: "clé de l'emplacement, à points pour les sous-niveaux (ex. lot1.statut)",
            },
            value: { type: "string", description: "valeur courante" },
          },
          required: ["section", "key", "value"],
          additionalProperties: false,
        },
        execute: async (input: any, context: any) => {
          const r = await setField(
            context.sessionID,
            String(input.section),
            String(input.key),
            String(input.value),
          )
          return {
            content: r.ok
              ? `Valeur posée : ${input.section}/${input.key} = ${input.value} (${r.count} suivies).`
              : `Refusé : ${r.error}`,
          }
        },
      })
      editor.add({
        name: "panel_unset",
        description:
          "Retire une valeur suivie du volet « Informations de session » — quand " +
          "l'information n'a plus lieu d'être (lot supprimé, suivi clos). " +
          "Silencieux si la clé n'existe pas.",
        input: {
          type: "object",
          properties: {
            section: { type: "string" },
            key: { type: "string" },
          },
          required: ["section", "key"],
          additionalProperties: false,
        },
        execute: async (input: any, context: any) => {
          const r = await unsetField(
            context.sessionID,
            String(input.section),
            String(input.key),
          )
          return {
            content: r.ok
              ? `Retiré : ${input.section}/${input.key}.`
              : `Refusé : ${r.error}`,
          }
        },
      })
      editor.add({
        name: "panel_unpublish",
        description:
          "Retire une entrée du journal du volet « Informations de session » — " +
          "correction d'une entrée fausse ou en doublon (l'identifiant vient de " +
          "panel_info). C'est la seule façon de toucher au journal.",
        input: {
          type: "object",
          properties: {
            id: { type: "string", description: "identifiant de l'entrée (panel_info)" },
          },
          required: ["id"],
          additionalProperties: false,
        },
        execute: async (input: any, context: any) => {
          const r = await unpublishEntry(context.sessionID, String(input.id))
          return { content: r.ok ? `Entrée ${input.id} retirée.` : `Refusé : ${r.error}` }
        },
      })
      editor.add({
        name: "panel_info",
        description:
          "Lit le modèle du volet « Informations de session » : valeurs suivies, " +
          "journal (avec identifiants), profil. À utiliser avant de publier ou de " +
          "mettre à jour quand l'état du volet importe (« où on en est ? », éviter " +
          "un doublon, trouver l'identifiant d'une entrée).",
        input: {
          type: "object",
          properties: {},
          additionalProperties: false,
        },
        execute: async (_input: any, context: any) => ({
          content: JSON.stringify(await infoModel(context.sessionID), null, 2),
        }),
      })
    })
  },
})
