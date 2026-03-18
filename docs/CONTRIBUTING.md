# Contributing Guide

## Standards de qualité (non négociables)

- ✅ Tests unitaires obligatoires (coverage > 80%)
- ✅ Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`)
- ✅ SonarCloud Quality Gate doit passer
- ✅ Pas de secrets dans le code
- ✅ Docstrings sur toutes les fonctions publiques
- ✅ Types Python annotés (mypy strict)

## Workflow

1. Créer une branche depuis `develop` : `git checkout -b feat/ma-feature`
2. Développer + tester localement
3. `pre-commit run --all-files`
4. Push + ouvrir une PR vers `develop`
5. CI doit passer (tests + sonar + security)
6. Review obligatoire avant merge

## Conventional Commits

```
feat: ajout indicateur RSI
fix: correction calcul MACD
docs: mise à jour README
test: tests unitaires Cost Guardian
refactor: restructuration module ML
chore: mise à jour dépendances
```
