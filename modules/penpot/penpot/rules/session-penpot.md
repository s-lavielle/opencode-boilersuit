# Travail avec Penpot — module penpot/penpot

Le MCP `penpot/penpot` est le serveur distant officiel de l'instance Penpot
(lecture et écriture des maquettes). Il agit **toujours sur la page en
cours de focus dans l'onglet Penpot ouvert dans le navigateur de
l'utilisateur** : rien n'est exploitable tant que le plugin de la
maquette n'est pas connecté.

## Avant toute action sur une maquette

1. Vérifier que l'utilisateur a suivi la procédure :
   - MCP activé dans Penpot (Votre compte → Intégrations → MCP Server) ;
   - maquette ouverte dans le navigateur ;
   - **Fichier → MCP Server → Connecter** dans cette maquette.
2. En cas d'erreur indiquant qu'aucun plugin n'est connecté, le rappeler
   à l'utilisateur plutôt que de réessayer en boucle, et ne pas proposer
   d'alternative « hors navigateur ».

## Bonnes pratiques

- Commencer par de la lecture (inventaire, analyse) pour vérifier la
  connexion et comprendre la structure avant toute modification.
- Décrire les changements prévus avant de les appliquer, et privilégier
  des étapes petites et réversibles.
- Les écritures s'appliquent directement à la maquette ouverte : ne pas
  enchaîner suppressions ou réorganisations lourdes sans validation
  explicite de l'utilisateur.
- Si l'utilisateur change de page dans Penpot, le contexte MCP suit la
  page en focus : clarifier sur quelle page on travaille.
- L'onglet Penpot doit rester ouvert et actif ; si le navigateur le met
  en veille, la connexion tombe — demander à l'utilisateur de revenir sur
  l'onglet, puis relancer l'action.
