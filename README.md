#  Game Center - Application de Jeux de Société Distribuée

## 1. Objectif du projet
Cette application permet à des joueurs de se connecter depuis différents endroits pour jouer ensemble à des jeux de société simples en temps réel (Pendu, Motus, Devine le nombre). 

Le projet démontre une architecture **distribuée** et **contenerisée**, mettant l'accent sur les concepts réseaux via la communication inter-services et la synchronisation d'instances via un broker.

## 2. Architecture du système
Le projet est composé de 5 services orchestrés par Docker Compose :
- **Flask App (Instances 1 & 2)** : L'application web gérant la logique des jeux. Deux instances tournent en parallèle pour simuler un environnement distribué.
- **Nginx (Load Balancer)** : Point d'entrée unique qui répartit le trafic entre les deux instances de l'application.
- **Redis (Message Broker)** : Élément central du réseau, il permet aux deux instances Flask de communiquer entre elles. Si un joueur sur l'instance 1 fait un mouvement, Redis propage l'information à l'instance 2 via Socket.IO.
- **PostgreSQL (Base de données)** : Stocke les scores et l'historique des parties de manière persistante.

## 3. Aspect Réseau
- **Communication inter-conteneurs** : Utilisation d'un réseau Docker dédié (`game-network`) permettant aux services de communiquer par nom d'hôte (ex: `app` -> `db`).
- **WebSockets (Socket.IO)** : Communication bidirectionnelle en temps réel entre les clients et les serveurs.
- **Broker de messages (Redis)** : Utilisation de Redis comme adaptateur pour Socket.IO, permettant de synchroniser les états de jeu entre plusieurs instances du serveur.
- **Load Balancing** : Nginx redistribue les connexions HTTP et WebSocket de manière transparente.

## 4. Installation et Lancement

### Prérequis
- Docker
- Docker Compose

### Lancement
1. Clonez le dépôt.
2. Lancez l'orchestration :
   ```bash
   docker-compose up --build
   ```
3. Accédez à l'application :
   - Via le Load Balancer (Recommandé) : `http://localhost`
   - Instance 1 en direct : `http://localhost:5001`
   - Instance 2 en direct : `http://localhost:5002`

## 5. Jeux inclus
- **Pendu** : Devinez le mot avant d'être pendu !
- **Motus** : Trouvez le mot de 6 lettres (inspiré de Wordle).
- **Devine le nombre** : Trouvez le nombre secret entre 1 et 100 avec des indices "Plus" ou "Moins".

## 6. CI/CD (Bonus)
Un pipeline **GitHub Actions** est configuré pour :
1. Construire l'image Docker à chaque `push` sur la branche `main` ou `master`.
2. Publier automatiquement l'image sur **Docker Hub**.

### Configuration des Secrets GitHub
Pour que le pipeline fonctionne, vous devez ajouter les secrets suivants dans votre dépôt GitHub (`Settings > Secrets and variables > Actions`) :
- `DOCKER_HUB_USERNAME` : Votre nom d'utilisateur Docker Hub.
- `DOCKER_HUB_ACCESS_TOKEN` : Un jeton d'accès (Personal Access Token) généré sur Docker Hub.
