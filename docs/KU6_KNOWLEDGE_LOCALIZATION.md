# KU6-D — Localisation privée des connaissances

Contrat de présentation non normatif, exclusivement éditorial. Le module ESM `tools/knowledge_localization.mjs` complète KU6-A/B/C. Il ne traduit aucune connaissance et ne remplace ni diK ni les catalogues historiques des applications. Arketype reste une référence en lecture seule (C3).

## Contrat

- `localizationPlan(reader, uiLocale, knowledgeLocale = null)` : catalogue, choix de langue des connaissances et libellés des six options. Les codes UI `fr en es it fi de nl sv da no nn et af pt` sont les codes existants de Konstellation ; Light accepte uniquement les six premiers. Les huit autres exigent un choix explicite, jamais un repli implicite.
- `label(reader, uiLocale, key)` : libellé d'interface strict. Une clé inconnue déclenche une erreur, pas un repli silencieux.
- `statusLabel(reader, uiLocale, code)` : objet `{code,label,recognized}`. Le code original reste inchangé ; un état inconnu est signalé dans la langue de l'interface. Les libellés ne constituent pas une qualification sémantique.
- `languageLabel(reader, uiLocale, sourceLocale, verification)` : distinction entre `und`, langue non vérifiée et langue déclarée. `Intl.DisplayNames` ne traduit que le nom de la langue, avec code original si non reconnu. `no` est conservé, `nb` utilisé uniquement pour le formatage Intl.
- `formatCount(reader, uiLocale, count)` : affichage localisé des entiers non négatifs.
- `localizePresentation(view, uiLocale)` : couche de libellés pour une réponse KU6-C déjà contrôlée. Aucun texte lexical, définition, alias, URL ou preuve ne sera réécrit. La vue originale reste la source, associée à la couche de libellés par les identifiants stables, l'ordre des listes et le même contexte. Ne pas réutiliser cette couche après modification de session, d'identité, de page ou de langue ; régénérer à partir de la vue courante. Sur refus, aucun contenu ni identifiant de notion n'est retourné. Le serveur demeure l'autorité d'accès.

Le catalogue contient 107 messages dans 14 langues, dont les 13 sections, 3 onglets, commandes, statuts, champs lexicaux et avertissements. 74 codes sont explicitement reconnus. Les traductions sont des propositions éditoriales, non indépendamment révisées ; les tests contrôlent la complétude, pas la qualité linguistique native. Certains codes techniques de provenance ne sont pas des libellés UI et restent affichables en tant que codes. Aucune traduction d'un contenu d'autorité n'est générée. Le rendu navigateur et l'intégration aux catalogues des lecteurs sont réservés à KU6-E/KU7.

## Qualification

Le pack vérifie les empreintes KU5-F et KU6-A/B/C, les déclarations de langues des deux lecteurs, et le contrat Arketype. Les tests utilisent les véritables modules précédents sur fixtures puis des témoins réels via la passerelle KU5. Le rapport contient seulement des compteurs et états techniques, pas les textes des sources. Les ressources sont en lecture seule. Installation additive, annulation des nouveaux fichiers en cas d'échec si non modifiés. Aucun push, aucune publication, aucune admission sémantique, aucun changement de l'activation des lecteurs. Ariane indépendante.
