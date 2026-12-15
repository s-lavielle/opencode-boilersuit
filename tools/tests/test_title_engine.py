#!/usr/bin/env python3
"""Garde de non-régression : le marqueur d'état ne mange jamais l'intitulé.

Ce que ça protège : l'incident du 2026-12-12 — après l'automatisation des
marqueurs, les onglets de session se résumaient au caractère (« ▶ », « ? »)
et l'intitulé était détruit. Deux causes dans
`plugins/session-status-to-title/index.js` :

- `applyMark` composait le titre depuis le seul storage du plugin : sur une
  session neuve (aucun intitulé stocké), il écrasait le titre affiché par un
  marqueur nu ;
- la garde anti-écrasement ré-imposait ce marqueur nu (`wanted`) par-dessus
  l'auto-titre d'OpenCode, qui venait pourtant de fournir un intitulé.

Ce test rejoue le **vrai plugin** (importé tel quel, pas une copie de sa
logique) branché sur un `ctx` factice et exerce les deux chemins. Sans lui,
une régression silencieuse ré-écraserait les titres — les tests de
`test_title_guard.py` ne couvrent que la regex de reconnaissance.

Couvre aussi, depuis le 2026-12-14 : le `✓` posé par l'outil `skill`
(qui n'émet aucun `session.skill.activated` — constat du 2026-12-14),
le `skill` traité en méta-outil (sans marqueur), et le marqueur `✕`
d'interruption (posé à `session.execution.interrupted`, retiré à la
reprise). Depuis le 2026-12-15 : la sémantique « cycle d'exécution » —
`▶` suit `execution.started`, `?` la fin de tour (ce qui couvre les
questions posées en prose, constat du 2026-12-15) — et le `✓` qui tient
face à une exécution de clôture.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_title_engine.py
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "session-status-to-title" / "index.js"

SCENARIO = r"""
import plugin from "./plugin.mjs";
import assert from "node:assert";

// --- ctx factice : storage, titres, hooks, bus d'événements.
const storage = new Map();
const titles = new Map();
const updates = [];
const toolHooks = {};
const sessionHooks = {};
const queue = [];
let wakeup = null;

const ctx = {
  location: { directory: "/tmp/none" },
  storage: {
    get: async (k) => storage.get(k),
    set: async (k, v) => { storage.set(k, v); },
  },
  session: {
    get: async ({ sessionID }) => ({ id: sessionID, title: titles.get(sessionID) || "" }),
    update: async ({ sessionID, title }) => {
      titles.set(sessionID, title);
      updates.push({ sessionID, title });
    },
    context: async () => [{}],
    synthetic: async () => {},
    prompt: async () => {},
    hook: async (name, fn) => { (sessionHooks[name] ||= []).push(fn); },
  },
  tool: {
    transform: async (fn) => fn({ add: (t) => { /* outil enregistré */ } }),
    hook: async (name, fn) => { (toolHooks[name] ||= []).push(fn); },
  },
  event: {
    subscribe: async function* () {
      while (true) {
        while (queue.length) yield queue.shift();
        await new Promise((r) => { wakeup = r; });
      }
    },
  },
  mcp: { list: async () => ({ data: [] }) },
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function waitFor(fn, label, timeout = 3000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    if (fn()) return;
    await sleep(10);
  }
  assert.fail("timeout en attente : " + label);
}
const runBefore = async (sid, tool, input) => {
  for (const fn of toolHooks["execute.before"] || []) await fn({ sessionID: sid, tool, input });
};
const runAfter = async (sid, tool) => {
  for (const fn of toolHooks["execute.after"] || []) await fn({ sessionID: sid, tool });
};
const runPrompt = async (sid, text) => {
  for (const fn of sessionHooks["prompt"] || []) await fn({ sessionID: sid, prompt: { text } });
};
// Un événement du bus (interruption, reprise, renommage…).
const emit = (type, data) => {
  queue.push({ type, data });
  if (wakeup) { const r = wakeup; wakeup = null; r(); }
};
// OpenCode a déjà renommé (titre affiché) quand l'événement arrive.
const autoTitle = (sid, title) => {
  titles.set(sid, title);
  emit("session.renamed", { sessionID: sid, title });
};
const updatesOf = (sid) => updates.filter((u) => u.sessionID === sid).map((u) => u.title);

