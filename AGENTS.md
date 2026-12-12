<!-- koa-c1-docs-20261207:begin -->
> **Actualisation opérationnelle — 7 décembre 2026 :** Adaptation privée des observations diK et des graphes natifs validés pour le lecteur Konstellation ; pas de nouveau canon.  
> **Point d’entrée actuel :** [Guide d’utilisation pour les humains et les IA](docs/ai/USAGE_C1.md) — commandes, interfaces, choix du périmètre, preuves et limites. Lire ce guide avant de suivre une procédure ancienne. Les états datés, anciens bilans et consignes de reprise ci-dessous restent des archives lorsqu’ils décrivent une situation antérieure ; les contrats, pins, verrous et preuves propriétaires restent applicables. Cette actualisation ne confère aucune qualification indépendante ni autorisation de publication.
<!-- koa-c1-docs-20261207:end -->

<!-- koa-multilingual-v6-20261129:begin -->
> **Référence de développement multilingue :** [Architecture multilingue du dépôt](docs/MULTILINGUE_ARCHITECTURE.md). Elle décrit le fonctionnement cible achevé et prévaut sur les anciennes orientations linguistiques. Les [adaptations et vérifications du code](docs/CODE_A_METTRE_A_JOUR_MULTILINGUE.md) sont suivies séparément. Les états de version, preuves historiques, verrous et contrats d’exécution propriétaires restent inchangés.
<!-- koa-multilingual-v6-20261129:end -->

# Integration Pack — responsabilités et règles de sécurité

<!-- kOA-multilingual-resume-20261128:begin -->
## Reprise production multilingue — lire en premier (28 novembre 2026)

Lire le [guide de reprise daté](docs/ai/REPRISE_PRODUCTION_MULTILINGUE_2026-11-28.md) **avant toute intervention sur les langues ou les articles** : parcours natifs, registres et orchestrateur Spek, preuves privées Agriculture FR/EN, écarts restants. Les états précédents sont historiques; les contrats propriétaires prévalent. Réutiliser avant de développer; vérifier la lacune réelle. Aucune admission, activation ou publication automatique.
<!-- kOA-multilingual-resume-20261128:end -->


- Cible de lecture : Framework v11 **11.0.0-draft.4** verrouillé avec SHA-256. Ne jamais affaiblir `verify_framework` ni accepter un checkout inattendu.
- `tools/v11_integration.py` produit uniquement des projections dérivées; les termes restent dans `presentation`, jamais dans KQ/KP/KA/KS.
- `tools/v11_handoff.py` vérifie des échanges **en lecture seule** ; il ne doit jamais lancer `import-dik-catalog`, `select-v11-catalog`, des migrations ou des routes HTTP d'autorité.
- diK alpha.7 gère les dictionnaires ; l'Authoring Kit reste responsable du canon, de l'enregistrement et de la sélection du catalogue. Le Kit `4.0.0-draft.3` est la version testée historiquement ; le candidat lot 1 `4.0.0-draft.4` est déclaré aligné au pin Framework draft.4 (qualification croisée non fournie dans ce snapshot). Konstellation est le navigateur, Manager le registre d'instances.
- Un reçu `dik-job.json` est un contrôle d'intégrité ; même un SHA-256 correct n'est pas une signature Wikidata ni une approbation sémantique.
- Ne pas réinstaller l'overlay Kompiler historique sur une Konstellation déjà intégrée ; conserver le refus `DO_NOT_REINSTALL_EXISTING_INTEGRATION`.
- Avant toute release : tests Node et Python avec et sans le checkout Framework épinglé, manifest SHA-256 exact, ZIP vérifié après extraction.
- Toute modification de contrat normatif nécessite validation, nouvelle version et décision humaine ; ne jamais inventer un `exactMatch` par lexique.

<!-- koa-knowledge-update-ku9-20261211:begin -->
> **KU9 private qualification — 2026-12-11:** Private KU1–KU9 consultation, exact contextual identity, search, gateway and reader handoff. [Read the dated qualification record](docs/KU9_PRIVATE_KNOWLEDGE_CHAIN_2026-12-11.md). Reuse qualified generations; do not rebuild or publish automatically. Owner contracts and existing normative instructions retain precedence.
<!-- koa-knowledge-update-ku9-20261211:end -->
