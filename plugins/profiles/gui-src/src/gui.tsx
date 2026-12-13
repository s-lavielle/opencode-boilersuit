// Partie GUI du plugin `profiles` — volet latéral « Session ».
//
// Construite par gui-src/ (`npm run build`) en `gui-experimental.cjs` à
// la racine du plugin : le chargeur de plugins locaux d'OpenCode prend
// ce fichier (API GUI expérimentale, Desktop et onglet web ≥ v2.2.0).
// Le volet rend le modèle d'informations de session : profil actif
// (fourni par l'état du plugin), valeurs suivies (remplacées à
// l'identique, clés à points pour les sous-niveaux) et journal
// (append-only) — voir `rpc.ts` pour le vocabulaire.
//
// Données : uniquement par le pont RPC du plugin (`rpc.ts`) — l'état
// vit côté serveur (storage du plugin), jamais deviné côté UI.
import { createEffect, createSignal, For, onCleanup, Show } from "solid-js"
import { MenuItem, Panel, Plugin, usePlugin } from "@opencode/plugin/gui"

type FieldEntry = { section: string; key: string; value: string; time: number }
type JournalEntry = { id: string; section: string; content: string; time: number }
type SessionInfo = {
  profile: string
  profile_description: string
  chosen: boolean
  fields: FieldEntry[]
  entries: JournalEntry[]
}

// Ordre d'affichage des sections — à maintenir en phase avec SECTIONS
// de `rpc.ts`. Le bundle GUI ne l'importe pas : il doit rester autonome
// (sans dépendance à `@opencode/plugin/rpc`, non résolue côté hôte web).
const SECTION_ORDER = [
  "avancement",
  "decision",
  "blocage",
  "worktree",
  "ticket",
  "friction",
  "lien",
]

// Sous-niveaux : une clé à points (lot1.statut) devient une branche
// (lot1) portant une feuille (statut). Profondeur libre ; l'ordre des
// champs est celui de la première pose (stable au remplacement).
type TreeNode = {
  label: string
  field?: FieldEntry
  children: Map<string, TreeNode>
}

function buildTree(fields: FieldEntry[]): TreeNode {
  const root: TreeNode = { label: "", children: new Map() }
  for (const f of fields) {
    const segs = f.key.split(".").filter(Boolean)
    let node = root
    for (const s of segs.length ? segs : [f.key]) {
      let child = node.children.get(s)
      if (!child) {
        child = { label: s, children: new Map() }
        node.children.set(s, child)
      }
      node = child
    }
    node.field = f
  }
  return root
}

// Déclarations (icônes, libellés) : lisibles par les setups sans
// import circulaire avec la définition complète.
const definition = Plugin.define({
  i18n: {
    en: {
      title: "Session",
      "panel.title": "Session",
      "menu.open": "Session info",
      "profil.title": "Active profile",
      "profil.none": "None yet (default profile on first prompt)",
      "profil.default": "default profile",
      "profil.chosen": "chosen by you",
      "profil.loading": "Loading…",
      "entries.none": "No information published yet.",
      "journal.title": "Journal",
      "section.avancement": "Progress",
      "section.decision": "Decisions",
      "section.blocage": "Blockers",
      "section.worktree": "Worktrees",
      "section.ticket": "Tickets",
      "section.friction": "Frictions",
      "section.lien": "Links",
    },
    fr: {
      title: "Session",
      "panel.title": "Session",
      "menu.open": "Informations de session",
      "profil.title": "Profil actif",
      "profil.none": "Aucun pour l'instant (profil par défaut à la première demande)",
      "profil.default": "profil par défaut",
      "profil.chosen": "choisi par vous",
      "profil.loading": "Chargement…",
      "entries.none": "Aucune information publiée pour l'instant.",
      "journal.title": "Journal",
      "section.avancement": "Avancement",
      "section.decision": "Décisions",
      "section.blocage": "Blocages",
      "section.worktree": "Worktrees",
      "section.ticket": "Tickets",
      "section.friction": "Frictions",
      "section.lien": "Liens",
    },
  },
})

