# 🗺️ Roadmap MASI Trading Bot

> **Version :** 1.0
> **Maintenu par :** Agent PMO
> **Dernière mise à jour :** 2026-03-18

---

## Vision Produit

**MASI Trading Bot** est une plateforme algorithmique d'analyse et d'aide à la décision pour la Bourse de Casablanca (MASI). L'objectif est de fournir des signaux de trading basés sur des modèles ML, une gestion de portefeuille automatisée, et un reporting temps réel.

---

## 📅 Phase 1 — Fondations (M1–M2)

**Objectif :** Infrastructure de base et pipeline de données

| Stream | Milestone | Statut | Priorité |
|---|---|---|---|
| `data-ingestion` | Connexion API Boursa Casablanca | 🟡 En cours | P0 |
| `data-ingestion` | Pipeline d'ingestion temps réel | ⚪ Planifié | P0 |
| `data-ingestion` | Stockage historique (TimescaleDB) | ⚪ Planifié | P0 |
| `infrastructure` | Setup Docker + CI/CD GitHub Actions | ✅ Terminé | P0 |
| `infrastructure` | Monitoring Prometheus + Grafana | 🟡 En cours | P1 |
| `pmo` | Module budget & reporting | 🟡 En cours | P1 |

**Budget Phase 1 :** 3 000 MAD

---

## 📅 Phase 2 — Intelligence (M3–M4)

**Objectif :** Modèles ML et signaux de trading

| Stream | Milestone | Statut | Priorité |
|---|---|---|---|
| `ml-models` | Modèle de prédiction de tendance (LSTM/XGBoost) | ⚪ Planifié | P0 |
| `ml-models` | Feature engineering (indicateurs techniques) | ⚪ Planifié | P0 |
| `ml-models` | Backtesting framework | ⚪ Planifié | P0 |
| `signals` | Génération de signaux Buy/Sell/Hold | ⚪ Planifié | P0 |
| `signals` | Scoring de confiance par signal | ⚪ Planifié | P1 |
| `ml-models` | Validation et métriques de performance | ⚪ Planifié | P1 |

**Budget Phase 2 :** 3 500 MAD

---

## 📅 Phase 3 — Automatisation (M5–M6)

**Objectif :** Exécution automatisée et gestion de portefeuille

| Stream | Milestone | Statut | Priorité |
|---|---|---|---|
| `portfolio` | Gestionnaire de portefeuille multi-actifs | ⚪ Planifié | P0 |
| `portfolio` | Risk management (stop-loss, position sizing) | ⚪ Planifié | P0 |
| `execution` | Intégration broker (paper trading d'abord) | ⚪ Planifié | P0 |
| `execution` | Exécution live avec guardrails | ⚪ Planifié | P1 |
| `notifications` | Alertes Telegram (signaux, P&L, alertes) | ⚪ Planifié | P1 |
| `auth` | Authentification multi-utilisateur | ⚪ Planifié | P2 |

**Budget Phase 3 :** 2 500 MAD

---

## 📅 Phase 4 — Optimisation & Scale (M7+)

**Objectif :** Amélioration continue et passage à l'échelle

| Stream | Milestone | Statut | Priorité |
|---|---|---|---|
| `ml-models` | Réentraînement automatique (drift detection) | ⚪ Planifié | P1 |
| `ml-models` | Ensemble models (stacking) | ⚪ Planifié | P2 |
| `infrastructure` | Auto-scaling cloud | ⚪ Planifié | P2 |
| `pmo` | Dashboard PMO complet (React) | ⚪ Planifié | P2 |
| `data-ingestion` | Données alternatives (news, Twitter, etc.) | ⚪ Planifié | P3 |

**Budget Phase 4 :** 1 000 MAD (réserve)

---

## 🎯 Jalons Clés (Milestones)

| Milestone | Date Cible | Description |
|---|---|---|
| **M1** | Avril 2026 | MVP données + infrastructure opérationnelle |
| **M2** | Mai 2026 | Premier modèle ML backtest > 55% précision |
| **M3** | Juillet 2026 | Signaux de trading en production (paper) |
| **M4** | Septembre 2026 | Exécution automatisée live (real money, small) |
| **M5** | Décembre 2026 | Plateforme stable multi-utilisateur |

---

## 🏗️ Architecture des Streams

```
MASI Trading Bot
├── data-ingestion     → Collecte & normalisation données marché
├── ml-models          → Entraînement & inférence modèles
├── signals            → Génération de signaux de trading
├── portfolio          → Gestion portefeuille & risk management
├── execution          → Exécution des ordres
├── monitoring         → Observabilité & alertes
├── infrastructure     → DevOps, CI/CD, cloud
├── auth               → Authentification & autorisation
└── pmo                → Gestion projet, budget, reporting
```

---

## ⚠️ Risques Identifiés

| Risque | Probabilité | Impact | Mitigation |
|---|---|---|---|
| Accès limité API Boursa Casablanca | Haute | Critique | Scraping fallback + partenariat |
| Overfitting des modèles ML | Moyenne | Haute | Cross-validation rigoureuse |
| Dépassement budget APIs | Moyenne | Moyenne | Alertes à 80%, réserve 50% |
| Volatilité marché MASI | Haute | Haute | Risk management strict |
| Latence exécution | Faible | Haute | Infra cloud bas-latence |

---

*Roadmap maintenue par Agent PMO — MASI Trading Bot*
*Mise à jour via `POST /pmo/streams/{name}/status`*
