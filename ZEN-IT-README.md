# Zen-IT Platform - L'Hygiéniste Numérique pour TPE

## Vue d'ensemble

Zen-IT est une plateforme de sécurité informatique conçue spécifiquement pour les TPE (0-10 salariés). Elle offre un "Directeur Informatique Virtuel" pour le prix d'un abonnement téléphonique.

### Proposition de valeur

**Pour qui ?** Avocats, Architectes, Agences Immo, Artisans, Consultants

**Problème résolu :**
- "Je ne sais pas si mes sauvegardes fonctionnent"
- "Je ne sais pas si mon stagiaire a mis '123456' comme mot de passe"
- "Je n'ai pas de budget pour un audit de sécurité"

**Solution :** Votre santé informatique en un seul score sur 100. On passe tout au vert ensemble, sans jargon technique.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Frontend (React)                         │
│              Dashboard de score / Recommandations            │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────┴──────────────────────────────────────┐
│              Zen-IT Platform (FastAPI)                       │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │  Security   │  │   Cloud      │  │    GDPR      │       │
│  │  Scoring    │  │  Connectors  │  │   Scanner    │       │
│  └─────────────┘  └──────────────┘  └──────────────┘       │
└──────────────────────┬──────────────────────────────────────┘
                       │
        ┌──────────────┴──────────────┐
        │                             │
┌───────┴────────┐         ┌──────────┴─────────┐
│  M365/Google   │         │  Desktop Agents    │
│  (OAuth)       │         │  (Rust)            │
└────────────────┘         └────────────────────┘
                             ↓ Heartbeat
                    Windows/Mac endpoints
```

## Fonctionnalités

### 1. Audit MFA & Cloud ☁️

- Connexion OAuth à Microsoft 365 ou Google Workspace
- Vérification de l'adoption du MFA (double authentification)
- Détection des configurations risquées (partage externe, etc.)
- Alertes automatiques avec instructions simples

**Exemple :** "Sophie n'a pas activé la MFA. Voici comment faire en 2 clics."

### 2. Monitoring des endpoints 💻

- Agent léger en Rust installé sur les postes Windows/Mac
- Collecte automatique :
  - État de l'antivirus
  - Chiffrement du disque (BitLocker/FileVault)
  - Firewall
  - Mises à jour système
- Heartbeat toutes les 5 minutes

### 3. GDPR Cleaner 🔍

- Détection automatique de données sensibles :
  - Passeports
  - Cartes d'identité
  - Cartes bancaires
  - Données de santé (carte vitale)
  - RIB, IBAN
- Utilise l'IA Vision (Claude Sonnet 4 ou GPT-4o)
- Alertes avec niveau de risque
- Recommandations de remédiation

**Exemple :** "⚠️ URGENT : Passeport_Client.pdf est dans un dossier public. Déplacez-le immédiatement."

### 4. Security Scoring 📊

Score sur 100 basé sur 5 catégories :
- **MFA** (25%) - Adoption de la double authentification
- **Sécurité des appareils** (25%) - BitLocker, Antivirus, Firewall, Updates
- **Protection des données** (20%) - Partage externe, GDPR
- **Sauvegardes** (15%) - Backups testés
- **Conformité** (15%) - Politiques de mots de passe, audit logs

### 5. Recommandations actionnables 🎯

Liste priorisée d'actions :
- **Critique** : Activer le MFA pour 3 utilisateurs (+7 points)
- **Élevé** : Chiffrer 2 ordinateurs portables (+10 points)
- **Moyen** : Restreindre le partage externe (+5 points)

## Installation et déploiement

### Prérequis

- Docker et Docker Compose
- Base de données Supabase
- Clés API :
  - OpenAI ou Anthropic (pour GDPR Scanner)
  - Microsoft Azure (pour OAuth Microsoft 365) - optionnel
  - Google Cloud (pour OAuth Google Workspace) - optionnel

### 1. Configuration Supabase

Exécutez le script de migration :

```bash
# Dans Supabase SQL Editor
psql -h your-project.supabase.co -U postgres -d postgres -f migration/zen_it_platform_schema.sql
```

Ou copiez le contenu de `migration/zen_it_platform_schema.sql` dans le SQL Editor de Supabase.

### 2. Variables d'environnement

Créez ou mettez à jour votre `.env` :

```bash
# Supabase (requis)
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your-service-key

# AI APIs (requis pour GDPR Scanner)
ANTHROPIC_API_KEY=your-anthropic-key
# OU
OPENAI_API_KEY=your-openai-key

# Microsoft 365 OAuth (optionnel)
MICROSOFT_CLIENT_ID=your-client-id
MICROSOFT_CLIENT_SECRET=your-client-secret

