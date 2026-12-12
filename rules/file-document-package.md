---
description: "File Document Package : tout document est généré comme package documentaire"
bundle: true
---

Tout document utilisant la convention File Document Package la doit être généré sous la forme d'un package documentaire.

Chaque package est constitué d'un répertoire portant le nom complet du document, extension comprise (exemple "mon-document.md"). 
Ce répertoire contient obligatoirement le fichier Markdown principal, portant exactement le même nom, ainsi que toutes les ressources annexes associées (images, pièces jointes, données structurées, métadonnées, versions du document etc.).
Aucune ressource appartenant au document ne doit être stockée à l'extérieur de son répertoire.

Exemple :

mon-document.md/
├── mon-document.md
├── assets/
│   ├── image-1.png
│   └── schema.svg
├── attachments/
│   └── reference.pdf
└── metadata.json
