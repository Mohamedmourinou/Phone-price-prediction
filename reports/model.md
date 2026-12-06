# Modèle de prix

2026-12-06 · 3319 téléphones sortis avant 2024 pour apprendre, 838 sortis en 2024-2025 pour tester

| Modèle | Erreur médiane | Erreur moyenne | Prédictions à ±20 % | R² (log) |
|---|---|---|---|---|
| Prix médian du marché | 43.7 % | 339 € | 21 % | 0.14 |
| Régression linéaire (Ridge) | 16.1 % | 133 € | 59 % | 0.84 |
| Forêt aléatoire | 14.5 % | 133 € | 60 % | 0.82 |
| LightGBM, erreur quadratique | 14.7 % | 125 € | 60 % | 0.85 |
| LightGBM (retenu, sans le nom de la puce) | 14.2 % | 125 € | 63 % | 0.86 |

## Par marché (LightGBM, test 2024-2025)

| Marché | Téléphones | Erreur médiane |
|---|---|---|
| Canada | 32 | 9.5 % |
| États-Unis | 139 | 9.6 % |
| Corée du Sud | 24 | 10.7 % |
| Chine | 259 | 12.8 % |
| Japon | 139 | 15.3 % |
| Australie | 74 | 15.9 % |
| Europe | 58 | 19.4 % |
| Inde | 113 | 21.3 % |

Intervalle de prix affiché : de -27 % à +29 % autour de la prédiction (80 % des téléphones de test y tombent).

## Ce qui fait le prix (modèle final, part du gain)

| Caractéristique | Importance |
|---|---|
| fréquence du processeur | 16.2 % |
| poids | 11.2 % |
| date de sortie | 9.7 % |
| stockage | 6.4 % |
| taille d'écran | 5.8 % |
| marché | 5.4 % |
| marque | 5.0 % |
| batterie | 5.0 % |
| définition d'écran | 4.5 % |
| mémoire vive | 4.0 % |
| caméra frontale | 4.0 % |
| zoom optique | 3.6 % |
