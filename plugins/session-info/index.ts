// Plugin `session-info` — tableau de bord de session : journal et
// valeurs suivies, publiés par l'agent, affichés dans le volet latéral
// « Informations de session ».
//
// Positionnement : ce plugin n'est ni un gestionnaire de tâches
// (todowrite/todoread), ni un moteur d'objectifs (`/goal`) — il ne
// décide de rien et ne relance rien. Il montre : l'état actuel (valeurs
// suivies, remplacées à l'identique) et l'histoire (journal append-only)
// d'une session, pour qu'on sache où elle en est sans l'ouvrir.
//
// Deux mécanismes, deux usages — source de vérité : le storage du
// plugin, insensible à la troncature d'historique de la conversation.
// - journal `info:<sid>` : entrées {id, section, content, time} en ordre
//   de publication, append-only et plafonnées ;
// - valeurs suivies `state:<sid>` : champs {section, key, value, time}
//   **remplacés à l'identique** (même section + même clé = même
//   emplacement) — le mécanisme des informations qui changent.
// Les clés à points (parent.enfant) portent les sous-niveaux du volet.
// Le vocabulaire d'affichage (sections, libellés) vient des options du
// plugin : le plugin n'impose aucune nature de données. `sections` ferme
// le vocabulaire ; sans elle, il est ouvert.
import { Plugin } from "@opencode/plugin"
import { SessionInfo } from "./rpc"

type InfoEntry = { id: string; section: string; content: string; time: number }
type StateField = { section: string; key: string; value: string; time: number }

export default Plugin.define({
  id: "session-info",
  async setup(ctx) {
    // Vocabulaire d'affichage : entièrement déclaré par le déploiement
    // (options du plugin) — aucune section ni aucun libellé par défaut.
    // `sections` (ordonnée) ferme le vocabulaire ; absente, il est ouvert
    // et les sections s'affichent par leur clé (sauf `labels`).
    const opts: any = (ctx as any).options ?? {}
    const SECTIONS: string[] = Array.isArray(opts.sections)
      ? opts.sections.map(String)
      : []
    const LABELS: Record<string, unknown> =
      opts.labels && typeof opts.labels === "object" ? opts.labels : {}
    const labelOf = (id: string): string =>
      LABELS[id] ? String(LABELS[id]) : id
    const sectionHint = SECTIONS.length
      ? `section d'accueil, parmi : ${SECTIONS.join(", ")}`
      : "section d'accueil (vocabulaire libre)"
    const sectionRejected = (section: string) =>
      SECTIONS.length > 0 && !SECTIONS.includes(section)

    const infoKey = (sid: string) => `info:${sid}`
    const stateKey = (sid: string) => `state:${sid}`
    const MAX_INFO_ENTRIES = 200
    const MAX_STATE_FIELDS = 200
    const MAX_CONTENT = 4000
    const KEY_PATTERN = /^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*$/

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

    function sectionError(section: string): string {
      return `Section inconnue : ${section}. Sections : ${SECTIONS.join(", ")}`
    }

    async function publishInfo(
      sessionID: string,
      section: string,
      content: string,
    ): Promise<{ ok: boolean; count: number; error: string }> {
      const count = (await infoEntries(sessionID)).length
      if (sectionRejected(section)) {
        return { ok: false, count, error: sectionError(section) }
      }
      const text = content.trim().slice(0, MAX_CONTENT)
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
      if (sectionRejected(section)) {
        return { ok: false, count, error: sectionError(section) }
      }
      const k = key.trim()
      if (!KEY_PATTERN.test(k)) {
        return {
          ok: false,
          count,
          error:
            "Clé invalide : segments alphanumériques (tirets acceptés) " +
            "séparés par des points, ex. parent.enfant",
        }
      }
      const v = value.trim().slice(0, MAX_CONTENT)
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

    // Vocabulaire d'affichage du volet : sections ordonnées (config) puis
    // celles que le vocabulaire ne prévoit pas mais que les données
    // portent, avec leur libellé (config, ou clé brute). La GUI ne lit
    // pas la config : elle reçoit le vocabulaire dans le modèle.
    function vocabulary(fields: StateField[], entries: InfoEntry[]) {
      const ids: string[] = [...SECTIONS]
      const seen = new Set(ids)
      for (const f of fields) {
        if (!seen.has(f.section)) {
          seen.add(f.section)
          ids.push(f.section)
        }
      }
      for (const e of entries) {
        if (!seen.has(e.section)) {
          seen.add(e.section)
          ids.push(e.section)
        }
      }
      return ids.map((id) => ({ id, label: labelOf(id) }))
    }

    // Modèle de vue complet — le volet (et l'outil panel_info) ne lisent
    // que ça.
    async function infoModel(sessionID: string): Promise<any> {
      const fields = await stateFields(sessionID)
      const entries = await infoEntries(sessionID)
      return { sections: vocabulary(fields, entries), fields, entries }
    }

    // ---- pont RPC vers la partie GUI (volet latéral `gui-experimental`).
    let rpcReg: any = null
    try {
      rpcReg = await ctx.rpc.register(SessionInfo, {
        publish: async (input: any) =>
          publishInfo(
            String(input.sessionID),
            String(input.section),
            String(input.content),
          ),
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
        info: async (input: any) => infoModel(String(input.sessionID)),
      })
    } catch {
      /* RPC indisponible : le volet affiche son état d'erreur */
    }

    // ---- outils agent : publier, mettre à jour, corriger, relire.
    await ctx.tool.transform((editor: any) => {
      editor.add({
        name: "panel_publish",
        description:
          "Publie une information de session dans le volet « Informations de session » " +
          "(onglet latéral) : section + contenu, horodatés automatiquement. Pour les " +
          "événements datés : jalon franchi, décision prise, blocage survenu — à " +
          "l'inverse de panel_set qui met à jour une valeur courante.",
        input: {
          type: "object",
          properties: {
            section: {
              type: "string",
              description: sectionHint,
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
          "Pour les informations qui changent (état, étape, valeur courante) — à " +
          "l'inverse de panel_publish qui journalise. Clés à points pour les " +
          "sous-niveaux (ex. parent.enfant).",
        input: {
          type: "object",
          properties: {
            section: {
              type: "string",
              description: sectionHint,
            },
            key: {
              type: "string",
              description: "clé de l'emplacement, à points pour les sous-niveaux (ex. parent.enfant)",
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
          "l'information n'a plus lieu d'être (information périmée, suivi clos). " +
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
          "journal (avec identifiants). À utiliser avant de publier ou de mettre à " +
          "jour quand l'état du volet importe (« où on en est ? », éviter un " +
          "doublon, trouver l'identifiant d'une entrée).",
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
