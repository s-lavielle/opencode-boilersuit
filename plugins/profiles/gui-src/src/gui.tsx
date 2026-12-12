// Partie GUI du plugin `profiles` — volet latéral « Session ».
//
// Construite par gui-src/ (`npm run build`) en `gui-experimental.cjs` à
// la racine du plugin : le chargeur de plugins locaux d'OpenCode prend
// ce fichier (API GUI expérimentale, Desktop et onglet web ≥ v2.2.0).
// Le volet rend le modèle d'informations de session : profil actif
// (fourni par l'état du plugin) + sections publiées pendant la session
// (`publish`, voie RPC — voir `rpc.ts` pour le vocabulaire).
//
// Données : uniquement par le pont RPC du plugin (`rpc.ts`) — l'état
// vit côté serveur (storage du plugin), jamais deviné côté UI.
import { createEffect, createSignal, For, onCleanup, Show } from "solid-js"
import { MenuItem, Panel, Plugin, usePlugin } from "@opencode/plugin/gui"

type InfoEntry = { section: string; content: string; time: number }
type SessionInfo = {
  profile: string
  profile_description: string
  chosen: boolean
  entries: InfoEntry[]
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

  // Sections dans l'ordre du modèle, puis les sections inconnues (un
  // serveur plus récent que le bundle peut publier une section non
  // prévue — l'afficher plutôt que la perdre).
  const grouped = () => {
    const bySection = new Map<string, InfoEntry[]>()
    for (const e of info()?.entries ?? []) {
      const list = bySection.get(e.section) ?? []
      list.push(e)
      bySection.set(e.section, list)
    }
    const known = SECTION_ORDER.filter((s) => bySection.has(s))
    const extra = [...bySection.keys()].filter((s) => !SECTION_ORDER.includes(s))
    return [...known, ...extra].map((s) => ({
      section: s,
      entries: bySection.get(s) ?? [],
    }))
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

              {/* Sections publiées pendant la session, par section puis
                  dans l'ordre de publication (le volet est un journal). */}
              <Show
                when={grouped().length > 0}
                fallback={
                  <div style={{ "font-size": "12px", opacity: "0.7" }}>
                    {ctx.t("entries.none")}
                  </div>
                }
              >
                <For each={grouped()}>
                  {(g) => (
                    <div style={{ display: "flex", "flex-direction": "column", gap: "4px" }}>
                      <div style={{ "font-size": "12px", opacity: "0.7" }}>
                        {ctx.t(`section.${g.section}`) || g.section}
                      </div>
                      <For each={g.entries}>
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