await plugin.setup(ctx);

// --- 1. Exécution en cours sur une session qui a déjà un titre : le
// marqueur suit le cycle d'exécution et s'ajoute, il ne remplace jamais
// l'intitulé.
titles.set("ses_neuve", "Sujet du jour");
emit("session.execution.started", { sessionID: "ses_neuve" });
await waitFor(() => titles.get("ses_neuve") === "▶ Sujet du jour",
  "« ▶ » à l'exécution, avec l'intitulé");

// --- 2. Question puis réponse : « ? » posé puis retiré, retour au « ▶ »
// (l'exécution reprend), intitulé intact.
titles.set("ses_question", "Sujet question");
emit("session.execution.started", { sessionID: "ses_question" });
await waitFor(() => titles.get("ses_question") === "▶ Sujet question", "exécution lancée");
await runBefore("ses_question", "question");
assert.strictEqual(titles.get("ses_question"), "? Sujet question", "« ? » posé avec l'intitulé");
await runAfter("ses_question", "question");
assert.strictEqual(titles.get("ses_question"), "▶ Sujet question",
  "retrait de « ? » : retour au marqueur d'exécution");

// --- 3. Tour terminé avec une question en PROSE : « ? » posé quand même.
// Ce test protège le constat 2026-12-15 : une demande de validation en
// fin de message restait en « ▶ » alors que la session attendait
// l'utilisateur — l'outil `question` seul était visible du moteur.
titles.set("ses_prose", "Sujet prose");
emit("session.execution.started", { sessionID: "ses_prose" });
await waitFor(() => titles.get("ses_prose") === "▶ Sujet prose", "exécution lancée");
emit("session.execution.succeeded", { sessionID: "ses_prose" });
await waitFor(() => titles.get("ses_prose") === "? Sujet prose",
  "tour terminé : la session attend l'utilisateur, question en prose comprise");

// --- 4. Session sans aucun intitulé connu : RIEN n'est écrit (surtout pas
// un marqueur nu), puis l'auto-titre d'OpenCode est adopté avec le marqueur.
titles.set("ses_vide", "");
emit("session.execution.started", { sessionID: "ses_vide" });
await sleep(50);
assert.strictEqual(titles.get("ses_vide"), "",
  "sans intitulé connu : aucun écrit — jamais de marqueur nu");
autoTitle("ses_vide", "Titre auto");
await waitFor(() => titles.get("ses_vide") === "▶ Titre auto",
  "auto-titre adopté, marqueur d'exécution ré-imposé");

// --- 5. Session corrompue (titre réduit à un marqueur nu, reste d'un
// écrasement) : l'auto-titre est adopté, le marqueur nu n'est pas ré-imposé.
storage.set("title:ses_corrompue", "?");
storage.set("mark:ses_corrompue", { mode: "idle", base: "" });
autoTitle("ses_corrompue", "Titre récupéré");
await waitFor(() => storage.get("title:ses_corrompue") === "Titre récupéré",
  "intitulé récupéré côté storage");
assert.strictEqual(titles.get("ses_corrompue"), "Titre récupéré",
  "un titre souhaité réduit à un marqueur nu ne défend rien");
assert.ok(!updatesOf("ses_corrompue").includes("?"),
  "le marqueur nu n'est jamais ré-imposé sur un auto-titre");

// --- 6. Un vrai titre voulu (ex. titre de ticket) reste défendu contre
// l'auto-titre : c'est l'intention de la garde, à préserver.
storage.set("title:ses_ticket", "#12 — corriger le login");
storage.set("mark:ses_ticket", { mode: "idle", base: "#12 — corriger le login" });
autoTitle("ses_ticket", "Auto titre envahissant");
await waitFor(() => updatesOf("ses_ticket").includes("#12 — corriger le login"),
  "titre voulu ré-imposé sur l'auto-titre");
assert.strictEqual(titles.get("ses_ticket"), "#12 — corriger le login",
  "le titre de ticket tient l'onglet");