# Google Workspace OAuth (optionnel)
GOOGLE_CLIENT_ID=your-client-id
GOOGLE_CLIENT_SECRET=your-client-secret

# Zen-IT Configuration
ZEN_IT_PORT=8054
```

### 3. Démarrage avec Docker

```bash
# Démarrer Zen-IT avec Archon
docker compose --profile zen-it up -d

# Ou uniquement Zen-IT
docker compose --profile zen-it up zen-it-platform -d
```

### 4. Vérification

```bash
# Health check
curl http://localhost:8054/health

# API docs
open http://localhost:8054/docs
```

## Configuration OAuth Microsoft 365

### 1. Créer une application Azure AD

1. Allez sur [Azure Portal](https://portal.azure.com)
2. Azure Active Directory → App registrations → New registration
3. Nom : "Zen-IT Platform"
4. Supported account types : "Multitenant"
5. Redirect URI : `http://localhost:8054/api/oauth/microsoft/callback`

### 2. Permissions requises

Ajoutez ces permissions (Application permissions) :
- `SecurityEvents.Read.All` - Lire les alertes de sécurité
- `User.Read.All` - Lire les utilisateurs
- `Device.Read.All` - Lire les appareils
- `Directory.Read.All` - Lire l'annuaire

### 3. Créer un secret client

