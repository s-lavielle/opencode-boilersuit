---
name: relecture-document
description: Conduit le cycle de relecture des documents Markdown produits par l'agent — instructions d'annotation données à l'utilisateur, traitement des remarques balisées <mark>(? … )</mark> au meilleur endroit du document (pas forcément à l'endroit de la balise), note de revue à côté du document avec citation exacte des remarques puis prise en charge, archivage systématique des versions (aucune étape ne disparaît), mention de l'itération dans l'en-tête du document. Le cycle se poursuit jusqu'à interruption de l'utilisateur. À utiliser quand l'agent produit un document Markdown destiné à être relu, ou quand l'utilisateur annote un document et demande le traitement de ses retours.
---

# Relecture d'un document : annotation, traitement, revue

Conduite du cycle de relecture d'un document Markdown : l'utilisateur annote,
l'agent traite et documente, et ainsi de suite tant que l'utilisateur ne
l'interrompt pas.

## Forme des annotations

L'utilisateur annote directement le document :

- la remarque est balisée `<mark>` ; elle peut **englober une partie du texte**
  du document — elle concerne alors particulièrement cette partie ;
- le commentaire lui-même est encadré `( ? … )` ;
- la balise est posée **là où le relecteur l'a posée en lisant** : ce n'est
  **pas** un ordre d'application à cet endroit. Lire le document en entier et
  incorporer la remarque **là où c'est le plus adéquat**.

Exemples :

```markdown
texte existant <mark>(? remarque ciblée sur ce passage )</mark> suite du texte

<mark>(? remarque générale sur tout le document )</mark>
```

## Produire un document à relire

Quand un document Markdown est livré pour relecture, **donner à
l'utilisateur une instruction claire** pour annoter et faire traiter ses
annotations — répéter ce bloc à chaque livraison :

> **Pour annoter ce document :**
> 1. Ouvre `« chemin/du/document ».md`.
> 2. Pose tes remarques avec `<mark>(? ta remarque )</mark>` — seule pour une
>    remarque générale, englobant le passage visé pour une remarque ciblée.
> 3. Signale-moi quand c'est fait : je traite les remarques au meilleur endroit,
>    je les retire du document, j'archive ta version annotée, je produis la note
>    de revue `« nom ».revue-« n ».md` et j'incrémente l'itération dans
>    l'en-tête.
>
> Le cycle se poursuit jusqu'à ce que tu l'interrompes.

## Déroulé du traitement d'une relecture n

1. **Archiver avant tout** — figer la version annotée en place (voir
   « Versionnement ») : aucune étape ne disparaît, jamais.
2. **Recenser les remarques** — repérer toutes les balises (`<mark>`, `( ?`),
   y compris celles qui englobent du texte ; compter et vérifier qu'aucune
   n'est oubliée.
3. **Traiter chaque remarque** — la comprendre dans le contexte global du
   document, l'incorporer là où c'est le plus adéquat, et décider honnêtement :
   prise en charge, renvoi à un autre ticket, ou maintien en point ouvert.
4. **Retirer les remarques** — aucune balise ne doit subsister dans le document
   traité (vérifier par recherche).
5. **Mettre à jour l'en-tête** du document (itération n, voir ci-dessous).
6. **Produire la note de revue** `« nom-du-document ».revue-« n ».md`, à côté du
   document (même répertoire).
7. **Rapporter** à l'utilisateur : les points structurants, ce qui reste ouvert,
   les références citées (tickets…), puis redonner les instructions
   d'annotation — le cycle reprend.

## Note de revue — `« nom-du-document ».revue-« n ».md`

Placée **à côté du document**, c'est-à-dire **dans son répertoire** : elle
fait partie de la famille du document, même si la date du jour dirigerait un
dépôt neuf ailleurs (règle des fichiers d'échange, « famille de fichiers »).
Elle indique comment chaque remarque a été prise en compte dans le document
modifié :

- **en-tête** : document relu (nom de l'archive), itération de relecture, date ;
- **synthèse** courte en tête ;
- **une entrée par remarque** :
  1. la **citation exacte** du libellé de la remarque, sous forme de citation
     Markdown (`>`) — corriger les fautes d'orthographe si nécessaire, sinon
     fidélité au texte ;
  2. **juste en dessous**, la prise en charge : ce qui a été fait et où ;
- en fin de note, les références citées (tickets, pages wiki…).

```markdown
### R3 — § 5, point traité

> libellé exact de la remarque du relecteur,
> repris en citation.

**Prise en charge** : ce qui en a été fait, et à quel endroit du document.
```

## Versionnement — aucune étape ne doit disparaître

Quand les commentaires sont pris en charge et qu'une nouvelle version est
produite, **l'ancienne est conservée** dans le répertoire du document :

- `« nom-du-document »-v« n ».md` — instantané de la version n ;
- la version **annotée par le relecteur** est une étape à part entière : elle
  est archivée **telle quelle**, annotations comprises ;
- **jamais d'écrasement** d'une archive : si l'emplacement `-v« n »` existe
  déjà, le second état de la version prend un suffixe explicite
  (`« nom »-v« n »-annotee.md`) ;
- numérotation : `v« n »` = version ayant incorporé **n** traitements de
  relecture (`v0` = première version soumise à relecture).

## En-tête du document

Le document relu porte, dans ses données d'information (bloc d'en-tête), la
mention de la relecture et de son itération :

```markdown
> **Relecture** : document en cours de relecture — **itération n** (retours
> pris en charge le … ; détail dans `« nom ».revue-« n ».md`).
```

## Pièges connus

- **Traiter avant d'archiver** : la version annotée est la trace du relecteur —
  elle s'archive avant le premier fichier modifié, pas après.
- **Appliquer la remarque à l'emplacement de la balise** : la position de la
  balise reflète le moment de la lecture, pas le point d'application.
- **Déposer dans le mauvais sous-répertoire daté** : la date du jour
  s'évalue **à chaque dépôt** ; ne pas se calquer sur un sous-répertoire
  déjà présent. Seule la famille d'un document reste groupée dans son
  répertoire d'origine.
- **Laisser une balise** dans le document traité : vérifier par recherche.
- **Combler un point ouvert** par une hypothèse muette : un point non tranché
  reste listé comme ouvert, ou est renvoyé explicitement au ticket concerné.
- **Interrompre le cycle soi-même** : seul l'utilisateur y met fin.