// --- 7. L'outil `skill` est un méta-outil : pas de marqueur pour un skill
// ordinaire — et `fin-session` y pose « ✓ ». Ce test protège le constat
// 2026-12-14 : l'outil `skill` (chemin réel de session) n'émet AUCUN
// événement session.skill.activated, seul le hook d'outils le voit.
titles.set("ses_skill", "Sujet skill");
await runBefore("ses_skill", "skill", { id: "maj-knowledge" });
assert.strictEqual(titles.get("ses_skill"), "Sujet skill",
  "un skill ordinaire ne pousse pas « ▶ » (méta-outil)");
await runBefore("ses_skill", "skill", { id: "fin-session" });
assert.strictEqual(titles.get("ses_skill"), "✓ Sujet skill",
  "« ✓ » posé par l'outil skill, chemin réel de fin-session");

// --- 8. Interruption (utilisateur ou agent) : « ✕ », puis la reprise
// repart en « ▶ ».
titles.set("ses_stop", "Sujet stop");
emit("session.execution.started", { sessionID: "ses_stop" });
await waitFor(() => titles.get("ses_stop") === "▶ Sujet stop", "exécution lancée");
emit("session.execution.interrupted", { sessionID: "ses_stop", reason: "user" });
await waitFor(() => titles.get("ses_stop") === "✕ Sujet stop",
  "interruption : « ✕ » avec l'intitulé, jamais le marqueur seul");
emit("session.execution.started", { sessionID: "ses_stop" });
await waitFor(() => titles.get("ses_stop") === "▶ Sujet stop",
  "reprise : retour en « ▶ »");

// --- 9. Reprise par prompt après interruption : le préfixe part mais
// l'intitulé reste — c'est le même sujet qui reprend, pas un nouveau.
titles.set("ses_reprise", "Sujet reprise");
emit("session.execution.started", { sessionID: "ses_reprise" });
await waitFor(() => titles.get("ses_reprise") === "▶ Sujet reprise", "exécution lancée");
emit("session.execution.interrupted", { sessionID: "ses_reprise", reason: "user" });
await waitFor(() => titles.get("ses_reprise") === "✕ Sujet reprise", "interruption posée");
await runPrompt("ses_reprise", "on reprend");
assert.strictEqual(titles.get("ses_reprise"), "Sujet reprise",
  "reprise par prompt : préfixe retiré, intitulé gardé");

// --- 10. « ✓ » tient jusqu'au prochain sujet : une opération de clôture
// (vérification, contrôle) ne le retire pas. Ce test protège le constat
// 2026-12-14 : le ✓ posé par fin-session était écrasé en « ▶ » par la
// moindre commande de vérification qui suivait.
titles.set("ses_clos", "Sujet clos");
await runBefore("ses_clos", "skill", { id: "fin-session" });
assert.strictEqual(titles.get("ses_clos"), "✓ Sujet clos", "« ✓ » posé par fin-session");
emit("session.execution.started", { sessionID: "ses_clos" });
await sleep(50);
assert.strictEqual(titles.get("ses_clos"), "✓ Sujet clos",
  "après fin-session : une exécution de clôture ne retire pas « ✓ »");
await runBefore("ses_clos", "shell");
assert.strictEqual(titles.get("ses_clos"), "✓ Sujet clos",
  "après fin-session : un outil de clôture ne retire pas « ✓ »");
await runPrompt("ses_clos", "nouveau sujet");
assert.strictEqual(titles.get("ses_clos"), "Sujet clos",
  "seul un nouveau sujet retire le « ✓ »");

console.log("moteur de marqueurs : OK");
process.exit(0);
"""


@unittest.skipIf(shutil.which("node") is None, "node absent du PATH")
class TitleEngineTest(unittest.TestCase):
    """Le vrai plugin, branché sur un ctx factice, exercé avec node."""

    def test_marqueur_ne_mange_pas_le_titre(self):
        src = PLUGIN.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "plugin.mjs").write_text(src, encoding="utf-8")
            (root / "scenario.mjs").write_text(SCENARIO, encoding="utf-8")
            proc = subprocess.run(
                ["node", str(root / "scenario.mjs")],
                capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("moteur de marqueurs : OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
