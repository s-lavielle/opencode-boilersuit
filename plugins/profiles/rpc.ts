// Contrat RPC du plugin `profiles` — pont entre la partie serveur
// (index.ts) et la partie GUI (`gui-experimental.cjs`, construite depuis
// gui-src/). Ne contient que la définition : importable par les deux
// côtés sans traîner de code d'exécution.
//
// Pourquoi un RPC plutôt que la lecture directe de l'entrée
// `profil-actif` : l'état du profil vit dans le storage du plugin
// (`active:<sid>`, survit à la troncature d'historique) — seule la
// partie serveur le tient à jour. Le volet latéral n'interroge que ce
// pont (API GUI expérimentale d'OpenCode Desktop/web, ≥ v2.2.0).
import { Rpc } from "@opencode/plugin/rpc"

// Vocabulaire fermé des sections d'information publiées pendant la
// session. Fermé volontairement : le volet latéral range et rend par
// section — une section libre casserait le modèle de vue. L'étendre =
// l'ajouter ici ET au rendu GUI (gui-src).
export const SECTIONS = [
  "avancement",
  "decision",
  "blocage",
  "worktree",
  "ticket",
  "friction",
  "lien",
] as const

export const Profiles = Rpc.define({
  id: "profiles",
  methods: {
    // Profil actif d'une session : nom, description, et s'il a été
    // choisi par l'utilisateur (sinon : profil par défaut silencieux).
    activeProfile: {
      input: {
        type: "object",
        properties: { sessionID: { type: "string" } },
        required: ["sessionID"],
        additionalProperties: false,
      },
      output: {
        type: "object",
        properties: {
          active: { type: "boolean" },
          profile: { type: "string" },
          description: { type: "string" },
          chosen: { type: "boolean" },
        },
        required: ["active", "profile", "description", "chosen"],
        additionalProperties: false,
      },
    },

    // Publication d'une information de session (section + contenu) par
    // l'agent — canal `/api/rpc/profiles/publish`, voie aussi ouverte
    // outil `panel_publish` (lot suivant). Entrée append-only, plafonnée
    // côté serveur.
    publish: {
      input: {
        type: "object",
        properties: {
          sessionID: { type: "string" },
          section: {
            type: "string",
            description: `section d'accueil, parmi : ${SECTIONS.join(", ")}`,
          },
          content: { type: "string", description: "contenu de l'information" },
        },
        required: ["sessionID", "section", "content"],
        additionalProperties: false,
      },
      output: {
        type: "object",
        properties: {
          ok: { type: "boolean" },
          count: { type: "integer", description: "entrées stockées après écriture" },
          error: { type: "string", description: "vide si ok" },
        },
        required: ["ok", "count", "error"],
        additionalProperties: false,
      },
    },

    // Modèle de vue du volet « Informations » : profil actif (fourni par
    // l'état du plugin, jamais par envoi) + entrées publiées, par ordre
    // de publication. Une seule lecture suffit au volet.
    info: {
      input: {
        type: "object",
        properties: { sessionID: { type: "string" } },
        required: ["sessionID"],
        additionalProperties: false,
      },
      output: {
        type: "object",
        properties: {
          profile: { type: "string" },
          profile_description: { type: "string" },
          chosen: { type: "boolean" },
          entries: {
            type: "array",
            items: {
              type: "object",
              properties: {
                section: { type: "string" },
                content: { type: "string" },
                time: { type: "integer", description: "horodatage epoch ms" },
              },
              required: ["section", "content", "time"],
              additionalProperties: false,
            },
          },
        },
        required: ["profile", "profile_description", "chosen", "entries"],
        additionalProperties: false,
      },
    },
  },
  events: {
    // Émis à chaque activation de profil : le volet s'y rafraîchit.
    changed: {
      schema: {
        type: "object",
        properties: {
          sessionID: { type: "string" },
          profile: { type: "string" },
        },
        required: ["sessionID", "profile"],
        additionalProperties: false,
      },
    },
    // Émis à chaque publication d'information : le volet se rafraîchit.
    "info.changed": {
      schema: {
        type: "object",
        properties: {
          sessionID: { type: "string" },
        },
        required: ["sessionID"],
        additionalProperties: false,
      },
    },
  },
})
