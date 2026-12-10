# KU5-B — Knowledge Composer privé

Interface additive de Kristal Integration Pack, non normative. Elle ne remplace ni le lecteur v11 ni le résolveur diK. Pas de modification des verrous Framework, du canon, des catalogues ou des lecteurs. La constitution et les contrats propriétaires prévalent.

## Contrat

Le consommateur doit autoriser l'accès au lecteur privé, résoudre la notion dans le contexte actif, et fournir le dataset, le namespace, l'empreinte du graphe et l'identifiant KQ. Le compositeur vérifie ensuite l'appartenance au pack Light exact ou au graphe Kon exact. KU5-C reste responsable du raccordement au contexte vivant et des contrôles d'accès applicatifs; ce module n'est pas une frontière d'autorisation, un serveur HTTP, ni une API publique. Aucun endpoint par Q seul. Les propriétés KP, documents, recherche KU3 et navigation ne sont pas encore raccordés.

```python
from knowledge_composer import KnowledgeComposer
# Import depuis tools/ de l'Integration Pack. Chemin et empreinte du registre
# explicitement fournis par le rapport KU5-B après qualification locale.
with KnowledgeComposer(registry_path, registry_sha256, 'light') as composer:
    data = composer.compose(dataset, namespace_id, graph_sha256, local_id, 'fr', limit=10)
```

Un livre par lecteur/session/thread; maintenir ouvert pour les consultations successives (diK rehash ses bases à l'ouverture). Les cartes sont des copies privées; la session conserve un cache borné de projections vérifiées. Ne pas modifier les fichiers d'une génération active; rouvrir après changement. Les empreintes attestent la cohérence locale, pas l'authenticité indépendante ni une barrière contre un processus malveillant.

Sections distinctes :

- `native`: définitions explicitement déclarées dans KU2, langue demandée et autres langues (dont `und`); absence de projection ne signifie pas absence de connaissance. Ni certification indépendante ni texte inventé.
- `mapping`: correspondance exacte issue du map KU1; Light accepté, Kon candidat. L'identité locale ne change jamais. `LOCAL_ONLY` reste consultable; un KQ inconnu est refusé.
- `external`: observations KU1, descriptions/alias avec langue demandée et effective. Repli anglais indépendant par champ, jamais enregistré comme langue demandée. Aucun remplacement du libellé natif.
- `encyclopedic`: observation KU4-B et métadonnées locales telles quelles, y compris UNLOCATED. Pas de contenu d'article, pas d'équivalence de révision entre index, pas de génération de lien par titre.
- `lexical`: résultat de `dik.ku5_lexical.LexicalBook`, avec KU4-C et page Kaikki KU4-D3/KU4-D2. Aucun sens promu, conflits réservés à la revue. Langue de glose Kaikki non vérifiée, pas de traduction implicite. Utiliser `next_offset`, mêmes identité/locale/filtre `review` pour la pagination.

Aucune définition composite générée. Les droits de redistribution ne sont pas qualifiés. Ne pas publier ces cartes ni les ajouter aux synonymes acceptés. Aucune intégration Skope/Médiathèque directe à ce stade.

## Qualification

Le pack d'installation fixe les quatre rapports antérieurs, leurs empreintes et les sources de membership. Il retrouve le catalogue Light et la configuration Kon uniquement par SHA-256 exact dans les répertoires connus (pas de sélection du dernier build). Vérifie tous les maps KU1/KU2, membership de 97 jeux, shards KU1/KU4-B, périmètre diK, quatre bases SQLite et shards KU4-C via LexicalBook; vérifie les comptes attendus et compose quelques exemples réels par lecteur. Pas de traitement massif des 74 945 cartes ni de réextraction. Le module diK exact de KU5-A est chargé depuis son code vérifié. Le test d'intégration emploie ce vrai module sur des bases simulées, pas les données physiques. La vérification locale reste requise. Aucun registre actif global n'est changé. Ce pack ne constitue pas une release officielle du dépôt.
