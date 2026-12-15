// Contrat RPC du plugin `session-info` — pont entre la partie serveur
// (index.ts) et la partie GUI (`gui-experimental.cjs`, construite depuis
// gui-src/). Ne contient que la définition : exporté (`./rpc`) pour que
// d'autres plugins et clients l'importent sans charger
// l'implémentation.
import { Rpc } from "@opencode/plugin/rpc"

// Vocabulaire d'affichage : entièrement déclaré par le déploiement, via
// les options du plugin — `sections` (identifiants ordonnés, qui ferment
// le vocabulaire) et `labels` (libellés affichés). Le plugin n'impose ni
// section ni libellé ; sans `sections`, le vocabulaire est ouvert et tout
// s'affiche par sa clé. Le volet reçoit le vocabulaire dans le modèle
// `info` (il ne lit pas la config).

export const SessionInfo = Rpc.define({
  id: "session-info",
  methods: {
    // Journal : publication d'une information datée. Append-only et
    // plafonnée côté serveur.
    publish: {
      input: {
        type: "object",
        properties: {
          sessionID: { type: "string" },
          section: {
            type: "string",
            description: "section d'accueil, parmi le vocabulaire configuré (libre si non configuré)",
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

    // Valeurs suivies : pose (ou remplace) un emplacement à clé. Même
    // section + même clé = même emplacement, la valeur remplace la
    // précédente. C'est le mécanisme des informations qui changent — à
    // l'inverse du journal (publish), qui garde tout.
    set: {
      input: {
        type: "object",
        properties: {
          sessionID: { type: "string" },
          section: {
            type: "string",
            description: "section d'accueil, parmi le vocabulaire configuré (libre si non configuré)",
          },
          key: {
            type: "string",
            description: "clé de l'emplacement, à points pour les sous-niveaux (ex. parent.enfant)",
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

    // Retire une valeur suivie (l'information n'a plus lieu d'être).
    // Idempotent : une clé absente est déjà l'état demandé.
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
    // Le journal est append-only par défaut — cette porte de sortie est
    // la seule façon d'y toucher.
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

    // Modèle de vue du volet : valeurs suivies (remplacées à l'identique)
    // et journal (append-only), par ordre d'arrivée. Une seule lecture
    // suffit au volet.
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
          sections: {
            type: "array",
            description:
              "vocabulaire d'affichage : sections ordonnées avec leur libellé (config du déploiement, clé brute sinon)",
            items: {
              type: "object",
              properties: {
                id: { type: "string" },
                label: { type: "string" },
              },
              required: ["id", "label"],
              additionalProperties: false,
            },
          },
          fields: {
            type: "array",
            description: "valeurs suivies, par section et clé (remplacées à l'identique)",
            items: {
              type: "object",
              properties: {
                section: { type: "string" },
                key: { type: "string", description: "clé à points : sous-niveaux (parent.enfant)" },
                value: { type: "string" },
                time: { type: "integer", description: "horodatage de dernière mise à jour, epoch ms" },
              },
              required: ["section", "key", "value", "time"],
              additionalProperties: false,
            },
          },
          entries: {
            type: "array",
            description: "journal : entrées append-only, en ordre de publication",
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
        required: ["sections", "fields", "entries"],
        additionalProperties: false,
      },
    },
  },
  events: {
    // Émis à chaque changement du modèle (publish, set, unset,
    // unpublish) : le volet s'y rafraîchit.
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
