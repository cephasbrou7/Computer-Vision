# Détection, suivi et isolation d'un joueur

À partir d'une vidéo de match et d'un clic sur un joueur, le programme suit ce joueur et produit :

- `joueur_isole.mp4` : une vidéo recadrée sur lui, avec le reste de l'image assombri, une présentation au début, quelques stats en direct et un bilan à la fin ;
- `journal.csv` : son état et sa position à chaque image.

## Pour le correcteur

| Vous cherchez | C'est ici |
| --- | --- |
| Les 4 vidéos isolées | `livrables/<sport>/joueur_isole.mp4` |
| Les 4 journaux de suivi | `livrables/<sport>/journal.csv` |
| Une page pour les regarder, avec les moments du joueur | Téléchargez le dépôt, puis double-cliquez sur `livrables/index.html`. Ni Internet ni installation. |
| Le code à exécuter en une commande | `docker compose up --build`, voir [Utilisation avec Docker](#utilisation-avec-docker). Marche aussitôt, sur les extraits fournis. |
| Refaire les 4 vidéos rendues | Déposez les vidéos officielles dans `donnees/`, sous leur nom d'origine, puis `docker compose up --build rendu`. Nos choix de joueurs sont dans `configs/rendu/`. |
| Le schéma d'architecture | [PDF](docs/architecture.pdf) ou [image](docs/architecture.png) |
| Le rapport | [docs/rapport.md](docs/rapport.md) |

**Les vidéos officielles ne sont pas encore arrivées : [`livrables/`](livrables/LISEZMOI.md) ne contient donc pas encore de résultats.** En attendant, le [site public](https://cephasbrou-repere.static.hf.space) montre des matchs d'exemple. La vidéo isolée et le journal de chacun s'y téléchargent.

Google Colab est facultatif : il sert seulement à essayer l'application sur une autre vidéo, avec un compte Google. Rien de ce qui est noté n'en dépend.

## État du projet

Les quatre étapes du schéma fonctionnent. Il reste à traiter les vidéos officielles. La même chaîne traite le football, le basketball, le handball et le rugby. Elle retrouve un joueur qui sort du champ puis revient, et vérifie ses contacts avec les autres grâce à leur contour. Le [rapport](docs/rapport.md) explique les choix, les mesures et les limites.

![Schéma d'architecture](docs/architecture.png)

## Utilisation avec Docker

Une seule commande suffit, sur une copie neuve du dépôt :

```bash
docker compose up --build
```

Elle traite les quatre sports à la suite et range chaque vidéo isolée et son journal dans `sorties/<sport>/`. Les quatre extraits d'exemple sont fournis avec le dépôt, dans `vitrine/matchs/`. Si un sport échoue, les autres sont quand même traités, et l'erreur est affichée à la fin.

Les poids des modèles sont dans l'image. Une fois construite, elle fonctionne sans Internet. Elle utilise le processeur par défaut. Avec une carte NVIDIA, le calcul est environ deux fois plus rapide (3 minutes au lieu de 6 pour 19 secondes de football, mesuré dans Colab sur une T4) :

```bash
docker compose -f compose.yaml -f compose.gpu.yaml up --build
```

Pour traiter d'autres vidéos, comme les vidéos officielles :

1. Déposez-les dans `donnees/`, puis écrivez leur nom dans `configs/rendu/<sport>.yaml`. Les configurations de `configs/` restent celles des exemples : la commande ci-dessus doit toujours marcher sur une copie neuve.
2. Choisissez le joueur. L'aperçu crée `planche.jpg` : une photo de chaque joueur, au moment où il est seul le plus longtemps. Retrouvez-y le vôtre, puis recopiez l'image et le point affichés dans `cible`. Un seul clic suffit, à n'importe quel moment : le joueur est suivi avant et après.

   ```bash
   docker compose run --rm rendu apercu configs/rendu/rugby.yaml
   ```
3. Lancez le calcul, puis regardez les vidéos dans `sorties/rendu/` :

   ```bash
   docker compose up rendu
   ```

   Au basketball et au rugby, le programme crée deux vidéos. Au basketball (`coupe`, la version du programme, et `actuel`, l'ancienne), écrivez la meilleure dans `configs/rendu/basketball.yaml` (`arbitre.garder`), puis relancez ce sport. Au rugby (`actuel` et `relais`), écrivez-la dans `configs/rendu/rugby.yaml` (`relais.garder`). `relais` demande le fichier `poids/rugby.pth`, absent du dépôt.
4. Remplissez `livrables/`, le seul dossier de résultats gardé par Git, avec les vidéos, les journaux et une page qui les présente (environ 2 minutes par sport sans GPU) :

   ```bash
   docker compose run --rm --entrypoint python rendu scripts/page_rendu.py configs/rendu/football.yaml configs/rendu/basketball.yaml configs/rendu/handball.yaml configs/rendu/rugby.yaml
   ```

   Un double-clic sur `livrables/index.html` ouvre la page, avec l'interface de la [vitrine](#vitrine-en-ligne), sans Internet ni serveur. On y voit les moments de chaque joueur, et on coche ce que la vidéo affiche. Pour refaire un seul sport, ne donnez que sa configuration. Sans la page, `docker compose run --rm rendu livrer` suivi des mêmes configurations copie seulement les vidéos et les journaux.

La liste complète des étapes du rendu est dans [docs/jour-j.md](docs/jour-j.md).

## Utilisation sans Docker

Il faut Python 3.11 ou plus récent et ffmpeg. Un GPU est conseillé. Sans GPU local, utilisez le notebook [`notebooks/colab_football.ipynb`](notebooks/colab_football.ipynb) dans Google Colab.

```bash
pip install -r requirements-torch.txt               # PyTorch, inutile dans Colab
SAM2_BUILD_CUDA=0 pip install -r requirements.txt   # sans extension CUDA, inutile ici
python -m suivi_joueur lancer configs/football.yaml
```

Pour choisir un autre joueur, réglez `cible.image` dans la configuration, puis lancez :

```bash
python -m suivi_joueur apercu configs/football.yaml
```

L'aperçu affiche l'image et le point à recopier dans `cible`, avec une photo de chaque joueur dans `planche.jpg`. Le nom, le numéro, l'équipe, le poste et la compétition affichés dans la vidéo se règlent dans la section `joueur`. Les détections et les empreintes d'apparence sont gardées sur disque, donc changer de joueur ne les recalcule pas.

## Page web

La page sert à choisir le joueur en cliquant dessus, à répondre au programme quand il hésite, puis à récupérer les résultats. Elle est facultative : la commande Docker ci-dessus fonctionne sans elle et ne pose aucune question.

```bash
python -m suivi_joueur.page          # sans Docker, puis http://localhost:8000
docker compose up --build page       # avec Docker, puis http://localhost:8000
```

Dans Colab, utilisez [`notebooks/colab_page.ipynb`](notebooks/colab_page.ipynb).

1. **Vidéo** : déposez un match et gardez un passage de 60 secondes au plus.
2. **Choisir** : cliquez sur un joueur détecté, puis indiquez le sport et les informations du bandeau. Au football, un joueur à moitié caché se choisit aussi : son cadre est en pointillé.
3. **Vérifier** : le programme montre les moments où il hésite, avec trois candidats au plus. On peut répondre, dire « aucun d'eux », ou continuer sans répondre. Puis on coche ce que la vidéo doit afficher : bandeau, étiquette, temps à l'écran, frise… La page lit cette liste dans `config.Affichage`.
4. **Récupérer** : la fiche du joueur, les trois bandes de temps et ses moments, à voir ou à télécharger un par un. On récupère aussi ses passages bout à bout, la vidéo isolée et le journal. La fiche s'imprime.

La page a la même interface que la vitrine en ligne et prend la couleur du sport choisi.

| Fichier de `suivi_joueur/page/` | Rôle |
| --- | --- |
| `serveur.py` | Reçoit les demandes de la page (bibliothèque standard de Python) |
| `matchs.py` | Garde la vidéo, les choix et les résultats d'un match dans `sorties/page/` |
| `travail.py` | Lance les calculs longs dans un processus à part, avec les mêmes modules que la ligne de commande |
| `questions.py` | Trouve les moments douteux et applique les réponses |
| `exemples.py` | Enregistre chaque réponse comme exemple corrigé |
| `index.html`, `page.css`, `page.js` | La page elle-même |

### Quand une question est posée

- **Absence** : le joueur est perdu, et des pistes sans propriétaire lui ressemblent.
- **Retour** : l'arbitre pense l'avoir retrouvé, mais la ressemblance est inférieure à 0,90.
- **Contact** : après un contact, l'autre joueur ressemble plus à la cible qu'elle-même.

Quand le joueur est perdu sans qu'aucune question soit posée, la page liste ces moments. On peut en ouvrir un et montrer le joueur soi-même. C'est l'équivalent de `cible.rappels` dans la configuration, sans relancer l'analyse.

Effet des réponses, mesuré avec `scripts/evaluer_questions.py` sur 5 extraits de football annotés. Un clic est simulé sur chaque joueur, puis les annotations répondent aux questions.

| Extrait | Part correcte sans réponse | Avec réponses | Questions par joueur | Transferts sans / avec |
| --- | --- | --- | --- | --- |
| `v_2QhNRucNC7E_c017` | 91,6 % | 97,3 % | 1,2 | 2 / 0 |
| `v_G-vNjfx1GGc_c008` | 99,6 % | 99,6 % | 1,1 | 1 / 0 |
| `v_ITo3sCnpw_k_c010` | 72,7 % | 93,2 % | 1,2 | 4 / 2 |
| `v_i2_L4qquVg0_c009` (contrôle) | 82,4 % | 85,4 % | 0,5 | 24 / 24 |
| `v_dw7LOz17Omg_c053` (contrôle) | 58,8 % | 74,7 % | 1,6 | 20 / 18 |

Ces chiffres sont un maximum : la personne simulée ne se trompe jamais. Le contour a été coupé pour ce calcul, afin de le finir sans carte graphique, donc la colonne « sans réponse » diffère des résultats plus bas. Les seuils des questions n'ont pas été réglés sur ces extraits.

**Limite : une erreur que le programme ne remarque pas ne donne pas de question.** Les réponses aident surtout à retrouver un joueur perdu. Elles corrigent peu les transferts, par exemple quand le clic a désigné le mauvais joueur dès le départ.

### Exemples corrigés

Chaque réponse est enregistrée dans `sorties/page/exemples_corriges/` : un fichier JSON avec la bonne réponse, et le portrait de chaque candidat. Ces exemples pourront servir à réentraîner le modèle d'apparence. Ce réentraînement n'est pas fait ici. Les portraits montrent des personnes réelles : ils restent sur la machine et ne sont jamais ajoutés au dépôt.

## Vitrine en ligne

Adresse publique : https://cephasbrou-repere.static.hf.space

Le dossier `vitrine/` contient un site sans calcul : sept passages déjà analysés, où l'on coche ce que la vidéo affiche. Le navigateur pose l'habillage sur la vidéo isolée, avec les dessins et les places calculés par le programme.

```bash
python -m http.server 8010 -d vitrine     # puis http://localhost:8010
python scripts/exporter_vitrine.py configs/rugby.yaml --nom rugby     # refaire un match
```

Sous la vidéo, trois bandes montrent quand le joueur est à l'écran, quand il est à vérifier et combien de joueurs l'entourent. La liste des moments permet d'y aller directement et de télécharger l'extrait, avec les éléments cochés. En dessous, on télécharge la vidéo isolée entière et le journal. Les réglages des autres passages sont dans `configs/vitrine/`.

Le football, le basketball et le handball ont chacun un passage où le joueur est dégagé et un passage difficile, avec sortie de l'image et joueurs serrés. TeamTrack publie la position de chaque joueur : `scripts/controler_vitrine.py` la compare au suivi et ajoute les erreurs au site, dans une bande et dans la liste des moments.

Le site public lit ces fichiers sur GitHub, à une version précise : `scripts/page_publique.html` contient cette version, à remplacer pour le mettre à jour.

Un nouveau match ne doit être ajouté que si sa licence permet de le publier. Les sources sont citées en bas du site.

## Fonctionnement

| Module | Fichier | Rôle |
| --- | --- | --- |
| Vidéo | `video.py` | Lit les images et ramène une vidéo rapide ou irrégulière à 31 images par seconde au plus |
| Plans | `plans.py` | Repère les changements de caméra, pour que le suivi reparte de zéro |
| Détection | `detection.py` | RF-DETR repère les personnes |
| Suivi | `suivi.py` | BoT-SORT relie les détections et compense le mouvement de la caméra ; au football, il compare aussi l'apparence et suit le joueur cliqué même s'il est à moitié caché |
| Contour | `contour.py` | SAM 2.1 suit la silhouette d'un joueur dans une petite zone |
| Maillots | `maillots.py` | Compare la couleur des maillots avant et après un contact |
| Contacts | `contacts.py` | Corrige les numéros échangés pendant un contact ou une interruption |
| Apparence | `apparence.py` | OSNet résume l'aspect de chaque piste à partir de quelques vues dégagées |
| Numéros | `numeros.py`, `lecteur.py` | PARSeq lit le numéro des maillots ; les lectures de chaque piste votent |
| Arbitre | `arbitre.py` | Réunit les pistes d'un même joueur |
| Caméra | `camera.py` | Retire le mouvement de la caméra pour vérifier qu'un trajet est possible (football et handball) |
| Cible | `cible.py` | Transforme le clic en piste, puis donne un état par image |
| Journal | `journal.py` | Écrit le CSV |
| Rendu | `rendu.py`, `silhouette.py` | Recadre avec un mouvement lissé et assombrit tout sauf la silhouette |
| Étiquette | `etiquette.py` | Affiche un texte au-dessus du joueur sans cacher les autres, et un cercle à ses pieds. Signale les moments à vérifier |
| Bandeau | `bandeau.py` | Présente le joueur au début |
| Stats | `stats.py` | Calcule le temps à l'écran, les passages et les joueurs autour |
| Panneau | `panneau.py` | Affiche les stats en direct, la frise de présence et le bilan de fin |
| Mesure | `evaluation.py` | Compare le suivi à des annotations |

### Stats affichées

Chaque élément se coupe dans la section `affichage` de la configuration.

| Stat | Calcul |
| --- | --- |
| Temps à l'écran | Images où le joueur a une position (états autres que `PERDU`) |
| Passages | Suites d'images sans perte du joueur |
| À vérifier | Images `DOUTE` ou `MASQUE`, prolongées de 0,4 s de chaque côté |
| Autour de lui | Personnes dont les pieds tombent dans une ellipse au sol, large de deux hauteurs de joueur de chaque côté |

Sur les deux extraits annotés, la présence à l'écran est juste sur 99,8 % des images. Pour « autour de lui », le bon niveau (aucun, 1 ou 2, 3 ou plus) est affiché sur 99,3 % des images au football et 95,9 % au basketball. Le nombre exact, lui, n'est juste que sur une image sur deux au basketball : c'est pourquoi la vidéo montre un niveau. L'annotation ignore les arbitres, alors que le programme les compte s'ils sont tout près. La mesure ne porte que sur un joueur par extrait.

La vitesse, la distance et la position sur le terrain ne sont pas affichées : la caméra bouge et le terrain n'est pas repéré.

### Comment le contour évite les échanges

Quand deux joueurs se touchent, le suivi par boîtes peut échanger leurs numéros. SAM 2.1 suit donc leur silhouette d'avant à après le contact. Si la silhouette d'un joueur finit sur la piste d'un autre, les numéros sont corrigés. La même vérification a lieu quand une piste s'interrompt puis reprend. Seuls les contacts du joueur choisi sont vérifiés, pour ne pas passer du temps sur le public. Au-delà de 100 images, le contour n'est plus jugé fiable et rien n'est changé.

Le contour peut lui aussi glisser sur un voisin. Une correction demande donc un second avis, qui peut venir de deux témoins :

- **La couleur des maillots.** Après la correction, chaque joueur doit porter un maillot nettement plus proche de celui qu'il avait avant le contact.
- **Le contour à rebours.** Il est refait de la fin vers le début, et doit revenir sur le joueur annoncé.

Un dernier filet compare les maillots après chaque contact du joueur choisi. Si sa piste porte maintenant le maillot d'un voisin, elle est coupée : mieux vaut le perdre que suivre un adversaire. L'arbitre peut ensuite le retrouver.

### Vidéos rapides et changements de caméra

Tous les réglages ont été choisis sur des vidéos de 24 à 30 images par seconde. Une vidéo à 50 ou 60 images par seconde est donc lue une image sur deux, et une vidéo au rythme irrégulier est ramenée à un rythme constant. La vidéo isolée garde sa durée. Dans la configuration, `image` reste le numéro dans la vidéo d'origine. Dans le journal, la colonne `image_source` donne ce numéro.

Quand la caméra change d'un coup, rien ne prouve que le joueur au même endroit est le même. Le suivi repart de zéro, et le joueur est `PERDU` jusqu'à ce qu'on lise son numéro sur un joueur de la même équipe, ou qu'un rappel le désigne. Les fondus et les volets animés ne sont pas reconnus.

La vidéo isolée n'a pas de son.

### Comment une piste coupée est raccordée

Un joueur qui passe derrière un autre peut perdre son numéro, puis en recevoir un nouveau presque au même endroit. Si une piste s'arrête et qu'une autre commence là en moins d'une seconde (`suivi.raccord_s`), les deux sont réunies.

### Comment l'arbitre retrouve un joueur

Un joueur qui sort du champ revient avec un nouveau numéro de piste. L'arbitre compare toutes les pistes et réunit d'abord les deux qui se ressemblent le plus, puis recommence. Trois règles limitent les erreurs :

1. Deux pistes visibles en même temps sont deux joueurs différents.
2. Tous les joueurs sont traités ensemble. Une piste déjà attribuée à un coéquipier n'est plus disponible pour la cible.
3. Si un autre joueur ressemble presque autant, l'arbitre s'abstient et le joueur reste `PERDU`.

Au football et au handball, l'arbitre regarde aussi où le joueur revient (`arbitre.trajet`) : un trajet trop long pour le temps écoulé est refusé, une fois le mouvement de la caméra retiré.

### Comment le numéro du maillot aide

Deux coéquipiers portent la même tenue, mais pas le même numéro. Une image sur trois, le programme lit le numéro des joueurs dégagés qui mesurent au moins 65 pixels de haut. Une lecture seule est souvent fausse : il faut au moins trois lectures sûres et une majorité de 70 % pour qu'une piste reçoive un numéro. Ce numéro sert de trois façons :

- une piste lue « 7 » puis « 4 » a changé de joueur : elle est coupée au moment du contact ;
- deux pistes au même numéro sont réunies en priorité, si leur apparence est proche et si leurs maillots ont les mêmes couleurs, car deux adversaires peuvent porter le même numéro ;
- deux pistes aux numéros différents ne sont jamais réunies.

Si `joueur.numero` est rempli dans la configuration, il compte comme quatre lectures au moment du clic. **Il doit donc être exact.** Sinon, laissez `""`.

Le lecteur est [PARSeq](https://github.com/baudm/parseq), affiné sur les maillots de basketball de [E-BARD](https://huggingface.co/datasets/GabrieleGiudici/E-BARD-JerseyNumberRecognition) avec `scripts/entrainer_lecteur.py`. `numeros.actif: false` coupe cette étape.

### Entraîner un meilleur modèle d'apparence

Le modèle actuel, OSNet, a été spécialisé par Roboflow sur SportsMOT. Le notebook [`notebooks/colab_reconnaissance.ipynb`](notebooks/colab_reconnaissance.ipynb) entraîne un candidat plus fort au départ, SOLIDER, sur SportsMOT, E-BARD et SoccerNet-ReID. Pour l'essayer, donner le chemin des poids dans `arbitre.apparence` ; sans ce réglage, le programme utilise OSNet.

L'entraînement complet (3000 pas, un peu plus d'une heure sur le T4 gratuit de Colab) donne ceci sur 10 extraits absents de l'entraînement. On cherche un joueur parmi tous les présents, au moins 3 secondes plus tard :

| Modèle | Joueurs reconnus | Réponses possibles avec 95 % de réussite |
| --- | --- | --- |
| OSNet actuel | 74,1 % | 41,5 % |
| SOLIDER Small, pas 1500 | 87,0 % | 79,1 % |

Les dix extraits montent. Le score ne progresse plus après le pas 1500. Ces extraits servent à choisir le modèle, et les boîtes des joueurs y sont celles des annotations : ce n'est pas un score de suivi. Les données ne permettent pas d'usage commercial (SportsMOT) ou n'indiquent pas leur licence (SoccerNet-ReID) : le modèle entraîné ne doit pas être publié sans vérifier ce point.

**Décision : OSNet reste en place.** Les seuils de l'arbitre ont été réglés pour SOLIDER sur 8 extraits de réglage, puis figés avant la mesure sur les 13 passages du [banc](banc/LISEZMOI.md). Images justes, et entre parenthèses images où le programme montre un autre endroit que le joueur :

| Sport | OSNet, ancien réglage | SOLIDER |
| --- | --- | --- |
| Football | 71,6 % (2,6 %) | 73,1 % (3,9 %) |
| Handball | 76,0 % (4,3 %) | 77,3 % (6,0 %) |
| Basketball | 78,2 % (2,8 %) | 83,6 % (3,5 %) |
| Rugby | 83,7 % (1,3 %) | 76,1 % (9,9 %) |
| **Moyenne** | **77,4 % (2,8 %)** | **77,5 % (5,8 %)** |

SOLIDER retrouve plus souvent un joueur qui revient, mais il se trompe deux fois plus. Ni l'entraînement ni ces 8 extraits de réglage ne contiennent de handball ou de rugby. La baisse au rugby vient surtout d'une joueuse, sur deux vidéos seulement.

**Second réglage, avec du handball et du rugby.** Quatre extraits ont été annotés à la main (trois de handball, un de rugby masculin, 36 joueurs), dans des vidéos absentes du banc. La règle de choix a été écrite avant la mesure : la plus grande différence entre images justes et images ailleurs, les quatre sports comptant autant. Sur les 12 extraits et 30 réglages, le meilleur est exactement celui du premier réglage (0,85 et 0,01). Le résultat du banc ci-dessus reste donc valable, il n'a pas été recalculé, et OSNet reste en place.

| Extraits de réglage | OSNet, ancien réglage | SOLIDER, 0,85 et 0,01 |
| --- | --- | --- |
| Football (6) | 80,9 % (5,3 %) | 86,5 % (4,9 %) |
| Basketball (2) | 49,1 % (9,2 %) | 60,0 % (8,6 %) |
| Handball (3) | 73,8 % (11,0 %) | 78,7 % (11,0 %) |
| Rugby (1) | 74,4 % (16,9 %) | 74,5 % (18,0 %) |

Ces chiffres servent à choisir un réglage, pas à juger : ils sont mesurés sans la vérification par le contour ni la lecture des numéros. Au rugby, changer les seuils ne change presque rien : les erreurs viennent des pistes qui passent d'un joueur à l'autre dans les contacts, avant que l'apparence ne soit comparée (sans aucune comparaison d'apparence, l'extrait donne déjà 16,9 % d'images ailleurs).

**OSNet est devenu un peu moins prudent.** Les mêmes extraits ont servi à revoir son propre réglage. L'avance exigée sur le deuxième candidat (`ecart`) passe de 0,03 à 0,02. Figé avant l'examen, ce réglage donne 78,9 % (2,8 %) sur le banc, contre 77,4 % (2,8 %) : cinq joueurs sur 143 progressent, aucun ne recule. Les tableaux ci-dessus comparent SOLIDER à l'ancien réglage.

Pour essayer SOLIDER, avec ses propres seuils :

```yaml
arbitre:
  apparence: chemin/vers/apparence_small.safetensors
  ressemblance: 0.85
  ecart: 0.01
  meme_equipe: 0.5
```

### Aider le programme quand le joueur revient

Quand plusieurs coéquipiers se ressemblent, l'arbitre s'abstient et le joueur reste `PERDU`. On peut alors le désigner une nouvelle fois, sans recalculer les détections. Chaque rappel donne une image et un point :

```yaml
cible:
  image: 0
  point: [706, 465]
  rappels: [[235, 512, 272]]
```

Un rappel corrige aussi une erreur. Si l'étiquette est passée sur un autre joueur, la piste désignée la remplace dès sa première image. Exemple : sur une vidéo de rugby féminin, l'étiquette passait sur l'arbitre vers l'image 320 ; avec un seul rappel, la joueuse n° 16 est suivie jusqu'à l'image 530 sur 580 (contrôle visuel sur 24 images). Cette règle a été écrite après avoir vu cette erreur : l'exemple montre qu'elle fonctionne, il ne prouve pas qu'elle réussit partout.

Cette aide est facultative. Tous les résultats ci-dessous sont mesurés sans elle.

### États du journal

- `SUIVI` : le joueur est vu.
- `DOUTE` : il est vu, mais un autre joueur le chevauche.
- `MASQUE` : il est caché brièvement ; sa position est interpolée.
- `PERDU` : aucune position fiable, ou joueur sorti du champ. Les colonnes de position sont vides et toute l'image est assombrie.
- `REACQUIS` : première image où l'arbitre le retrouve.

## Résultats sur le football

Mesures sur cinq extraits de SportsMOT (18 à 22 secondes, 720p), avec RF-DETR Medium. On simule un clic sur chaque joueur visible à la première image, puis on compte les images où le suivi est sur le bon joueur (IoU d'au moins 0,5).

| Extrait | Joueurs | Suivi seul | + arbitre | + contour | Transferts |
| --- | --- | --- | --- | --- | --- |
| `v_G-vNjfx1GGc_c008` | 12 | 76,0 % | 91,3 % | 91,3 % | 0 / 1 / 1 |
| `v_ITo3sCnpw_k_c010` | 12 | 42,9 % | 72,7 % | 75,8 % | 2 / 4 / 1 |
| `v_2QhNRucNC7E_c017` | 19 | 66,7 % | 86,8 % | 86,8 % | 0 / 2 / 2 |
| `v_i2_L4qquVg0_c009` (contrôle) | 17 | 53,6 % | 77,5 % | 77,6 % | 2 / 24 / 19 |
| `v_dw7LOz17Omg_c053` (contrôle) | 20 | 36,3 % | 52,9 % | 53,9 % | 9 / 20 / 15 |

« Transferts » compte les passages du suivi vers un autre joueur, dans l'ordre des trois colonnes précédentes. La colonne « + contour » comprend la coupure au changement de maillot. Le contour est mesuré avec le modèle `tiny`.

Les échanges durables sont les cas où une piste reste au moins 10 images sur un joueur, puis au moins 10 sur un autre. Dans une version précédente, qui vérifiait les contacts de tous les joueurs, le contour en réparait 6 sur 7 sur les cinq extraits et n'en créait aucun.

Les seuils ont été choisis sur les trois premiers extraits seulement. Les deux extraits de contrôle ont servi à corriger la règle du clic, mais pas les seuils. OSNet a été entraîné sur la partie « train » de SportsMOT ; ces extraits viennent de la partie « val ».

**Limites constatées :**

- **Joueurs très petits.** Dans `v_dw7LOz17Omg_c053`, ils mesurent 32 à 50 pixels de haut et plusieurs ne sont pas détectés à l'image du clic. Le suivi a depuis été assoupli pour eux au football, voir l'[annexe du rapport](docs/essais.md) ; les chiffres de cette section sont antérieurs.
- **Clic sur un joueur caché.** S'il n'est pas détecté, le clic peut désigner le joueur devant lui. Dans une mesure précédente, c'était la cause de 20 des 25 transferts de `v_i2_L4qquVg0_c009`. Il vaut mieux choisir une image où le joueur est dégagé.
- **Prudence de l'arbitre.** Quand deux coéquipiers se ressemblent trop, il laisse le joueur `PERDU` au lieu de deviner.

Sans arbitre, BoT-SORT et ByteTrack ont été comparés sur les trois premiers extraits : 61,9 % contre 57,5 % en moyenne, avec 2 transferts contre 6.

## Résultats sur le basketball

Même méthode, sur deux extraits de SportsMOT. Le deuxième sert de contrôle.

| Extrait | Joueurs | Suivi seul | + arbitre | + contour | Transferts |
| --- | --- | --- | --- | --- | --- |
| `v_BgwzTUxJaeU_c008` | 10 | 31,0 % | 62,1 % | 80,9 % | 8 / 12 / 2 |
| `v_5ekaksddqrc_c001` (contrôle) | 10 | 31,9 % | 46,5 % | 47,5 % | 8 / 14 / 11 |

Le basketball est bien plus difficile que le football. Sur le premier extrait, 41 % des boîtes chevauchent celle d'un autre joueur (IoU de plus de 0,2), contre 2 % sur l'extrait de football `v_G-vNjfx1GGc_c008`. Le détecteur est aussi moins sûr de lui : sa confiance médiane passe de 0,87 à 0,70. C'est pourquoi `suivi.confiance_forte` vaut 0,3 dans ces configurations au lieu de 0,5. Ce réglage double le score du suivi seul sur le premier extrait (15,5 % avec 0,5). Il ne change presque rien sur l'extrait de contrôle (32,9 % avec 0,5) et rien sur les trois extraits de réglage du football.

## Vidéos jamais vues

Quatre extraits de SportsMOT, jamais regardés avant, ont été mesurés avec les réglages figés. Football : 98,1 % et 74,6 %. Basketball : 73,4 % et 20,3 %. La moyenne est de 67 %, sous l'objectif de 80 % que nous nous étions fixé.

Ces scores, comme les tableaux ci-dessus, sont mesurés sans la lecture des numéros. Elle a été contrôlée ensuite sur cinq autres extraits jamais utilisés : 52 % en moyenne sans les numéros, 63 % quand ils sont lus, 75 % quand on donne aussi celui du joueur. Sur trois passages de matchs entièrement nouveaux (TeamTrack), elle n'a rien changé dans deux cas et a fait suivre un autre joueur à la fin du troisième, erreur corrigée depuis.

Le [rapport](docs/rapport.md) résume ces résultats. Son [annexe](docs/essais.md) les détaille, ainsi que dix essais au handball et au rugby contrôlés à l'œil. Le [banc de mesure](#banc-de-mesure) les complète par un score dans chaque sport.

## Handball et rugby

Il n'y a pas d'annotations pour les trois exemples ci-dessous : le résultat a été vérifié à l'œil, sur des images réparties dans la vidéo.

- **Handball** (15 s). Le n° 24 est suivi jusqu'à sa sortie du champ, malgré un tir en suspension et plusieurs croisements.
- **Rugby à sept** (19 s). L'ailier n° 12 est suivi du début à la fin. Il croise deux coéquipiers et passe derrière deux adversaires. Les corrections décrites plus haut ont été mises au point sur cette vidéo : ce résultat ne prouve donc pas qu'elles suffisent sur un autre match. Le dépôt fournit une copie plus compressée de cet extrait : le n° 12 y est perdu à l'image 364, dans un contact, et `configs/rugby.yaml` le redonne avec un rappel à l'image 456.
- **Mêlée.** C'est la principale limite. Plusieurs joueurs liés partagent une seule boîte. En prenant le n° 9 rouge comme cible, il est perdu dès qu'il entre dans la mêlée. À la sortie, la piste qui le porte appartenait à un autre joueur, donc l'arbitre refuse de les réunir.

Couper une piste quand son apparence change brusquement a été essayé pour ce dernier cas. Sur quatre extraits annotés, cela n'améliore pas le score, et le fait baisser de 58 % à 36 % au basketball avec un seuil plus strict. L'idée n'a donc pas été gardée.

## Banc de mesure

Vingt-trois passages réservés, dans quatre sports, servent à décider si une nouvelle version est meilleure que l'ancienne. La version actuelle suit le bon joueur dans 83 % des images au football (treize passages), 80 % au handball, 81 % au basketball et 84 % au rugby, soit 82 % en moyenne. Sur 40 matchs neufs et 284 joueurs, il obtient 83 % en moyenne : environ 86 % au football et au handball, 74 % au basketball et 84 % au rugby. Au rugby, seuls comptent les 31 matchs d'au moins cinq joueurs notés, une règle fixée après les mesures : sans elle, le score est de 80 %. La plupart de ces passages sont courts ; sur les plus longs, il est de 68 % ([détail](banc/rugby_ensemble.md)). Au rugby, un second clic sur le joueur perdu, nécessaire pour un joueur sur quatre, porte le score de 72 à 92 % sur quatorze autres matchs ([estimation](banc/rugby2/RESULTAT.md)). Ces scores du basketball sont ceux de l'ancienne version : depuis, le programme coupe le suivi à chaque contact entre deux joueurs, et passe de 77 à 84 % d'images justes sur douze autres matchs neufs ([mesure](banc/basket_nba.md)). Au rugby et au handball, les moments les plus confus ne sont pas comptés : ces scores ne se comparent pas d'un sport à l'autre. Méthode, limites et commandes : [banc/LISEZMOI.md](banc/LISEZMOI.md).

## Refaire une mesure

```bash
python scripts/telecharger_sportsmot.py v_G-vNjfx1GGc_c008
python -m suivi_joueur evaluer configs/essais/football_annote.yaml --annotations donnees/v_G-vNjfx1GGc_c008/gt.txt
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Données et licences

Les vidéos de match, les poids et les résultats ne sont pas dans le dépôt, sauf les extraits de `vitrine/matchs/`, les résultats à rendre dans `livrables/` et le [lecteur de numéros](suivi_joueur/modeles/LISEZMOI.md), que nous avons entraîné. Les extraits viennent de [TeamTrack](https://github.com/AtomScott/TeamTrack) (© 2023 Atom Scott, [licence MIT](vitrine/matchs/LICENCE-TeamTrack.txt)) et, pour le rugby, d'une vidéo de NaBUru38 sur Wikimedia Commons (CC BY-SA 4.0, comme les vidéos qui en sont tirées). [SportsMOT](https://github.com/MCG-NJU/SportsMOT) est réservé à un usage non commercial et ne peut pas être redistribué. RF-DETR (Nano à Large), SAM 2.1, trackers, reid et PARSeq sont sous licence Apache 2.0. Le lecteur de numéros a été affiné sur E-BARD JerseyNumberRecognition (Gabriele Giudici), sous licence CC BY 4.0. Les polices Anton et Barlow Condensed sont sous licence OFL.
