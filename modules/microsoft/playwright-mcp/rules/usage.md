# Choix de l'outil — module microsoft/playwright-mcp

- **Navigation web, tests d'interface, screenshots** → MCP `microsoft/playwright-mcp`
- **Vérification d'interface à rejouer** → tests Playwright (répétables) ;
  exploration interactive de l'écran → MCP `microsoft/playwright-mcp`. Les tests
  rejouables se construisent avec le skill `e2e-playwright` (harnais
  `tests.e2e` des settings du projet) : ils se rejouent ensuite sans agent,
  sur un poste ou en CI.

## Feedback visuel

Préférer le texte — tests, texte affiché (DOM), snapshots d'accessibilité,
console, réseau, changements de route. La capture d'écran seulement quand ce
sont les pixels qui comptent : mise en page, clipping, responsive,
graphiques/canvas, régressions visuelles, fidélité au design.

1. Preuves textuelles d'abord : plus légères et plus fiables à juger.
2. Captures cadrées sur l'élément ou le composant concerné ; la page entière
   seulement si nécessaire.
3. Question visuelle étroite (« le bouton est-il visible ? », « du contenu
   est-il coupé ? ») — pas « est-ce que ça a l'air bien ? ».
4. Au plus 2 tentatives de correction pilotées par capture, puis escalade.
5. Rapporter le chemin de la capture et ce qu'elle prouve.

Ne pas compresser les captures pour économiser des tokens : le jugement se
dégrade sur les détails justement importants (petit texte, espacements).
Cadrer plutôt que compresser. Un bug visuel récurrent se promeut en test de
régression visuelle.