1. Certificates & secrets → New client secret
2. Copiez la valeur (elle ne sera affichée qu'une fois)
3. Ajoutez-la dans `.env` comme `MICROSOFT_CLIENT_SECRET`

### 4. Admin consent

L'admin du tenant Microsoft 365 doit donner son consentement lors de la première connexion.

## Installation de l'agent desktop

### Windows

```powershell
# Télécharger l'installeur
Invoke-WebRequest -Uri "https://zen-it.example.com/agent/zen-it-agent-installer.exe" -OutFile "zen-it-installer.exe"

# Exécuter l'installeur (nécessite Admin)
.\zen-it-installer.exe /TENANT_ID=your-tenant-id-here
```

L'installeur :
1. Crée le dossier `C:\ProgramData\ZenIT`
2. Installe l'agent comme service Windows
3. Génère et stocke le `device_token`
4. Démarre le service

### macOS

```bash
# Télécharger l'installeur
curl -O https://zen-it.example.com/agent/zen-it-agent-installer.pkg

# Installer (nécessite sudo)
sudo installer -pkg zen-it-agent-installer.pkg -target /
```

### Construction de l'agent

```bash
cd zen-it-agent

# Build pour Windows (depuis Linux/Mac)
cargo build --release --target x86_64-pc-windows-gnu

# Build pour macOS
cargo build --release --target x86_64-apple-darwin

# Build pour macOS ARM (M1/M2)
cargo build --release --target aarch64-apple-darwin
```

Les binaires sont dans `target/release/zen-it-agent`

### Signature de code (Production)

⚠️ **CRITIQUE** : L'agent DOIT être signé numériquement en production, sinon Windows Defender le bloquera.

```bash
# Acheter un certificat EV Code Signing (Sectigo, DigiCert)
# Environ 300-400€/an

# Signer le binaire
signtool sign /tr http://timestamp.digicert.com /td sha256 /fd sha256 /a zen-it-agent.exe
```

## Utilisation

### Workflow complet

1. **Onboarding d'un nouveau client (TPE)**

```bash
# Créer un tenant via API
curl -X POST http://localhost:8054/api/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "company_name": "Cabinet Dupont Avocat",
    "contact_email": "contact@dupont-avocat.fr",
    "cloud_provider": "microsoft365"
  }'

# Réponse : {"id": "uuid-du-tenant", ...}
```

2. **Connexion Microsoft 365**

Le client clique sur "Connecter Microsoft 365" dans l'interface. Il est redirigé vers :

```
GET /api/oauth/microsoft/authorize?tenant_id=uuid-du-tenant
```

Après consentement, un token est stocké et l'audit peut commencer.

3. **Installation des agents**

Le client télécharge et installe l'agent sur chaque PC/Mac de l'entreprise :

```powershell
zen-it-installer.exe /TENANT_ID=uuid-du-tenant
```

4. **Premier audit**

```bash
# Déclencher l'audit complet
curl -X POST http://localhost:8054/api/security/tenants/uuid-du-tenant/audit

# Consulter le score
curl http://localhost:8054/api/security/tenants/uuid-du-tenant/score

# Résultat :
{
  "overall_score": 45,
  "breakdown": {
    "mfa": 0,
    "device_security": 60,
    "data_protection": 40,
    "backup": 0,
    "compliance": 70
  },
  "critical_issues": 2,
  "warnings": 5
}
```

5. **Remédiation guidée**

```bash
# Obtenir les recommandations
curl http://localhost:8054/api/security/tenants/uuid-du-tenant/recommendations

# Résultat :
{
  "recommendations": [
    {
      "priority": "critical",
      "title": "Activer la double authentification (MFA)",
      "description": "3 utilisateurs n'ont pas activé la double authentification",
      "impact": "+25 points",
      "action": "enable_mfa",
      "details": {
        "users": ["sophie@dupont-avocat.fr", "jean@dupont-avocat.fr"]
      }
    }
  ]
}
```

## API Endpoints

### Tenants

- `POST /api/tenants` - Créer un nouveau client TPE
- `GET /api/tenants` - Lister tous les clients
- `GET /api/tenants/{id}` - Détails d'un client
- `PUT /api/tenants/{id}/status` - Changer le statut (trial → active)

### Devices

- `POST /api/devices/register` - Enregistrer un nouvel appareil
- `POST /api/devices/heartbeat` - Heartbeat de l'agent
- `GET /api/devices?tenant_id={id}` - Lister les appareils d'un client

### Security

- `GET /api/security/tenants/{id}/score` - Score de sécurité
- `GET /api/security/tenants/{id}/recommendations` - Recommandations
- `POST /api/security/tenants/{id}/audit` - Déclencher un audit complet

### OAuth

- `GET /api/oauth/microsoft/authorize` - Initier OAuth Microsoft 365
- `GET /api/oauth/microsoft/callback` - Callback OAuth
- `POST /api/oauth/microsoft/audit/{tenant_id}` - Lancer l'audit M365
- `DELETE /api/oauth/disconnect/{tenant_id}` - Déconnecter le cloud

## Modèle économique

### Pricing

- **9€/utilisateur/mois**
- Exemple : Cabinet de 5 personnes = 45€/mois

### Partenariats

Vente en marque blanche aux assureurs professionnels :
- AXA Pro
- Allianz
- Hiscox

Inclus dans les contrats "Cyber Risk Insurance"

### Valeur ajoutée pour les assurances

- **Certificat de conformité mensuel** : Preuve que le client a mis en place les mesures de sécurité
- **Réduction du risque** : Moins de sinistres cyber
- **Upsell** : Proposer des assurances cyber à leurs clients TPE existants

## Développement

### Structure du projet

```
zen-it-platform/
├── python/src/zen_it_platform/        # Backend FastAPI
│   ├── api/                           # API routes
│   ├── services/                      # Business logic
│   │   ├── cloud_connectors/          # M365, Google OAuth
│   │   ├── scoring/                   # Security scoring
│   │   ├── gdpr_scanner/              # AI-based detection
│   │   ├── remediation/               # Automated fixes
│   │   └── database.py                # Supabase client
│   ├── models.py                      # Pydantic models
│   ├── config/                        # Configuration
│   └── server.py                      # FastAPI app
│
├── zen-it-agent/                      # Desktop agent (Rust)
│   ├── src/
│   │   ├── collectors/                # System info collectors
│   │   │   ├── windows.rs
│   │   │   └── unix.rs
│   │   ├── communication.rs           # API client
│   │   ├── config.rs                  # Config management
│   │   └── main.rs
│   └── Cargo.toml
│
└── migration/
    └── zen_it_platform_schema.sql     # Database schema
```

### Lancer en développement

```bash
# Backend
cd python
uv run python -m uvicorn src.zen_it_platform.server:app --port 8054 --reload

# Agent (test local)
cd zen-it-agent
cargo run

# Build l'agent
cargo build --release
```

### Tests

```bash
# Backend
cd python
uv run pytest tests/zen_it/

# Agent
cd zen-it-agent
cargo test
```

## Roadmap

### MVP (Actuel)
- ✅ Backend FastAPI complet
- ✅ Connecteur Microsoft 365
- ✅ Agent desktop Windows/Mac
- ✅ GDPR Scanner avec IA
- ✅ Security Scoring
- ✅ Docker production-ready

### Phase 2 (Q2 2025)
- [ ] Frontend React avec dashboard
- [ ] Phishing Coach (simulations)
- [ ] Connecteur Google Workspace
- [ ] Tests automatiques de restauration backup
- [ ] Mobile app (iOS/Android) pour alertes

### Phase 3 (Q3 2025)
- [ ] Marketplace d'intégrations
- [ ] Automatisation avancée (auto-remediation)
- [ ] Rapports d'assurance PDF automatiques
- [ ] Multi-langue (EN, DE, ES)

## Support

### Documentation
- API : http://localhost:8054/docs
- Architecture : Voir `ZEN-IT-ARCHITECTURE.md`

### Contact
- Email : support@zen-it.example.com
- Issues : https://github.com/your-org/zen-it/issues

## Licence

Propriétaire - Tous droits réservés
