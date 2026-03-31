# 📄 Rapport de Projet : Game Center Multi-joueurs Distribué

## 1. Problème Résolu
Le projet répond à la problématique de la **synchronisation en temps réel d'applications distribuées**. 
L'objectif est de permettre à des utilisateurs connectés sur des instances différentes (conteneurs séparés) de jouer ensemble à des jeux de société (Pendu, Motus, Devine le nombre) sans latence perçue et avec une cohérence parfaite des données (état du jeu, tours de rôle).

## 2. Architecture du Système
L'application repose sur une architecture de micro-services conteneurisés :
- **Nginx (Load Balancer)** : Point d'entrée unique qui distribue le trafic vers les instances de l'application.
- **Flask (App instances)** : Deux instances de l'application web (`app1` et `app2`) pour simuler un environnement distribué à haute disponibilité.
- **Redis (Message Broker & State Store)** : 
    - **Broker** : Synchronise les événements SocketIO entre les instances.
    - **Store** : Stocke l'état des parties (mots à deviner, liste des joueurs, tour actuel) pour qu'il soit partagé entre les conteneurs.
- **PostgreSQL (Database)** : Stockage persistant des scores des joueurs.
- **Docker Network** : Un réseau privé (`game-network`) isole les communications inter-services.

## 3. Aspect Réseau du Projet
C'est le point central de l'examen :
- **Communication Inter-conteneurs** : Les services communiquent via leurs noms DNS Docker (ex: l'app contacte `db:5432` ou `redis:6379`).
- **WebSockets (Socket.IO)** : Permet une communication bidirectionnelle permanente pour le temps réel (indispensable pour le tour par tour).
- **Synchronisation distribuée** : Grâce à Redis, un message émis sur l'instance 1 est instantanément propagé à l'instance 2, permettant à deux joueurs sur des serveurs différents de jouer ensemble.
- **Load Balancing sticky sessions** : Nginx est configuré avec `ip_hash` pour maintenir la connexion WebSocket d'un client sur la même instance applicative.

## 4. Technologies Utilisées
- **Langage** : Python 3.11
- **Framework Web** : Flask
- **Temps Réel** : Flask-SocketIO & Eventlet
- **Base de données** : PostgreSQL (via Flask-SQLAlchemy)
- **Cache/Broker** : Redis
- **Infrastructure** : Docker & Docker Compose
- **Frontend** : HTML5, CSS3 (Bootstrap 5), JavaScript (Socket.io-client)

## 5. Fonctionnement de l'Application
1. **Connexion** : Le joueur entre son pseudo et un nom de salle.
2. **Attente** : Le jeu ne démarre que si au moins **2 joueurs** sont présents dans la même salle (vérifié via Redis).
3. **Tour par Tour** : Le serveur gère un index de tour. Seul le joueur dont c'est le tour peut envoyer une action. Les contrôles sont grisés pour les autres.
4. **Synchronisation** : Chaque action met à jour l'état dans Redis et renvoie le nouvel état à tous les joueurs de la salle via le réseau.
5. **Déconnexion** : Si un joueur quitte (fermeture d'onglet ou bouton), le serveur détecte la rupture du lien WebSocket, informe l'autre joueur et ferme la salle proprement.

---
*Ce projet démontre une maîtrise complète de la conteneurisation, de l'orchestration de services et des problématiques réseaux liées au développement d'applications distribuées modernes.*
