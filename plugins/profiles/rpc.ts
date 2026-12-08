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
  },
})
