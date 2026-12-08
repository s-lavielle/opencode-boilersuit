// Partie GUI du plugin `profiles` — volet latéral « Session ».
//
// Construite par gui-src/ (`npm run build`) en `gui-experimental.cjs` à
// la racine du plugin : le chargeur de plugins locaux d'OpenCode prend
// ce fichier (API GUI expérimentale, Desktop et onglet web ≥ v2.2.0).
// Prototype : une information — le profil de session activé. Les
// informations suivantes (métriques, worktrees, settings…) viendront
// s'ajouter dans ce même volet.
//
// Données : uniquement par le pont RPC du plugin (`rpc.ts`) — l'état du
// profil vit côté serveur (storage du plugin), jamais deviné côté UI.
import { createEffect, createSignal, onCleanup, Show } from "solid-js"
import { MenuItem, Panel, Plugin, usePlugin } from "@opencode/plugin/gui"

type ProfilInfo = {
  active: boolean
  profile: string
  description: string
  chosen: boolean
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
    },
  },
})

// Volet : profil actif de la session affichée. Le composant lit
// `props.session` en getter réactif (changement de session).
function ProfilView(props: { session: { id: string } }) {
  const ctx = usePlugin<typeof definition>()
  const [info, setInfo] = createSignal<ProfilInfo | null>(null)
  const [error, setError] = createSignal<string | null>(null)

  // Consommation du pont RPC en fetch direct : `ctx.client` se résout
  // côté web sur un client de repli qui refuse tout appel (« The server
  // that runs this plugin is unavailable ») — la route HTTP
  // /api/rpc/profiles/activeProfile, elle, authentifie avec les
  // identifiants de la page.
  const refresh = () => {
    setError(null)
    fetch("/api/rpc/profiles/activeProfile", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ input: { sessionID: props.session.id } }),
      credentials: "same-origin",
    })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((body: any) => setInfo((body?.output ?? null) as ProfilInfo | null))
      .catch((e) => setError(String(e)))
  }

  // Rechargement à chaque changement de session, puis rafraîchissement
  // périodique : l'événement `changed` du RPC ne se consomme pas sans
  // client de plugin fiable côté web.
  createEffect(() => {
    props.session.id
    setInfo(null)
    refresh()
    const timer = setInterval(refresh, 10000)
    onCleanup(() => clearInterval(timer))
  })

  return (
    <div
      style={{
        padding: "12px",
        display: "flex",
        "flex-direction": "column",
        gap: "6px",
      }}
    >
      <div style={{ "font-size": "12px", opacity: "0.7" }}>
        {ctx.t("profil.title")}
      </div>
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
            <div style={{ display: "flex", "flex-direction": "column", gap: "4px" }}>
              <div style={{ "font-size": "16px", "font-weight": "600" }}>
                {i().active ? i().profile : ctx.t("profil.none")}
              </div>
              <Show when={i().active && i().description}>
                <div style={{ "font-size": "12px", opacity: "0.7" }}>
                  {i().description}
                </div>
              </Show>
              <Show when={i().active}>
                <div style={{ "font-size": "11px", opacity: "0.6" }}>
                  {i().chosen ? ctx.t("profil.chosen") : ctx.t("profil.default")}
                </div>
              </Show>
            </div>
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
      render: (props) => <ProfilView session={props.session} />,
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
