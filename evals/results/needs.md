# Évaluation de l'extraction du besoin

2026-12-07 · 40 demandes ([needs.json](../needs.json)) · LLM `command-a-03-2025`

| Extracteur | Demandes entièrement comprises | Usages (F1) | Budget | Système | Marques voulues | Marques exclues | Exigences (5G, NFC…) | Stockage | Même top 5 qu'avec les critères attendus |
|---|---|---|---|---|---|---|---|---|---|
| regles | 45 % | 0.85 | 90 % | 82 % | 98 % | 95 % | 98 % | 98 % | 65 % |
| llm | 85 % | 0.93 | 95 % | 98 % | 100 % | 100 % | 100 % | 100 % | 87 % |

## Erreurs du LLM

- « pour jouer à Genshin, budget autour de 600€, pas de Xiaomi » : budget, os → `{'budget_min': 540.0, 'budget_max': 660.0, 'os': 'android', 'excluded_brands': ['Xiaomi'], 'priorities': {'performance': 3}}`
- « Pour mon père qui veut juste appeler et envoyer des SMS, le moins cher possible » : uses → `{'budget_max': 250.0, 'priorities': {'batterie': 1, 'compact': 1}}`
- « Mon budget c'est 800 euros, je veux avant tout une autonomie énorme, la photo c'est secondaire » : budget → `{'budget_min': 800.0, 'budget_max': 800.0, 'priorities': {'photo': 1, 'batterie': 3}}`
- « Un téléphone pour le travail : appels, mails, Teams, et qui tienne la journée sans recharger » : uses → `{'priorities': {'batterie': 3, 'performance': 1}}`
- « Je veux un bon téléphone polyvalent pour 500 € » : uses → `{'budget_max': 500.0, 'priorities': {'photo': 1, 'batterie': 1, 'performance': 1, 'ecran': 1}}`
- « Ma fille veut un téléphone pour TikTok et Snapchat, pas plus de 250 € » : uses → `{'budget_max': 250.0, 'priorities': {'photo': 2, 'batterie': 1, 'performance': 1, 'ecran': 1}}`
