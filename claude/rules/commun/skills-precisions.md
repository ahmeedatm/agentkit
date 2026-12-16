---
a-la-demande: Avant agentkit:reverse-engineer-anything ou agentkit:security-audit : CLI, modèle, budget
---
# Précisions sur deux skills

- `agentkit:reverse-engineer-anything` : par la CLI sans MCP par défaut (commande et `SDKROOT` dans le bloc « Local » de la skill) ; MCP `rea` (200+ outils) seulement pour une longue session d'appels enchaînés.
- `agentkit:security-audit` : chaque appel Task en `model: sonnet` ; sans budget donné, `budget: 20` agents ; profil `quick` sur un seul dossier tant qu'on ne l'a pas éprouvé.
