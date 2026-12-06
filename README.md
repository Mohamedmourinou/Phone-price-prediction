# Conseiller smartphone : juste prix et recommandation

[![CI](https://github.com/Mohamedmourinou/Phone-price-prediction/actions/workflows/ci.yml/badge.svg)](https://github.com/Mohamedmourinou/Phone-price-prediction/actions/workflows/ci.yml)

On décrit son besoin en français (« une très bonne batterie et un bon appareil photo, pas plus de 400 €, pas d'Apple »).
Un LLM le transforme en critères, et l'application classe 1 050 smartphones récents. Pour chacun, un modèle de
machine learning estime **le prix que ses caractéristiques justifient** : on voit tout de suite si un téléphone est
une bonne affaire ou s'il est vendu cher pour ce qu'il offre.

![Conseiller](docs/conseiller.png)

## Ce que fait le projet

1. **Données** : 25 000 fiches PhoneDB (caractéristiques techniques et prix de lancement). On garde les 4 157
   smartphones sortis depuis 2019 dont le marché a une monnaie sans ambiguïté. Leurs prix sont convertis en euros
   (taux BCE moyens 2024).
2. **Modèle de prix** : LightGBM prédit le prix de lancement à partir de 26 caractéristiques (puce, mémoire, écran,
   batterie, photo, marque, marché…). Chaque estimation est expliquée par les contributions SHAP et donnée avec un
   intervalle à 80 %.
3. **Catalogue** : pour les 1 050 téléphones sortis depuis 2023, on calcule :
   - l'écart entre le prix réel et le prix attendu ;
   - un prix transposé au marché européen ;
   - des notes par usage : photo, autonomie, performances, écran, compacité, résistance.
4. **Compréhension du besoin** : Cohere (`command-a`) extrait un JSON validé par un schéma : budget, système,
   marques voulues ou exclues, priorités 0-3 par usage, 5G, NFC, étanchéité, stockage. Il est comparé à un extracteur
   à base de règles, qui sert aussi de solution de repli sans clé d'API.
5. **Recommandation** : filtres stricts (budget, marques, exigences), puis un score pondéré par les priorités, avec
   un petit bonus pour les bonnes affaires. Chaque téléphone proposé est accompagné de ses raisons.

La fiche d'un téléphone montre le prix attendu, ce qui le fait monter ou baisser, et une simulation : combien
coûterait-il avec plus de stockage ou une autre batterie ?

![Fiche téléphone](docs/fiche.png)

## Résultats

### Le modèle de prix

Le modèle apprend sur les 3 319 téléphones sortis avant 2024. Il est testé sur les 838 sortis en 2024-2025 :
c'est la situation réelle, estimer le prix d'un téléphone qu'il n'a jamais vu. Un découpage aléatoire serait trop
optimiste, car les déclinaisons d'un même modèle se retrouveraient des deux côtés.

| Modèle | Erreur médiane | Erreur moyenne | Prédictions à ±20 % | R² (log) |
|---|---|---|---|---|
| Prix médian du marché | 43,7 % | 339 € | 21 % | 0,14 |
| Régression linéaire (Ridge) | 16,1 % | 133 € | 59 % | 0,84 |
| Forêt aléatoire | 14,5 % | 133 € | 60 % | 0,82 |
| LightGBM, erreur quadratique | 14,7 % | 125 € | 60 % | 0,85 |
| **LightGBM retenu** (erreur absolue, sans le nom de la puce) | **14,2 %** | **125 €** | **63 %** | **0,86** |

Ce que les essais ont montré :

- **Erreur absolue plutôt que quadratique** : sur une validation 2023, elle donne environ 15 % d'erreur médiane
  contre 17 à 19 %. Elle est moins sensible aux prix aberrants, qui viennent souvent d'une saisie dans la mauvaise
  monnaie. Les autres hyperparamètres ne changeaient presque rien.
- **Sans le nom de la puce** : avec ce nom, le modèle apprend par cœur les puces anciennes et se trompe davantage
  sur les nouvelles. Leur génération, leur gravure et leur fréquence se généralisent mieux.
- **Selon le marché** : l'erreur médiane va de 9,5 % (Canada, États-Unis) à 21 % (Inde). Le détail est dans
  [reports/model.md](reports/model.md).

Le « bon plan » d'un téléphone est l'écart entre son prix et une prédiction **hors échantillon**. Cette prédiction
vient d'une validation croisée par groupes, qui garde ensemble les variantes d'un même téléphone. Sans ce groupage,
le modèle aurait vu le téléphone et l'écart serait faussement proche de zéro.

### La compréhension du besoin

40 demandes écrites à la main, avec les critères attendus ([evals/needs.json](evals/needs.json)) :

| Extracteur | Demandes entièrement comprises | Usages (F1) | Budget | Même top 5 qu'avec les critères attendus |
|---|---|---|---|---|
| Règles (regex) | 45 % | 0,85 | 90 % | 65 % |
| **LLM (Cohere command-a)** | **85 %** | **0,93** | **95 %** | **87 %** |

Le résultat qui compte pour l'utilisateur est la dernière colonne : avec le LLM, les 5 premiers téléphones sont les
mêmes qu'avec les critères parfaits dans 87 % des cas. Les erreurs restantes sont listées dans
[evals/results/needs.md](evals/results/needs.md). Par exemple, « mon budget c'est 800 euros » est lu comme exactement
800 €, et le LLM ajoute parfois des usages « appréciés » qui n'étaient pas demandés.

![Le modèle](docs/modele.png)

## Lancer le projet

Prérequis : [uv](https://docs.astral.sh/uv/), Docker. Il faut une clé Cohere (gratuite) pour l'extraction par LLM ;
sans clé, l'application utilise les règles.

```bash
cp .env.example .env                 # puis renseigner COHERE_API_KEY
./scripts/fetch_data.sh              # dump PhoneDB (420 Mo) -> data/raw/
uv sync
uv run python -m phones.parse        # -> data/phones.parquet
uv run python -m phones.train        # évaluation, modèle, catalogue, reports/model.md
docker compose up -d --build         # interface : http://localhost:3002, API : http://localhost:8002/docs
```

Autres commandes :

```bash
uv run pytest                        # 37 tests sur des téléphones synthétiques (pas besoin des données)
uv run python evals/run_needs.py     # évaluation de l'extraction du besoin (réponses du LLM en cache)
```

## Organisation

```
phones/
  parse.py       fiches PhoneDB -> une ligne typée par téléphone, prix en euros
  model.py       PriceModel : LightGBM, intervalle, explications SHAP
  train.py       comparaison des modèles sur 2024-2025, modèle final, catalogue
  catalogue.py   noms lisibles, prix européen, notes par usage
  needs.py       besoin en français -> critères (LLM Cohere ou règles)
  recommend.py   filtres, score, raisons
  api.py         FastAPI : /api/recommend, /api/phones/{id}, /api/phones/{id}/estimate, /api/model
evals/           40 demandes annotées et le script d'évaluation
web/             React + Vite (Conseiller, fiche téléphone, page du modèle)
```

## Limites

- **Licence des données** : le jeu PhoneDB repris sur Hugging Face ne déclare pas de licence. Les données ne sont
  donc pas incluses dans le dépôt : le script les télécharge.
- **Prix de lancement, pas prix actuels** : un téléphone de 2023 se vend moins cher aujourd'hui.
- **Comparaison entre marchés** : les prix chinois ou indiens n'incluent pas les mêmes taxes que les prix européens.
  Le modèle les transpose au marché européen, ce qui reste une estimation (marquée « ≈ »).
- **Certains téléphones ne sont pas vendus en France** : la fiche indique le marché de lancement.
- **Notes calculées à partir des fiches techniques**, sans mesure en laboratoire : un capteur de 200 Mpx ne garantit
  pas de meilleures photos.
- **Taux de change figés** (moyenne 2024), et une évaluation du besoin annotée par une seule personne, l'auteur.