// Branche de l'arbre des valeurs suivies : en-tête de branche (ou
// feuille étiquetée), puis les enfants indentés.
function TreeBranch(props: { node: TreeNode; depth: number }) {
  return (
    <div
      style={{
        display: "flex",
        "flex-direction": "column",
        gap: "2px",
        "padding-left": props.depth > 0 ? "12px" : "0",
      }}
    >
      <Show
        when={props.node.field}
        fallback={
          <Show when={props.node.label}>
            <div style={{ "font-size": "12px", opacity: "0.7" }}>{props.node.label}</div>
          </Show>
        }
      >
        {(f) => (
          <div style={{ display: "flex", gap: "6px", "align-items": "baseline" }}>
            <div style={{ "font-size": "12px", "font-weight": "600" }}>
              {props.node.label}
            </div>
            <div style={{ "font-size": "12px", "white-space": "pre-wrap", flex: "1" }}>
              {f().value}
            </div>
            <div style={{ "font-size": "11px", opacity: "0.6" }}>
              {new Date(f().time).toLocaleTimeString()}
            </div>
          </div>
        )}
      </Show>
      <For each={[...props.node.children.values()]}>
        {(child) => <TreeBranch node={child} depth={props.depth + 1} />}
      </For>
    </div>
  )
}

// Volet : modèle d'informations de la session affichée. Le composant
// lit `props.session` en getter réactif (changement de session).
function InfoView(props: { session: { id: string } }) {
  const ctx = usePlugin<typeof definition>()
  const [info, setInfo] = createSignal<SessionInfo | null>(null)
  const [error, setError] = createSignal<string | null>(null)

  // Consommation du pont RPC en fetch direct : `ctx.client` se résout
  // côté web sur un client de repli qui refuse tout appel (« The server
  // that runs this plugin is unavailable ») — la route HTTP
  // /api/rpc/profiles/info, elle, authentifie avec les identifiants de
  // la page.
  const refresh = () => {
    setError(null)
    fetch("/api/rpc/profiles/info", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ input: { sessionID: props.session.id } }),
      credentials: "same-origin",
    })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((body: any) => setInfo((body?.output ?? null) as SessionInfo | null))
      .catch((e) => setError(String(e)))
  }

  // Rechargement à chaque changement de session, puis rafraîchissement
  // périodique : l'événement `info.changed` du RPC ne se consomme pas
  // sans client de plugin fiable côté web.
  createEffect(() => {
    props.session.id
    setInfo(null)
    refresh()
    const timer = setInterval(refresh, 10000)
    onCleanup(() => clearInterval(timer))
  })

  // Sections dans l'ordre du modèle (valeurs suivies + journal groupés),
  // puis les sections inconnues (un serveur plus récent que le bundle
  // peut publier une section non prévue — l'afficher plutôt que la
  // perdre).
  const sections = () => {
    const bySection = new Map<
      string,
      { fields: FieldEntry[]; entries: JournalEntry[] }
    >()
    const get = (s: string) => {
      let g = bySection.get(s)
      if (!g) {
        g = { fields: [], entries: [] }
        bySection.set(s, g)
      }
      return g
    }
    for (const f of info()?.fields ?? []) get(f.section).fields.push(f)
    for (const e of info()?.entries ?? []) get(e.section).entries.push(e)
    const known = SECTION_ORDER.filter((s) => bySection.has(s))
    const extra = [...bySection.keys()].filter((s) => !SECTION_ORDER.includes(s))
    return [...known, ...extra].map((s) => ({ section: s, ...bySection.get(s)! }))
  }

  return (
    <div
      style={{
        padding: "12px",
        display: "flex",
        "flex-direction": "column",
        gap: "10px",
        overflow: "auto",
      }}
    >
      <Show
        when={!error()}
        fallback={
          <div style={{ "font-size": "12px", color: "crimson" }}>{error()}</div>
        }
      >
        <Show
          when={info()}
          fallback={
            <div style={{ "font-size": "12px", opacity: "0.7" }}>
              {ctx.t("profil.loading")}
            </div>
          }
        >
          {(i) => (
            <>
              {/* Profil actif : fourni par l'état du plugin, jamais
                  envoyé — c'est la première section du modèle. */}
              <div style={{ display: "flex", "flex-direction": "column", gap: "4px" }}>
                <div style={{ "font-size": "12px", opacity: "0.7" }}>
                  {ctx.t("profil.title")}
                </div>
                <div style={{ "font-size": "16px", "font-weight": "600" }}>
                  {i().profile || ctx.t("profil.none")}
                </div>
                <Show when={i().profile && i().profile_description}>
                  <div style={{ "font-size": "12px", opacity: "0.7" }}>
                    {i().profile_description}
                  </div>
                </Show>
                <Show when={i().profile}>
                  <div style={{ "font-size": "11px", opacity: "0.6" }}>
                    {i().chosen ? ctx.t("profil.chosen") : ctx.t("profil.default")}
                  </div>
                </Show>
              </div>

              {/* Sections : valeurs suivies (arbre, en haut) puis
                  journal (entrées datées, en bas). */}
              <Show
                when={sections().length > 0}
                fallback={
                  <div style={{ "font-size": "12px", opacity: "0.7" }}>
                    {ctx.t("entries.none")}
                  </div>
                }
              >
                <For each={sections()}>
                  {(s) => (
                    <div style={{ display: "flex", "flex-direction": "column", gap: "4px" }}>
                      <div style={{ "font-size": "12px", opacity: "0.7" }}>
                        {ctx.t(`section.${s.section}`) || s.section}
                      </div>
                      <Show when={s.fields.length > 0}>
                        <TreeBranch node={buildTree(s.fields)} depth={0} />
                      </Show>
                      <Show when={s.entries.length > 0 && s.fields.length > 0}>
                        <div style={{ "font-size": "11px", opacity: "0.6" }}>
                          {ctx.t("journal.title")}
                        </div>
                      </Show>
                      <For each={s.entries}>
                        {(e) => (
                          <div style={{ display: "flex", "flex-direction": "column", gap: "2px" }}>
                            <div style={{ "font-size": "12px", "white-space": "pre-wrap" }}>
                              {e.content}
                            </div>
                            <div style={{ "font-size": "11px", opacity: "0.6" }}>
                              {new Date(e.time).toLocaleTimeString()}
                            </div>
                          </div>
                        )}
                      </For>
                    </div>
                  )}
                </For>
              </Show>
            </>
          )}
        </Show>
      </Show>
    </div>
  )
}

