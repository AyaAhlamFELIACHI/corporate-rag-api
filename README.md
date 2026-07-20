# RAG Enterprise API

Système RAG (Retrieval-Augmented Generation) pour interroger des documents d'entreprise
(PDF, tableaux) via un LLM, avec une architecture asynchrone.

## Stack

- **API** : FastAPI (async)
- **Base vectorielle** : Qdrant
- **Cache** : Redis
- **LLM & Embeddings** : Ollama (open-source, local) — `llama3.1` + `nomic-embed-text`

## Démarrage rapide

### 1. Lancer les services (Qdrant, Redis, Ollama)

```bash
docker compose up -d
```

### 2. Télécharger les modèles Ollama (première fois uniquement)

```bash
docker exec -it rag_ollama ollama pull llama3.1
docker exec -it rag_ollama ollama pull nomic-embed-text
```

### 3. Installer les dépendances Python

```bash
python -m venv venv
source venv/bin/activate  # Windows : venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Configurer l'environnement

```bash
cp .env.example .env
```

### 5. Lancer l'API

```bash
uvicorn app.main:app --reload
```

L'API est disponible sur http://localhost:8000, la doc interactive sur http://localhost:8000/docs

## Structure du projet

```
app/
├── main.py              # point d'entrée FastAPI
├── core/
│   └── config.py        # configuration centralisée (.env)
├── api/routes/           # endpoints (documents, query, ...)
├── services/              # logique métier (chunking, embeddings, retrieval, cache...)
├── models/                # schémas Pydantic
└── utils/                 # fonctions utilitaires
```

## Endpoints disponibles

### `POST /documents/upload`
Upload un PDF (multipart/form-data, champ `file`). Lance l'ingestion en arrière-plan
(extraction texte + tableaux → chunking sémantique → embeddings → indexation Qdrant)
et retourne immédiatement un `document_id` de suivi (202 Accepted).

```bash
curl -X POST http://localhost:8000/documents/upload \
  -F "file=@/chemin/vers/mon_document.pdf"
```

### `GET /documents/status/{document_id}`
Consulte l'état d'avancement de l'ingestion (`processing`, `indexed`, `failed`),
avec le nombre de chunks indexés, de pages traitées et de tableaux détectés.

```bash
curl http://localhost:8000/documents/status/<document_id>
```

### `POST /query`
Interroge les documents indexés : recherche vectorielle dans Qdrant + génération de réponse
complète par le LLM, avec les sources utilisées (nom du document, page, score de pertinence).

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Quelle est la politique de remboursement ?"}'
```

### `POST /query/stream`
Même pipeline, mais la réponse du LLM est streamée token par token (idéal pour un affichage
progressif type "chat" côté frontend).

```bash
curl -N -X POST http://localhost:8000/query/stream \
  -H "Content-Type: application/json" \
  -d '{"question": "Quelle est la politique de remboursement ?"}'
```

Le premier appel interroge Qdrant + le LLM. Un appel identique dans l'heure qui suit
(`CACHE_TTL_SECONDS`, 3600s par défaut) est servi directement depuis Redis (`"cached": true`
dans la réponse), sans re-solliciter le LLM.

### `DELETE /query/cache`
Vide le cache manuellement (utile après une ré-indexation massive). Le cache est aussi
invalidé **automatiquement** à chaque nouveau document indexé.

## Authentification & contrôle d'accès

Tous les endpoints `/documents/*` et `/query/*` nécessitent un JWT. Le token est obtenu
via `/auth/login`, puis passé dans le header `Authorization: Bearer <token>`.

**Utilisateurs de démonstration** (voir `app/services/user_store.py` — à remplacer par une
vraie base en production) :

| Utilisateur | Mot de passe | Département | Accès |
|---|---|---|---|
| `alice` | `alice123` | `rh` | Documents RH uniquement |
| `bob` | `bob123` | `finance` | Documents Finance uniquement |
| `admin` | `admin123` | *(aucun)* | Tous les documents + vidage du cache |

```bash
# 1. Se connecter et récupérer un token
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=alice&password=alice123"

# 2. Utiliser le token pour uploader ou interroger des documents
curl -X POST http://localhost:8000/documents/upload \
  -H "Authorization: Bearer <token>" \
  -F "file=@mon_document.pdf"
```

Le département d'un utilisateur est **imposé côté serveur** (jamais fait confiance à ce
que le client envoie) : un document uploadé par `alice` est automatiquement tagué
`department=rh`, et ses requêtes sont automatiquement filtrées sur `department=rh` —
elle ne peut donc jamais voir les documents de `bob`.

## Frontend de démo

Un petit frontend statique (`frontend/index.html`, pas de build nécessaire) permet de tester
tout le pipeline dans le navigateur : connexion, upload de PDF avec suivi de l'indexation,
questions avec réponse en streaming et sources citées (score de pertinence, page, extrait).

```bash
# Avec l'API déjà lancée (voir Démarrage rapide) :
open frontend/index.html   # ou double-clic, ou python -m http.server dans frontend/
```

Par défaut il pointe vers `http://localhost:8000` (modifiable dans le champ "Connexion API"
en bas de la barre latérale). Connecte-toi avec l'un des comptes de démo listés ci-dessus.

## Dépannage

**`AttributeError: module 'bcrypt' has no attribute '__about__'` ou `password cannot be longer than 72 bytes`**
au démarrage de l'API : incompatibilité connue entre `passlib==1.7.4` et `bcrypt>=4.1`.
Le `requirements.txt` épingle déjà `bcrypt==4.0.1` pour l'éviter — si l'erreur apparaît,
c'est que l'environnement a été installé avant cette fixation. Corrige avec :
```bash
pip install "bcrypt==4.0.1" --force-reinstall
```

## Roadmap du projet

- [x] Étape 1 — Squelette du projet
- [x] Étape 2 — Ingestion de documents (upload, extraction PDF/tableaux, chunking, embeddings, indexation Qdrant)
- [x] Étape 3 — Pipeline de requête RAG (recherche vectorielle + appel LLM, streaming)
- [x] Étape 4 — Cache Redis (requête/réponse, invalidation automatique à l'indexation)
- [x] Étape 5 — Sécurité (JWT + contrôle d'accès par document/département)
