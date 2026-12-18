---
name: uqac-setup
description: "Installe et active les plugins dont l'agent UQAC a besoin (uqac-project-management, projects-hub, kanban-empowered, memory-wiki, sourcebook)."
version: 0.1.1
author: GuillemefrancAdmin
license: MIT
metadata:
  hermes:
    tags: [UQAC, setup, plugins]
    related_skills: [uqac-cadrage]
---

# Configuration de l'agent UQAC

Utilise ce skill au premier lancement, ou quand un plugin requis manque ou est désactivé.

## Plugins requis

Le **nom du plugin** est celui que montrent `plugins list` et `plugins enable`. Le **nom d'installation** est celui à donner à `plugins install` : il diffère pour Memory Wiki.

| Nom du plugin | Nom d'installation | Version minimale |
|---|---|---|
| `uqac-project-management` | `GuillemefrancAdmin/hermeUqacPlugin` (GitHub) | 1.2.1 |
| `projects-hub` | `projects-hub` (catalogue) | 1.1.1 |
| `kanban-empowered` | `kanban-empowered` (catalogue) | 0.5.0 |
| `memory-wiki` | `hermes-memory-wiki` (catalogue officiel) | 1.1.4 |
| `sourcebook` | `sourcebook` (catalogue) | 0.1.2 |

## Étapes

Toutes les commandes visent cet agent avec `-p uqac`. Si l'agent a été installé sous un autre nom, remplace `uqac` par ce nom.

1. **État actuel.** Lance `hermes -p uqac plugins list` et note, pour chaque plugin requis : absent, désactivé ou activé.
2. **Annonce le plan.** Montre à l'utilisateur la liste des commandes que tu vas lancer et attends son accord. N'installe rien sans accord.
3. **Installe les plugins absents**, un par commande :
   `hermes -p uqac plugins install <nom d'installation> --enable --yes-deps` — avec le **nom d'installation** du tableau (par exemple `hermes-memory-wiki`, pas `memory-wiki`).
   `--yes-deps` répond à la question sur les dépendances Python : ne l'ajoute que parce que l'utilisateur a accepté à l'étape 2.
4. **Active les plugins désactivés** : `hermes -p uqac plugins enable <nom du plugin>`.
5. **Vérifie** : relance `hermes -p uqac plugins list` ; les cinq doivent être activés, aux versions minimales ci-dessus.
6. **Rends compte** : ce qui a été installé, activé, et ce qui a échoué avec le message d'erreur exact. Si un plugin demande une permission (capacité) ou une clé, dis-le à l'utilisateur : il l'accorde dans Hermes Desktop, Hermes Market → Installed.

## À ne pas faire

- Ne jamais forcer une installation (`--force`) ni ignorer un avertissement de sécurité sans accord explicite.
- Ne jamais retirer ou désactiver un plugin qui n'est pas dans la liste ci-dessus.
