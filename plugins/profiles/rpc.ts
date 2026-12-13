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
    // l'état du plugin, jamais par envoi), valeurs suivies (remplacées à
    // l'identique) et journal (append-only), par ordre d'arrivée. Une
    // seule lecture suffit au volet.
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
          fields: {
            type: "array",
            description: "valeurs suivies, par section et clé (remplacées à l'identique)",
            items: {
              type: "object",
              properties: {
                section: { type: "string" },
                key: { type: "string", description: "clé à points : sous-niveaux (lot1.statut)" },
                value: { type: "string" },
                time: { type: "integer", description: "horodatage de dernière mise à jour, epoch ms" },
              },
              required: ["section", "key", "value", "time"],
              additionalProperties: false,
            },
          },
          entries: {
            type: "array",
            description: "journal : entrées append-only, de plus en plus anciennes remontent",
            items: {
              type: "object",
              properties: {
                id: { type: "string", description: "identifiant stable, pour unpublish" },
                section: { type: "string" },
                content: { type: "string" },
                time: { type: "integer", description: "horodatage epoch ms" },
              },
              required: ["id", "section", "content", "time"],
              additionalProperties: false,
            },
          },
        },
        required: ["profile", "profile_description", "chosen", "fields", "entries"],
        additionalProperties: false,
      },
    },

    // Pose (ou remplace) une valeur suivie. La clé identifie l'emplacement :
    // même section + même clé = même emplacement, la valeur remplace la
    // précédente. C'est le mécanisme des informations qui changent — à
    // l'inverse du journal (publish), qui garde tout.
    set: {
      input: {
        type: "object",
        properties: {
          sessionID: { type: "string" },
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
        required: ["sessionID", "section", "key", "value"],
        additionalProperties: false,
      },
      output: {
        type: "object",
        properties: {
          ok: { type: "boolean" },
          count: { type: "integer", description: "valeurs suivies après écriture" },
          error: { type: "string", description: "vide si ok" },
        },
        required: ["ok", "count", "error"],
        additionalProperties: false,
      },
    },

    // Retire une valeur suivie (l'information n'a plus lieu d'être : lot
    // supprimé, suivi clos). Refus silencieux si la clé n'existe pas.
    unset: {
      input: {
        type: "object",
        properties: {
          sessionID: { type: "string" },
          section: { type: "string" },
          key: { type: "string" },
        },
        required: ["sessionID", "section", "key"],
        additionalProperties: false,
      },
      output: {
        type: "object",
        properties: {
          ok: { type: "boolean" },
          error: { type: "string", description: "vide si ok" },
        },
        required: ["ok", "error"],
        additionalProperties: false,
      },
    },

    // Retire une entrée de journal (correction : entrée fausse, doublon).
    // Le journal est append-only par défaut — cette porte de sortie est la
    // seule façon d'y toucher.
    unpublish: {
      input: {
        type: "object",
        properties: {
          sessionID: { type: "string" },
          id: { type: "string", description: "identifiant de l'entrée (donné par info)" },
        },
        required: ["sessionID", "id"],
        additionalProperties: false,
      },
      output: {
        type: "object",
        properties: {
          ok: { type: "boolean" },
          error: { type: "string", description: "vide si ok" },
        },
        required: ["ok", "error"],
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
