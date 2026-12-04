POKÉDECK 2.0 — ONLINE EDITION
=============================

JOUEUR (Windows)
1. Extrais le ZIP entièrement dans un dossier durable, pas dans Téléchargements temporaires.
2. Double-clique Lancer-PokeDeck.bat. Si Python manque, le script tente son installation officielle via WinGet.
3. Dans Paramètres, vérifie le serveur HTTPS et le dépôt de mises à jour préconfigurés par la publication.
4. Génère un code privé, choisis ton pseudo, active le partage et enregistre. Tes amis utilisent le même code et serveur.
5. Tu n'as plus à télécharger les nouvelles versions manuellement : relance le même fichier BAT. Le launcher vérifie GitHub Releases et refuse une archive dont le SHA-256 est incorrect. Tes jeux et données restent dans data/.

TÉLÉPHONE
Ouvre le lien HTTPS /mobile/ fourni à la fin de la publication. Android : menu Chrome > Installer / Ajouter à l'accueil. iPhone : Safari > Partager > Sur l'écran d'accueil. Onglet Amis : entre le code privé. Les favoris sont locaux au téléphone ; les jeux PC ne s'exécutent pas sur mobile. Les statuts sont actualisés environ chaque minute, hors ligne après 150 s sans signal. Un profil inactif disparaît après 30 jours. N'utilise qu'un code généré aléatoirement, et partage-le en privé. Les personnes possédant le code voient tous les membres du groupe. Pas de compte individuel ni demandes d'amis dans cette version.

PROPRIÉTAIRE — PREMIÈRE PUBLICATION (une seule fois)
1. Extrais le pack COMPLET Online Edition dans un nouveau dossier. Ferme l'ancien launcher. Si tu as déjà des jeux, copie le dossier data de la V1.1 en conservant également l'ancien dossier si tes jeux y sont référencés par des chemins absolus. Ne supprime pas l'ancienne installation avant de vérifier les chemins. Si nécessaire réimporte les jeux depuis les nouveaux emplacements.
2. Double-clique Publier-PokeDeck.bat. Ce script installe, si nécessaire, Git, GitHub CLI et Node LTS via WinGet, puis Python. Si WinGet ne fonctionne pas, installe ces logiciels depuis git-scm.com, cli.github.com, nodejs.org et python.org puis relance.
3. GitHub : connecte-toi au navigateur si demandé. Autorise la publication du dépôt public PokeDeck (code et catalogue uniquement). Si GitHub refuse l'ajout du workflow, exécute `gh auth refresh -h github.com -s workflow` dans un terminal puis relance le script. Si un dépôt du même nom existe déjà et est rempli, le script ne l'écrase pas.
4. Cloudflare : connecte-toi avec ton compte gratuit, autorise Wrangler. Si tu n'as pas de sous-domaine workers.dev, Cloudflare peut demander de le créer dans Workers & Pages. Le script crée/réutilise la base D1 pokedeck, applique le schéma et déploie le Worker. N'active aucune offre payante. Si tu as plusieurs comptes Cloudflare, choisis le compte prévu pour PokéDeck. Ne transmets jamais un mot de passe ou jeton API par chat.
5. Quand Wrangler affiche l'adresse HTTPS du Worker, copie-la dans le terminal (sans /mobile/). Le script vérifie le serveur et son API, publie le dépôt et les deux ZIP de la release, configure ce PC.
6. Le terminal affiche SITE MOBILE et RELEASE. Teste le site avec la 4G/5G et lance Lancer-PokeDeck.bat. Si tu migres une ancienne version, vérifie dans Paramètres l'adresse HTTPS en ligne (remplace l'ancienne adresse locale), le dépôt GitHub et le code du groupe. Le partage n'est pas activé automatiquement.
7. Partage uniquement le lien mobile /mobile/ ou le lien de téléchargement de la release avec tes amis, puis le code privé de ton groupe séparément. Ils n'ont pas besoin de publier ni d'héberger quoi que ce soit.

PUBLICATIONS SUIVANTES (propriétaire uniquement)
- Le dépôt doit rester public et de confiance. Pour une nouvelle version, modifie le code, incrémente version.json et adapte le nom de cache dans mobile/sw.js si nécessaire. Relance Publier-PokeDeck.bat depuis ton dossier de travail Git. Il met à jour le site, commit et publie la nouvelle release ; le launcher des joueurs la récupère au prochain démarrage. N'écrase pas une release existante : incrémente la version. Le workflow GitHub Actions peut également construire une release lors d'un push de tag vX.Y.Z (ce chemin ne redéploie pas Cloudflare).
- Pour un simple changement du catalogue mobile, modifie catalog.json, lance python cloud_build.py, puis dans cloud/ : npx wrangler@4 deploy. Le catalogue mobile change sans réinstaller ; côté PC une release reste nécessaire.
- D1 et Workers restent gratuits sous réserve des quotas. Pas de serveur de jeu multijoueur : seuls les statuts sont partagés. Pas de ROM commerciale ni BIOS inclus. Télécharge les patches auprès de leurs auteurs, importe tes ROMs de base légitimes.

LIMITES / VALIDATION
Tests Python et tests du Worker via SQLite local effectués. Pas de déploiement réel ni d'exécution Windows/PowerShell dans l'environnement de développement. Le script est un assistant interactif, pas un EXE natif. L'adresse finale dépend de ton compte Cloudflare. Ce projet n'est pas affilié à Nintendo ou The Pokémon Company. L'API est prévue pour un petit groupe privé ; pas de système de comptes global ni de protection avancée anti-abus. Ne publie pas tes codes de groupe.
