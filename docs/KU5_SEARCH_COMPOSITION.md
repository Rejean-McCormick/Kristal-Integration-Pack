# KU5-D — Recherche et composition privées

Extension additive de Kristal Integration Pack. Une session, un lecteur, un thread. Les ACL restent sous la responsabilité de l'application ; les scopes sont fournis par l'appelant après autorisation. Aucune mutation canonique ni publication. Ariane indépendante.

Le fichier SQLite KU3 est identifié par taille et SHA256 dans la génération exacte. Lecture seule, sans WAL/journal actif. Le registre KU5-B et les modules KU5-B/C sont fixés par empreinte. Aucune nouvelle indexation. Le code source KU3 n'était pas disponible dans les archives d'auteur : l'adaptateur reconnaît des contrats SQL explicites et exige la concordance des effectifs, langues, identités, couverture textuelle et cardinalité de jointure. Si les contrats ne concordent pas, aucune installation ; le rapport contient le schéma réel. Aucun rapprochement sur libellé ou KQ seul. La qualification physique est obligatoire.

```python
from knowledge_composer import KnowledgeComposer
from identity_resolver import IdentityResolver
from knowledge_search_composer import SearchComposer
# registry, registry_hash, database, expected = valeurs de la génération vérifiée
# allowed_graphs, allowed_documents = scopes autorisés par l'application
with KnowledgeComposer(registry, registry_hash, 'light') as book:
    resolver = IdentityResolver(book, authorized_datasets=allowed_graphs)
    with SearchComposer(resolver, database, expected,
                        authorized_document_datasets=allowed_documents) as search:
        page = search.search('photosynthèse', 'fr', limit=20)
        # Au clic seulement, pour un résultat de type notion :
        hit = next(h for h in page['hits'] if h['kind'] == 'notion')
        detail = search.enrich(hit['identity'], 'fr', limit=10, link_limit=25)
```

`kind=all|notion|document`, pagination limit 1..50 et offset 0..10000. Recherche FTS de mots littéraux en conjonction, pas de syntaxe FTS brute. Langue demandée et `und` explicitement distinctes ; aucun repli implicite. Déduplication par dataset/type/identifiant, priorité langue demandée puis BM25. KQ exact : recherche dans les occurrences, y compris celles sans texte. Les extraits indexés ne sont pas des définitions ; rendre comme texte brut. Aucun score de similarité sémantique. Aucun classement par Q ni fusion des identités. Documents : scope distinct par défaut vide, référence de résultat uniquement, pas de lecture du fichier ni composition de notion. Les passages inter-Kristals sont ceux de KU5-C, candidats ou acceptés selon la source, sans navigation automatique. Aucun lien entre lecteurs. Les modes Kristals/Sources, recherche intégrale des gloses et indexation des nouvelles ressources sont reportés ; ce lot enrichit à la demande les résultats KU3 existants, pas leur corpus FTS.

Le rapport de qualification ne contient pas les textes des résultats. Le registre doit être activé explicitement. Recréer la session si les générations changent ; ne pas modifier les fichiers en cours d'utilisation. Droits de redistribution non qualifiés. Aucun endpoint HTTP ni modification des lecteurs dans ce lot.
