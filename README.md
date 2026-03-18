# 🤖 MASI Trading Bot

> Bot de trading intelligent pour le marché boursier marocain (MASI/Boursa Casablanca)

[![CI/CD](https://github.com/yahybouz/masi-trading-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/yahybouz/masi-trading-bot/actions)
[![Quality Gate](https://sonarcloud.io/api/project_badges/measure?project=yahybouz_masi-trading-bot&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=yahybouz_masi-trading-bot)
[![Coverage](https://sonarcloud.io/api/project_badges/measure?project=yahybouz_masi-trading-bot&metric=coverage)](https://sonarcloud.io/summary/new_code?id=yahybouz_masi-trading-bot)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────┐
│              SECURITY LAYER                  │
│  JWT + OAuth2 │ AES-256 │ Vault (secrets)   │
│  RBAC (rôles) │ Rate limiting │ Audit logs  │
└──────────────────────────────────────────────┘
         ↓
┌──────────────────────────────────────────────┐
│              CORE ENGINE                     │
│  Data Scraper │ ML Models │ Indicateurs      │
│  Stats │ Backtesting │ Signal Engine         │
│  Risk Manager │ Portfolio Manager            │
└──────────────────────────────────────────────┘
         ↓
┌──────────────────────────────────────────────┐
│           COST GUARDIAN 🛡️                   │
│  Compteur API calls │ Seuils configurables   │
│  Auto-kill si dépassement │ Alertes          │
└──────────────────────────────────────────────┘
         ↓
┌──────────────────────────────────────────────┐
│           MONITORING STACK                   │
│  Prometheus + Grafana │ Loki │ Sentry        │
└──────────────────────────────────────────────┘
         ↓
┌──────────────────────────────────────────────┐
│           NOTIFICATION LAYER                 │
│  Telegram │ Email │ Webhook                  │
└──────────────────────────────────────────────┘
```

## 🛠️ Stack Technique

| Couche | Technologie |
|--------|-------------|
| Backend | Python 3.12 + FastAPI |
| Frontend | React 18 + TypeScript + TailwindCSS |
| Base de données | PostgreSQL + TimescaleDB + Redis |
| ML/Data Science | Pandas, Scikit-learn, TensorFlow, PyTorch |
| Backtesting | Backtrader + Vectorbt |
| CI/CD | GitHub Actions |
| Qualité | SonarCloud + Pytest (>80% coverage) + ESLint |
| Infrastructure | Docker + Docker Compose |
| Monitoring | Prometheus + Grafana + Loki + Sentry |
| Notifications | Telegram Bot + Email + Webhooks |
| Sécurité | JWT + OAuth2 + AES-256 + HashiCorp Vault |

## 🚀 Démarrage rapide

### Prérequis
- Docker & Docker Compose
- Python 3.12+
- Node.js 20+

### Installation
```bash
# Cloner le repo
git clone https://github.com/yahybouz/masi-trading-bot.git
cd masi-trading-bot

# Copier la config
cp .env.example .env

# Lancer tous les services
docker-compose up -d

# Backend (dev)
cd backend && pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend (dev)
cd frontend && npm install
npm run dev
```

## 📊 Fonctionnalités

### Analyse
- ✅ Indicateurs techniques (RSI, MACD, Bollinger Bands, EMA, SMA, ATR, Stochastic...)
- ✅ Modèles ML (LSTM, XGBoost, Random Forest, Ensemble)
- ✅ Méthodes statistiques (Mean-reversion, Cointegration, ARIMA, GARCH)
- ✅ Backtesting complet avec métriques (Sharpe, Sortino, Max Drawdown)

### Signaux
- ✅ Génération de signaux BUY/SELL/HOLD
- ✅ Scoring de confiance
- ✅ Risk Management automatique
- ✅ Position sizing

### Sécurité
- ✅ Authentification JWT + OAuth2
- ✅ RBAC (Admin, Trader, Analyst, Viewer)
- ✅ Chiffrement AES-256
- ✅ Audit trail complet

### Monitoring & Coûts
- ✅ Dashboard Grafana temps réel
- ✅ Cost Guardian (seuils + auto-kill)
- ✅ Alertes Telegram
- ✅ Uptime monitoring

## 📁 Structure du projet

```
masi-trading-bot/
├── .github/workflows/       # CI/CD GitHub Actions
├── docs/                    # Documentation
├── infrastructure/          # Docker, Prometheus, Grafana, Vault
├── backend/                 # API FastAPI + Engine
│   ├── app/
│   │   ├── auth/            # JWT, OAuth2, RBAC
│   │   ├── core/            # Config, sécurité
│   │   ├── data/            # Scrapers, providers
│   │   ├── ml/              # Modèles ML
│   │   ├── signals/         # Signal engine
│   │   ├── backtesting/     # Backtesting
│   │   ├── portfolio/       # Risk, positions
│   │   ├── monitoring/      # Métriques
│   │   ├── notifications/   # Telegram, email
│   │   └── cost_guardian/   # Gestion des coûts
│   └── tests/               # Tests (>80% coverage)
├── frontend/                # Dashboard React
├── ml-research/             # Notebooks R&D
└── scripts/                 # Utilitaires
```

## 🤝 Contribution

Voir [CONTRIBUTING.md](docs/CONTRIBUTING.md)

## 📄 Licence

MIT — voir [LICENSE](LICENSE)
