# 📈 KPIs — MASI Trading Bot

> **Maintenu par :** Agent PMO
> **Version :** 1.0
> **Dernière mise à jour :** 2026-03-18

---

## Vue d'Ensemble

Les KPIs sont divisés en deux catégories :
1. **KPIs Projet** — mesurent la santé du projet PMO (budget, vélocité, qualité)
2. **KPIs Trading** — mesurent la performance du bot de trading

---

## 🏗️ KPIs Projet

### 1. Budget & Finance

| KPI | Description | Calcul | Cible | Alerte |
|---|---|---|---|---|
| **Burn Rate** | Consommation quotidienne (MAD/jour) | `total_dépensé / jours_écoulés` | < 333 MAD/j | > 400 MAD/j |
| **Budget Consumption Rate** | % du budget mensuel consommé | `dépensé / alloué` | < 80% | > 80% |
| **Budget Forecast Accuracy** | Écart entre prévision et réel | `abs(prévu - réel) / réel` | < 10% | > 20% |
| **Overage Rate** | Dépassements de budget | `max(0, dépensé - alloué) / alloué` | 0% | > 5% |

### 2. Vélocité & Planning

| KPI | Description | Calcul | Cible | Alerte |
|---|---|---|---|---|
| **Milestone Completion Rate** | % milestones terminés | `milestones_done / milestones_total` | > 75% | < 50% |
| **Stream Velocity** | Milestones complétés par semaine | `milestones_done / semaines_écoulées` | ≥ 2/sem | < 1/sem |
| **Active Streams Ratio** | Streams actifs vs total | `active / total` | > 60% | < 40% |
| **Blocked Streams** | Nombre de streams bloqués | Comptage direct | 0 | ≥ 2 |
| **Time to Unblock** | Temps moyen pour débloquer un stream | En jours | < 2j | > 5j |

### 3. Qualité & Tests

| KPI | Description | Calcul | Cible | Alerte |
|---|---|---|---|---|
| **Test Coverage** | Couverture des tests unitaires | `pytest-cov` | > 80% | < 70% |
| **CI Pass Rate** | % builds GitHub Actions réussis | `passed / total` | > 95% | < 85% |
| **Bug Rate** | Bugs en production / semaine | Issues GitHub label:bug | < 2/sem | > 5/sem |
| **Code Review Time** | Temps moyen de revue PR | En heures | < 4h | > 24h |

### 4. Agents & Ressources

| KPI | Description | Calcul | Cible | Alerte |
|---|---|---|---|---|
| **Agent Utilization** | % agents assignés activement | `agents_actifs / agents_total` | > 80% | < 50% |
| **Stream Load Balance** | Variance du nb agents/stream | Écart-type | < 1.5 | > 3 |
| **Agent Throughput** | Milestones/agent/semaine | `velocity / agents_actifs` | > 0.5 | < 0.2 |

---

## 📊 KPIs Trading

### 1. Performance Financière

| KPI | Description | Calcul | Cible | Alerte |
|---|---|---|---|---|
| **Sharpe Ratio** | Rendement ajusté au risque | `(r - rf) / σ` | > 1.5 | < 0.5 |
| **Max Drawdown** | Perte maximale peak-to-trough | `(peak - trough) / peak` | < 15% | > 25% |
| **Return on Capital (ROC)** | Rendement mensuel | `P&L / capital` | > 5%/mois | < 0% |
| **Win Rate** | % transactions gagnantes | `trades_wins / total_trades` | > 55% | < 45% |
| **Profit Factor** | Gains bruts / pertes brutes | `gross_wins / gross_losses` | > 1.5 | < 1.0 |
| **Average R/R** | Risk/Reward moyen | `avg_win / avg_loss` | > 2.0 | < 1.0 |

### 2. Qualité des Signaux

| KPI | Description | Calcul | Cible | Alerte |
|---|---|---|---|---|
| **Signal Accuracy** | % signaux corrects (direction) | `correct_signals / total_signals` | > 60% | < 50% |
| **Signal Latency** | Délai génération signal (ms) | En millisecondes | < 500ms | > 2000ms |
| **False Positive Rate** | % faux signaux Buy/Sell | `false_pos / (false_pos + true_pos)` | < 20% | > 35% |
| **Confidence Score Avg** | Score moyen de confiance des signaux | Moyenne sur 0-1 | > 0.70 | < 0.55 |

### 3. Modèles ML

| KPI | Description | Calcul | Cible | Alerte |
|---|---|---|---|---|
| **Model Accuracy** | Précision classification (Up/Down) | `sklearn accuracy_score` | > 60% | < 52% |
| **AUC-ROC** | Aire sous la courbe ROC | `sklearn roc_auc_score` | > 0.65 | < 0.55 |
| **Model Drift** | Dégradation performance vs baseline | `baseline_acc - current_acc` | < 5% | > 10% |
| **Retraining Frequency** | Fréquence de réentraînement | En jours | ≤ 7j | > 30j |
| **Feature Importance Stability** | Stabilité des features top-5 | Cosine similarity | > 0.85 | < 0.70 |

### 4. Exécution & Infrastructure

| KPI | Description | Calcul | Cible | Alerte |
|---|---|---|---|---|
| **Order Fill Rate** | % ordres exécutés avec succès | `filled / submitted` | > 98% | < 95% |
| **Slippage Avg** | Glissement prix moyen | En % du prix | < 0.2% | > 0.5% |
| **API Uptime** | Disponibilité de l'API trading | `uptime / total_time` | > 99.5% | < 99% |
| **Data Freshness** | Âge maximum des données de marché | En secondes | < 5s | > 30s |
| **System Latency** | Latence end-to-end signal→ordre | En millisecondes | < 1000ms | > 5000ms |

---

## 🔄 Fréquence de Mesure

| KPI | Fréquence | Source |
|---|---|---|
| Budget Consumption Rate | Temps réel | `GET /pmo/budget` |
| Burn Rate | Quotidien | `GET /pmo/budget` |
| Milestone Completion Rate | Hebdomadaire | `GET /pmo/kpis` |
| Signal Accuracy | Quotidien | Backtesting |
| Model Accuracy | À chaque réentraînement | ML pipeline |
| Sharpe Ratio | Mensuel | Portfolio manager |

---

## 📋 Dashboard KPIs

Les KPIs sont accessibles via :

```bash
# KPIs projet complets
GET /pmo/kpis

# Rapport PMO global
GET /pmo/report

# Rapport hebdomadaire Telegram
POST /pmo/report/send
```

---

## 🎯 OKRs Trimestriels (Q2 2026)

### Objective 1 : Infrastructure Stable
- KR1: Uptime API > 99.5%
- KR2: CI Pass Rate > 95%
- KR3: Test Coverage > 80%

### Objective 2 : Modèles ML Performants
- KR1: Signal Accuracy > 60% en backtesting
- KR2: Sharpe Ratio > 1.5 (paper trading)
- KR3: Max Drawdown < 15%

### Objective 3 : Maîtrise Budgétaire
- KR1: Budget Consumption Rate ≤ 90% sur chaque mois
- KR2: Zéro dépassement de budget sans négociation approuvée
- KR3: Rapport PMO envoyé chaque lundi avant 9h

---

*Document KPIs maintenu par Agent PMO — MASI Trading Bot*
*Mise à jour automatique via rapports hebdomadaires Telegram*
