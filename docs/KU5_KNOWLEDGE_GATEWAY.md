# KU5-E — Knowledge Gateway privé

Extension additive de Kristal Integration Pack. Non normative. diK reste l'autorité lexicale; le compositeur et le résolveur restent les seuls moteurs de composition et de résolution de cette chaîne. Aucune mutation canonique, admission, redistribution ni activation des lecteurs. Ariane indépendante.

## Transport et cycle de vie

Un processus Python persistant, séquentiel, par lecteur et périmètre préautorisé. JSON Lines UTF-8 sur stdin/stdout, aucun port, pas de serveur HTTP, pas de CORS, pas de jeton de navigateur. Le parent de confiance (backend du lecteur) lance le processus après contrôle des droits, garde les pipes privés, et ne transmet que les opérations autorisées. Le processus ne constitue pas un service ACL. Ne pas exposer directement le protocole au navigateur ou à un client distant. À chaque modification des droits ou de génération, fermer le processus, réautoriser et recréer la session. Ne pas partager une session entre des utilisateurs ayant des scopes différents. Fermer stdin et attendre la sortie, ou terminer le processus si nécessaire. Ne pas relancer automatiquement après erreur d'intégrité sans qualification. Pas de service Windows ni démarrage automatique.

Le registre privé, épinglé par SHA-256, référence les générations exactes KU5-B et KU3, et les trois modules précédents. Le processus vérifie les empreintes à l'ouverture; les moteurs conservent les connexions et caches existants. Une vérification légère surveille les signatures du registre, de KU3, des modules et des bases diK à chaque requête; elle ne remplace pas une nouvelle qualification cryptographique complète après modification de génération. Les sources doivent rester immuables pendant la session. Les empreintes locales ne certifient ni l'authenticité indépendante ni la sécurité face à un processus local malveillant.

## Lancement par un parent de confiance

`py -3 -I -B <repo>/tools/knowledge_gateway.py --generation <chemin exact du rapport KU5-E> --sha256 <empreinte exacte> --reader light --dataset <id autorisé> [--dataset <autre id autorisé>] [--document-dataset <id autorisé>]`

`--dataset` non vide obligatoire; `--document-dataset` indépendant, vide par défaut. Pas de mode wildcard; scopes explicites. Pas de session documentaire seule à ce stade. Le parent ne doit jamais prendre ces arguments directement d'une demande du client.

Exemple Node.js (illustration du transport côté serveur, pas un adaptateur de lecteur installé) :

```js
import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
const protocol = 'koa.private-knowledge-gateway/1';
// generationPath, generationSha, reader, allowedGraphs, allowedDocs: valeurs
// vérifiées et autorisées par le backend, non fournies par le navigateur.
const args = ['-3', '-I', '-B', gatewayScript, '--generation', generationPath,
  '--sha256', generationSha, '--reader', reader,
  ...allowedGraphs.flatMap(x => ['--dataset', x]),
  ...allowedDocs.flatMap(x => ['--document-dataset', x])];
const child = spawn('py', args, { shell: false, stdio: ['pipe','pipe','pipe'], windowsHide: true });
const lines = createInterface({ input: child.stdout });
lines.on('line', line => {
  const msg = JSON.parse(line);
  if (msg.event === 'ready') {
    child.stdin.write(JSON.stringify({ protocol, id:'1', op:'health', params:{} })+'\n');
  } else if (msg.id === '1') {
    // Consommer localement le résultat; ne pas exposer tel quel à un navigateur.
    child.stdin.end();
  }
});
child.stderr.resume(); // en production, journal technique sans contenu privé
child.on('error', () => { /* invalider la session */ });
child.on('exit', () => { /* invalider la session et les requêtes en cours */ });
```

L'adaptateur de production KU5-F devra limiter le nombre de requêtes en vol, appliquer un délai maximal et corréler les réponses par id unique. Pas de réutilisation après changement d'ACL.

## Protocole v1

Après ouverture, une ligne `event: ready`, ensuite une réponse par requête. Demande: objet exact `{"protocol":"koa.private-knowledge-gateway/1","id":"r1","op":"search","params":{"query":"photosynthèse","locale":"fr"}}`. `id` ASCII alphanumérique, point, tiret, souligné, 1..64 caractères. Ligne maximum 16 384 octets (LF inclus); réponse maximum 8 MiB. Pagination selon les moteurs sous-jacents. Les paramètres inconnus et clés dupliquées sont refusés. Réponse `ok:true,result:...` ou `ok:false,error:{code,message}`. En cas d'erreur moteur/intégrité ou trame surdimensionnée, la session se ferme avec code 2. Les erreurs de requête ordinaires ne modifient pas le scope. Pas d'API par Q, ni d'accès aux chemins/fichiers via requête.

| Opération | Paramètres |
|---|---|
| health, capabilities | `{}` |
| search | query, locale, kind (all/notion/document), limit, offset |
| documents | query, locale, limit, offset |
| resolve | identity |
| knowledge, lexical | identity, locale, limit, offset, review |
| bridges | identity, limit, offset |

`identity` exact: reader, dataset, namespace_id, graph_sha256, local_id. Reprendre l'identité retournée par la recherche ou résolue depuis le contexte réel autorisé. `lexical` réutilise le compositeur, et retourne sa section lexicale et le mapping (null pour LOCAL_ONLY); aucun accès lexical direct par Q. `knowledge` compose à la demande; `bridges` distinct pour éviter de calculer inutilement les liens. Les références encyclopédiques sont dans `knowledge`, pas de récupération d'article. Aucun document ouvert ni service Skope/Médiathèque direct; recherche KU3 seulement. La langue du mot Kaikki n'est pas la langue vérifiée de sa glose. Les correspondances candidates restent candidates et les conflits visibles pour révision. Les extraits FTS ne sont pas des définitions. Pas de réindexation.

## Qualification

L'installateur vérifie les fichiers exacts KU5-B/C/D, crée un registre privé hors Git, installe trois fichiers additifs, exécute les tests du pack et du module installé, puis qualifie les opérations sur deux vrais processus (Light/Kon). Il ferme les processus de qualification. Les périmètres complets servent uniquement au test local du propriétaire. Le rapport ne contient ni textes ni résultats de recherche. L'échec retire les fichiers ajoutés par cette exécution lorsqu'ils sont inchangés. Les droits des lecteurs et de redistribution, la consommation JS effective et le raccordement aux interfaces restent à qualifier. Aucun service permanent démarré.
