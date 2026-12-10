# KU5-F — Raccordement local prive des lecteurs

Non normatif. diK conserve l'autorite lexicale, Integration Pack compose les observations, les lecteurs conservent les ACL. Aucun nouveau corpus, aucune mutation canonique, aucune admission, aucune publication. Ariane est independante.

## Installation et activation

Le connecteur commun `tools/knowledge_gateway_client.mjs` utilise un processus Python persistant, avec un seul appel en vol, un delai de demarrage de 120 s, un delai par requete de 30 s, des trames bornees et des identifiants de correlation. Une erreur d'integrite invalide la session; pas de relance silencieuse. Les erreurs ordinaires ne modifient pas le perimetre. Les processus sont fermes avec leurs serveurs. Aucun nouveau port pour Python.

Deux adaptateurs locaux de meme code, dans `server/integrations/ku5_private_route.mjs`, chargent le connecteur commun depuis le registre prive epingle. Les hooks sont limites a `server/index.mjs` de Konstellation (apres authentification et limite de requetes, avant le moteur historique) et `scripts/serve-light.mjs` de Light (apercu statique local). L'installateur exige des ancres structurelles uniques, preserve les octets des originaux en sauvegarde, ne remplace aucun autre fichier divergent et annule ses changements si la qualification echoue. Les fichiers existants, meme modifies localement, ne sont jamais remplaces par une version complete du snapshot. Ne pas publier ces modifications avant la qualification appropriee.

Le registre prive et le script `ACTIVER_KU5F.ps1` sont hors Git. Les variables sont propres a la session PowerShell; aucune variable permanente n'est modifiee. Le script d'activation est a sourcer dans une session PS7 locale de confiance. Ne pas utiliser un proxy, un tunnel ou un profil LAN/public. Konstellation exige le principal `local-user`, le scope `read`, l'autorisation v11 existante, et le catalogue et fichiers d'entree exacts du registre KU5-E. Light exige le repertoire d'apercu prive exact et son marqueur PRIVATE-DO-NOT-PUBLISH. Light est une session locale du proprietaire, pas un service multi-utilisateur; aucun ACL par document n'est ajoute. Une personne ou un processus ayant acces au poste local peut appeler cette API. Ne pas partager le poste ou le port. Les autres principaux ne sont pas admis par KU5-F. Aucun passage entre lecteurs.

Activation : `. '.../Knowledge-KU5F-Private/ACTIVER_KU5F.ps1'`, puis lancer le serveur Konstellation local avec sa configuration historique habituelle (ne pas ecraser KONSTELLATION_V11_CONFIG). Pour Light, utiliser `node scripts/serve-light.mjs <chemin prive exact du catalogue, deux parents>`; PORT=4182 si libre. Les anciennes instances ne changent pas tant qu'elles ne sont pas relancees; par defaut KU5-F est desactive. Desactivation : fermer les nouvelles instances, ouvrir une nouvelle session sans les variables KU5F (ou retirer KOA_KU5F_ENABLE), et relancer les lecteurs comme avant. Les fichiers statiques, le site public, la chaine C4 et l'UI ne sont pas modifies.

## API privee HTTP, meme origine

`POST /api/knowledge/v1/{operation}` avec `Content-Type: application/json` et `X-KOA-Knowledge: 1`. Le corps est uniquement l'objet de parametres versionne de KU5-E, pas l'enveloppe JSONL. Le serveur gere l'identifiant de requete. Le resultat JSON est la fiche ou le resultat structure du moteur; ne pas publier, mettre en cache, transmettre ou afficher des preuves lexicales brutes comme definitions valides. Les reponses sont `no-store`. Rejet des origines et des hotes non locaux, en-tetes proxy, requetes intersites et des scopes non autorises. Une autorisation par jeu de donnees est fixe au demarrage. `health`, `capabilities`, `search`, `documents`, `resolve`, `knowledge`, `lexical`, `bridges` : voir le contrat KU5-E. Aucun endpoint Q seul, pas d'ouverture de document, pas d'acquisition, pas de modification. Le choix d'une identite doit provenir d'un resultat de recherche ou du contexte verifie. Les ponts candidats restent des pistes de navigation, pas des identites equivalentes.

Exemple de client navigateur local :

```js
const r = await fetch('/api/knowledge/v1/search', {
  method: 'POST', credentials: 'same-origin',
  headers: {'Content-Type':'application/json','X-KOA-Knowledge':'1'},
  body: JSON.stringify({query:'photosynthèse',locale:'fr',limit:10})
});
if (!r.ok) throw new Error('Recherche locale indisponible');
const result = await r.json();
// Conserver l'identite contextuelle du hit, jamais substituer un Q.
```

## Qualification et limites

Le pack demarre temporairement les deux serveurs Node reels sur des ports loopback ephemeres avec leurs moteurs Python et les generations epinglees; test des huit operations, identites avec/sans Q, documents, refus inter-lecteurs, origine, scope et principal Konstellation, desactivation 404, apercu statique Light. Le rapport ne contient que mesures, etats et empreintes, pas de contenu lexical. Les serveurs de qualification sont fermes. Les dependances Node existantes de Konstellation sont requises, aucune installation automatique. Les mesures sont des requetes locales echantillonnees; ni test exhaustif de toutes les notions, ni certification des droits de redistribution. Aucun changement des interfaces visuelles avant KU6/KU7. Les modifications d'ACL ou de generation exigent un arret et une nouvelle qualification. La detection des modifications repose sur les verifications epinglees et les controles de KU5-E, non sur un environnement hostile local.
