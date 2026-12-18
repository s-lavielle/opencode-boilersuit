#!/usr/bin/env python3
"""Smoke test du plugin TypeScript `profiles` (fonctions pures).

Les plugins `plugins/` ne sont pas couverts par la suite (pas de harnais
TS dans le dépôt) : leur logique pure est validée par extraction de la
source et exécution avec `node` (technique documentée dans
`agent/knowledge/project/architecture-outillage.md`), puis par une
vérification en session réelle. Un correctif non testé ici passerait
inaperçu.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_profiles_plugin.py
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "profiles" / "index.ts"

# Annotations de types employées par les fonctions pures du plugin —
# retirées pour `node` (qui ne parle pas TypeScript).
TS_ANNOTATIONS = (
    (re.compile(r"(\w)\?:"), r"\1:"),  # paramètre optionnel TS (`x?: T`)
    (re.compile(r":\s*Record<[^>]+>"), ""),
    (re.compile(r":\s*string\s*\|\s*null"), ""),
    (re.compile(r":\s*object(\[\])?"), ""),
    (re.compile(r":\s*string(\[\])?"), ""),
    (re.compile(r":\s*(DataFile|ProfileData|ClosureItem|SkillInject)\b"), ""),
)


def extract_function(src: str, name: str) -> str:
    """La source d'une fonction `function name(...)` accolades comprises."""
    m = re.search(rf"^\s*function {name}\(", src, re.M)
    if not m:
        raise AssertionError(f"fonction absente du plugin : {name}")
    start = m.start()
    i = src.index("{", start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return strip_types(src[start : j + 1])
    raise AssertionError(f"fonction non close : {name}")


def strip_types(src: str) -> str:
    for pattern, repl in TS_ANNOTATIONS:
        src = pattern.sub(repl, src)
    return src


SCENARIO = r"""
const assert = require("assert");
const ENTRY_PREFIX = "profil-";

// --- entryKey : clé d'entrée conforme au pattern exigé par l'API
// (^[a-z0-9][a-z0-9._-]*$, HTTP 400 sinon). Ce test protège de l'incident
// STGS 2026-12-18 : les identifiants modules auteur/bibliotheque
// (boilersuit/host-runner) produisaient une clé avec `/`, refusée en 400
// par la route des entrées d'instructions.
const KEY_PATTERN = /^[a-z0-9][a-z0-9._-]*$/;
assert.strictEqual(entryKey("rule", "commits"), "profil-rule-commits", "nom conforme : lisible, inchangé");
assert.strictEqual(entryKey("module", "github"), "profil-module-github", "nom court : inchangé");
const slashed = entryKey("module", "boilersuit/host-runner");
assert.strictEqual(slashed, entryKey("module", "boilersuit/host-runner"), "stable : même nom = même clé");
assert(KEY_PATTERN.test(slashed), "clé normalisée conforme : " + slashed);
assert(!slashed.includes("/"), "plus de slash dans la clé");
assert.notStrictEqual(slashed, entryKey("module", "boilersuit-host-runner"), "pas de collision : noms distincts, clés distinctes");
assert.notStrictEqual(entryKey("rule", "Commits"), entryKey("rule", "commits"), "pas de collision sur la casse non plus");
assert(KEY_PATTERN.test(entryKey("module", "zereight/mcp-gitlab")), "autre identifiant auteur/bibliotheque");
assert(KEY_PATTERN.test(entryKey("rule", "Cloture-Session")), "majuscules normalisées");
assert(KEY_PATTERN.test(entryKey("module", "boilersuit/host-runner")), "identifiant du module en cause dans l'incident");

// --- stripServerInstructions : masquage des serveurs hors profil.
const text = `<mcp_instructions>\n<server name="github/github-mcp-server">\nGUIDE GITHUB\n</server>\n<server name="zedong-peng/imap-draft-mcp">\nGUIDE MAIL\n</server>\n</mcp_instructions>\n`;
const masked = stripServerInstructions(text, ["github/github-mcp-server"]);
assert(!masked.includes("GUIDE GITHUB"), "section masquée retirée");
assert(masked.includes("GUIDE MAIL"), "autre serveur conservé");
assert(masked.includes("<mcp_instructions>"), "bloc conservé tant qu'un serveur reste");
const allMasked = stripServerInstructions(text, ["github/github-mcp-server", "zedong-peng/imap-draft-mcp"]);
assert(!allMasked.includes("<mcp_instructions>"), "bloc vide retiré quand plus aucun serveur");
assert.strictEqual(stripServerInstructions(text, []), text, "rien masqué = inchangé");

// --- replaceServerInstructions : guide condensé, hors profil aussi.
const replaced = replaceServerInstructions(text, { "github/github-mcp-server": "COURT" });
assert(replaced.includes("<server name=\"github/github-mcp-server\">\nCOURT\n</server>"), "guide remplacé");
assert(replaced.includes("GUIDE MAIL"), "serveur sans guide conservé");
assert(!replaced.includes("GUIDE GITHUB"), "guide long parti");
const both = replaceServerInstructions(masked, { "github/github-mcp-server": "COURT" });
assert(!both.includes("COURT"), "un serveur masqué n'est pas remplacé mais retiré");
assert(both.includes("GUIDE MAIL"), "le reste survit au deux passes");

// --- guide vide (convention guide-mcp.md frontmatter seul) : la
// présentation du serveur est supprimée — jamais de règles dans une
// définition.
const dropped = replaceServerInstructions(text, { "github/github-mcp-server": "" });
assert(!dropped.includes("GUIDE GITHUB"), "guide vide = présentation supprimée");
assert(dropped.includes("GUIDE MAIL"), "autre serveur conservé");
const droppedAll = replaceServerInstructions(text, { "github/github-mcp-server": "", "zedong-peng/imap-draft-mcp": "" });
assert(!droppedAll.includes("<mcp_instructions>"), "bloc entier retiré quand tout est supprimé");
assert.strictEqual(droppedAll.trim(), "", "plus rien ne reste");

// --- stripToolBlocks : blocs du catalogue Code Mode.
const catalog = [
  "- github/github-mcp-server (91 tools, 2 shown):",
  "  - tools[\"github/github-mcp-server\"].a({",
  "  }): Promise<unknown>",
  "- zedong-peng/imap-draft-mcp (3 tools, 2 shown):",
  "  - tools[\"zedong-peng/imap-draft-mcp\"].a({",
  "  }): Promise<unknown>",
  "",
  "suite du prompt",
].join("\n");
const stripped = stripToolBlocks(catalog, ["github/github-mcp-server"]);
assert(!stripped.includes("tools[\"github/github-mcp-server\"].a"), "bloc d'outils masqué retiré");
assert(stripped.includes("tools[\"zedong-peng/imap-draft-mcp\"].a"), "bloc d'outils conservé");
assert(stripped.includes("- zedong-peng/imap-draft-mcp (3 tools"), "en-tête conservé");
assert(stripped.includes("suite du prompt"), "fin de prompt conservée");

// --- sessionRules : permissions de session des serveurs hors profil.
const rules = sessionRules(
  { servers: { "github/github-mcp-server": "github/github-mcp-server", "zedong-peng/imap-draft-mcp": "zedong-peng/imap-draft-mcp" } },
  { closure: [{ kind: "module", name: "github/github-mcp-server" }] },
);
assert.deepStrictEqual(
  rules.map((r) => r.action + ":" + r.resource).sort(),
  [
    "opencode_list_mcp_resources:zedong-peng/imap-draft-mcp",
    "opencode_read_mcp_resource:zedong-peng/imap-draft-mcp:*",
    "zedong-peng/imap-draft-mcp_*:*",
  ],
  "hors profil : outils et resources refusés, rien pour le module du profil",
);
const rulesTout = sessionRules({ servers: { "github/github-mcp-server": "github/github-mcp-server" } }, undefined);
assert.deepStrictEqual(
  rulesTout.map((r) => r.effect),
  ["deny", "deny", "deny"],
  "sans profil : tout serveur de module est refusé",
);

// --- hide_tools : outils de confort masqués par le profil.
const rulesConfort = sessionRules(
  { servers: {} },
  { closure: [], hide_tools: ["generate_image", "opencode_worktree_*"] },
);
assert.deepStrictEqual(
  rulesConfort.map((r) => r.action + ":" + r.resource),
  ["generate_image:*", "opencode_worktree_*:*"],
  "hide_tools : les motifs sont refusés (donc cachés) dans la session",
);

// --- skillInject : chargement paresseux des skills. Ce test protège
// du bloat de contexte constaté en session (ses_dc98b3383ffeKrbM9ieSC16W18) :
// le corps des skills était injecté en entier et relu à chaque appel
// LLM alors que l'outil `skill` le charge à l'invocation.
const lazy = skillInject("INSTANCE", "DATA");
assert.strictEqual(lazy.text, null, "skill installé : corps jamais injecté");
assert.strictEqual(lazy.lazy, true, "skill installé : marqué différé");
const repli = skillInject(null, "DATA");
assert.strictEqual(repli.text, "DATA", "skill non installé : repli sur le corps");
assert.strictEqual(repli.lazy, false, "repli : pas marqué différé");
const absent = skillInject(null, null);
assert.strictEqual(absent.text, null, "ni installé ni en charge : rien à injecter");
assert.strictEqual(absent.lazy, false, "absent : pas différé (à signaler)");

// --- defaultProfile : premier socle disponible (ordre du catalogue).
const data = {
  profiles: {
    alpha: { default: true, available: false },
    minimal: { default: true, available: true },
    dev: { default: false, available: true },
  },
  servers: {},
};
assert.strictEqual(defaultProfile(data), "minimal", "socle disponible");
assert.strictEqual(defaultProfile({ profiles: { a: { default: false, available: true } } }), null, "sans socle");
assert.strictEqual(defaultProfile({ profiles: {} }), null, "sans profil");

// --- maskFor : serveurs des modules absents de la fermeture.
const data2 = {
  servers: { "github/github-mcp-server": "github/github-mcp-server", "zedong-peng/imap-draft-mcp": "zedong-peng/imap-draft-mcp", "boilersuit/project-runner": "boilersuit/project-runner" },
};
const mask = maskFor(data2, { closure: [{ kind: "module", name: "boilersuit/project-runner" }] });
assert.deepStrictEqual(mask.sort(), ["github/github-mcp-server", "zedong-peng/imap-draft-mcp"], "modules hors profil masqués");
assert.deepStrictEqual(maskFor(data2, { closure: [] }).sort(), ["boilersuit/project-runner", "github/github-mcp-server", "zedong-peng/imap-draft-mcp"], "profil sans module = tout masqué");

console.log("smoke plugin profiles : OK");
"""


@unittest.skipIf(shutil.which("node") is None, "node absent du PATH")
class ProfilesPluginSmokeTest(unittest.TestCase):
    """Les fonctions pures du plugin, exercées avec node."""

    def test_fonctions_pures(self):
        src = PLUGIN.read_text()
        functions = "\n\n".join(
            extract_function(src, name)
            for name in (
                "entryKey",
                "stripToolBlocks",
                "stripServerInstructions",
                "replaceServerInstructions",
                "defaultProfile",
                "skillInject",
                "sessionRules",
                "maskFor",
            )
        )
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "smoke.js"
            script.write_text(functions + "\n\n" + SCENARIO, encoding="utf-8")
            proc = subprocess.run(
                ["node", str(script)], capture_output=True, text=True, timeout=30
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("smoke plugin profiles : OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