export default Plugin.define({
  ...definition,
  setup(ctx) {
    const tab = {
      id: "profil",
      get title() {
        return ctx.t("panel.title")
      },
      closable: false,
      fallback: true,
      tabbable: true,
    }

    // Volet latéral de la session. L'app ne montre que les onglets
    // mémorisés pour la session (`input.open`) : l'onglet s'ouvre par le
    // lanceur du menu « + », puis reste en place.
    ctx.add(Panel, {
      id: "main",
      region: "side",
      width: "narrow",
      list: (input) => (input.open.includes("profil") ? [tab] : []),
      render: (props) => <InfoView session={props.session} />,
    })

    // Lanceur du volet (menu « + » et vue « Nouvel onglet » de la région
    // latérale) : ouvre et mémorise l'onglet « profil » de la session.
    // `opened` masque le lanceur des listes tant que l'onglet est ouvert
    // (le menu « + » continue de le lister) — sinon le clic y est sans
    // effet et l'entrée fausse le lanceur.
    ctx.add(MenuItem, (): MenuItem => {
      const session = ctx.sessions.current()
      return {
        menu: "session.panel",
        id: "open",
        get title() {
          return ctx.t("menu.open")
        },
        icon: "status",
        opened: !!session && ctx.layout.state(`${ctx.id}:profil`, session) !== "closed",
        run: () => {
          if (session) ctx.layout.open(`${ctx.id}:profil`, session)
        },
      }
    })
  },
})
