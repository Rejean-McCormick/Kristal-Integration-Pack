# KU5-C — Identity Resolver privé

Contrat additif non normatif. Le Framework Kristal, les responsabilités diK et la constitution priment. Ce module ne remplace pas la résolution canonique ni les contrôles d'accès des applications. Aucune publication, aucune admission ni équivalence nouvelle.

## Utilisation

```python
from knowledge_composer import KnowledgeComposer
from identity_resolver import IdentityResolver

# Le lecteur doit avoir autorisé le principal et chaque dataset avant cet appel.
with KnowledgeComposer(registry_path, registry_sha256, 'light') as book:
    resolver = IdentityResolver(book, authorized_datasets=authorized_ids)
    identity = resolver.resolve(dataset, namespace_id, graph_sha256, local_id)
    links = resolver.links(dataset, namespace_id, graph_sha256, local_id, limit=25)
    card = resolver.compose(dataset, namespace_id, graph_sha256, local_id, 'fr')
```

Contexte obligatoire: lecteur (session), dataset, namespace, SHA-256 de graphe, KQ. La résolution ne devine jamais le contexte. Un KQ absent est refusé, un KQ sans Q est LOCAL_ONLY. Aucune recherche Q seule, aucun rapprochement par libellé, aucun lien inter-lecteurs. Les références sont exclusivement les maps KU1 déjà validés par le compositeur KU5-B. Une référence partagée n'est pas une identité commune.

`links` ne renvoie que les autres datasets autorisés de la même session. SHARED_ACCEPTED_REFERENCE (Light) ou SHARED_CANDIDATE_REFERENCE (Kon) indiquent seulement des références externes concordantes. AMBIGUOUS_SHARED_REFERENCE indique plusieurs occurrences du Q dans le dataset source ou destination. Toutes les destinations sont conservées, aucune sélection automatique, même si namespace et KQ coïncident. Les groupes sont évalués avant pagination. La qualification de la correspondance KU1 est préservée, aucun lien n'est une autorisation de navigation. Un consommateur doit revérifier les droits avant d'ouvrir une destination. `next_offset` est à utiliser dans la même session. Pas de diffusion publique ni de réutilisation des candidats comme équivalences.

L'index inverse est en mémoire, borné au périmètre autorisé, et utilise le contrat interne `_dataset` de KU5-B épinglé. Ce choix évite un second stockage de connaissances ou une nouvelle autorité. Un seul thread/session; génération et sources doivent rester stables pendant la session. Rouvrir si le contexte autorisé ou la génération change. Les empreintes vérifient la cohérence locale, pas l'authenticité indépendante. Le module n'est pas un dispositif de sécurité contre un processus local malveillant.

Installation additive : trois fichiers, aucun remplacement divergent. Le rapport KU5-B du 9 décembre 2026 fixe le code, les tests et le registre; les contrôles locaux vérifient les deux lecteurs et les comptes de membership, puis échantillonnent les résolutions et les liens. Les tests synthétiques couvrent également des cas de références multiples. Aucun accès Skope, Médiathèque, KU3 ou UI à ce stade. Les tests et la qualification locale ne certifient pas les ACL des lecteurs, le canon, ni les droits de redistribution. Aucun index permanent et aucun registre actif global modifié.
