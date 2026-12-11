# KU6-B — Modèle adaptatif de consultation privée

## Frontière

C1 / Integration Pack : adaptation de lecture, sans autorité sémantique, sans changement Arketype (C3), Framework, lecteurs, sources ou publication. Réutilise KU6-A et les générations KU5-E/F déjà qualifiées, sans acquisition, extraction ou réindexation. Le contrat Arketype 1.6.0 reste une référence indicative de structure. KU5 ne livre pas de classification métier qualifiée par notion : aucune déduction de personne, organisation, théorie ou processus par le libellé, les Q candidats ou la présence de textes. `nature.state=NOT_ATTESTED_BY_KU5`; `classification=null`. Un profil fourni au plan KU6-A reste `CALLER_DECLARED_NOT_QUALIFIED`. Le titre relève des libellés existants du lecteur ou du KQ exact, jamais d'une description choisie comme titre. Les capacités de navigation historiques (profiler/planner) restent déléguées au lecteur.

## Contrat

`tools/knowledge_presentation_model.mjs` est un module ES pur, importable par Node ou navigateur privé, sans DOM, stockage, réseau ni accès aux sources. Il importe `consultationPlan` du module KU6-A existant. Il ne modifie pas les réponses, et ne décide pas des autorisations. Exemple d'utilisation (adaptateur à réaliser en KU6-E) :

```js
const model = presentationModel(input, {
  knowledge: { state: 'READY', result: card },
  resolve: { state: 'READY', result: resolution },
  bridges: { state: 'READY', result: bridgePage }
});
```

`input` est exactement l'entrée KU6-A (capacité de session authentique, identité locale complète, langue UI, langue des connaissances, contrat structurel épinglé, référence de profil optionnelle). Les `result` sont les résultats KU5 de la session courante autorisée, non des valeurs fournies par un utilisateur. Un frame omis signifie non chargé. `ACCESS_DENIED`, `UNAVAILABLE`, `FAILED` sont des états de chargement fournis par l'adaptateur, sans `result`. Ne pas déduire l'état HTTP d'un texte d'erreur. En cas de refus d'accès, toutes les données chargées de la vue sont écartées. En cas d'erreur d'un autre type, ne pas présenter celle-ci comme une absence de connaissance. Tout changement de session, droits, génération, identité ou langue doit invalider les frames dans l'adaptateur; rejeter les réponses obsolètes avant de les passer au modèle (notamment les erreurs, qui ne portent pas elles-mêmes une identité). Le modèle vérifie le contexte, les empreintes de registre, le périmètre, la langue, les flags et la cohérence des correspondances des résultats disponibles. Les empreintes sont celles déjà contrôlées par la passerelle; ce n'est pas un nouvel outil d'authentification cryptographique de réponses.

Le retour contient les 13 `sections` et 3 `tabs` de KU6-A, leurs états effectifs et leur ordre d'affichage. `responses` est une copie isolée des résultats d'origine, une fois par opération. `section.source={response,field}` est un pointeur logique interne, jamais un chemin de fichier ou une URL. Les sections lexicales utilisent la page déjà incluse dans `knowledge`; ne pas la redemander inutilement. Leur pagination détaillée et l'affichage des preuves seront traités en KU6-C. Les recherches associées et les documents restent à la demande; aucun résultat n'est déduit de la seule capacité disponible. `generation_provenance` reste à charger via `health`. En absence d'accès ou de résultats, conserver les slots sans inventer de contenu. Ce modèle ne fait pas de requêtes.

## Variantes d'ordre de consultation

- `NATIVE_REQUESTED_FIRST` : définitions natives en langue demandée en premier.
- `NATIVE_OTHER_LOCALE_AVAILABLE` : définition native dans une autre langue, ou `und`, conservée telle quelle; une description externe exacte peut précéder cette section, séparément.
- `EXTERNAL_OBSERVATIONS_FIRST` : correspondance externe retenue, sans définition native projetée; aucune assimilation des descriptions, sens ou gloses à une définition métier.
- `LOCAL_CONTEXT_FIRST` : sans correspondance retenue ni définition projetée, priorité au contexte local et à la navigation existante; la notion existe.
- `AWAITING_KNOWLEDGE`, `KNOWLEDGE_LOCALE_REQUIRED`, `KNOWLEDGE_UNAVAILABLE`, `ACCESS_DENIED` : distinguent les états d'accès et de chargement. Le chargement est paresseux; ces états ne sont pas des classes de notions.

Ordre de consultation : les sections Comprendre avec une définition native exacte, description externe exacte, définition native autre langue, repli externe explicite, alias et sens sont ordonnées selon leur disponibilité; les sections absentes demeurent consultables avec leur statut. Les deux autres onglets conservent l'ordre KU6-A. La présence de références encyclopédiques signale seulement une entité observée (`FOUND`), non une page ni un article vérifié. Une page lexicale vide n'est pas une absence globale de connaissance. Les compteurs lexicaux sont des nombres d'observations ou de candidats de la page, non des définitions uniques; les langues de gloses non vérifiées ne sont jamais attribuées à la langue du mot. La R7 ne constitue pas une approbation de sens. Les données, les preuves et les qualifications originales restent dans `responses`. Aucun lien inter-Kristals n'est présenté comme équivalence ou autorisation automatique de navigation. Une ambiguïté est conservée.

## Installation et qualification

Trois fichiers additifs (module, test, document). Le lanceur fixe Node à l'exécutable Windows qualifié par KU5-F. Vérifie les trois fichiers KU6-A par leurs empreintes rapportées, les dépendances KU5, les routes et le contrat Arketype. Exécute les tests historiques et nouveaux dans une arborescence temporaire puis sur les fichiers installés. Aucune dépendance à installer. En cas de divergence, refuse; en cas d'échec, retire seulement ses propres ajouts s'ils n'ont pas changé. Les bases et lecteurs ne sont pas modifiés. Aucun port réseau. Les requêtes de qualification utilisent de vrais processus temporaires KU5 : notions avec Q et sans Q, référence partagée, définitions natives dans la langue demandée et autres langues (Light). Les exemples natifs sont sélectionnés dans les maps KU2 épinglées, non dans FTS par ressemblance. Les fichiers de qualification contiennent des compteurs et états, aucun texte ni identifiant des notions. Il ne s'agit pas d'une qualification exhaustive des 74 945 occurrences, de droits de redistribution, de charge, de rendu navigateur, de toutes les langues de contenu, de tous les types métier ni d'une admission C3. Les tests synthétiques couvrent les erreurs et les cas non présents dans les échantillons réels. Ariane reste indépendante.
