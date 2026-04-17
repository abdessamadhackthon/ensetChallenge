from typing import List
from backend.models import SalesHistory
import pandas as pd
from sklearn.linear_model import LinearRegression
import numpy as np

def predict_demand(sales_data: List[SalesHistory]):
    """
    Agent de Prévision :
    Prédit la demande future en utilisant plusieurs méthodes :
    - Moyenne mobile (simple)
    - Lissage exponentiel
    - Régression linéaire (comme backup)
    """
    if not sales_data or len(sales_data) < 3:
        # Pas assez de données, prévision basique
        return {
            "predicted_demand": 50,
            "confidence": "Low",
            "message": "Données historiques insuffisantes",
            "methods": {
                "moving_average": None,
                "exponential_smoothing": None,
                "linear_regression": None
            },
            "forecast_30_days": [50] * 30
        }

    # Préparation des données
    df = pd.DataFrame([{
        "date": s.sale_date.timestamp(),
        "quantity": s.quantity_sold
    } for s in sales_data])
    df = df.sort_values(by="date")
    quantities = df['quantity'].values

    # Méthode 1: Moyenne mobile (3 dernières périodes)
    moving_average = None
    if len(quantities) >= 3:
        moving_average = int(np.mean(quantities[-3:]))

    # Méthode 2: Lissage exponentiel
    exponential_smoothing = None
    if len(quantities) >= 2:
        alpha = 0.3  # Coefficient de lissage (0.2 à 0.5 recommandé)
        # Initialisation avec la première valeur
        smoothed = [quantities[0]]
        for i in range(1, len(quantities)):
            smoothed_val = alpha * quantities[i] + (1 - alpha) * smoothed[-1]
            smoothed.append(smoothed_val)
        # Prévision pour la prochaine période
        exponential_smoothing = int(smoothed[-1])

    # Méthode 3: Régression linéaire (backup)
    X = np.arange(len(df)).reshape(-1, 1)
    y = df['quantity'].values
    model = LinearRegression()
    model.fit(X, y)
    next_time_index = np.array([[len(df)]])
    linear_regression = int(max(0, model.predict(next_time_index)[0]))

    # Choix de la méthode principale (priorité: moyenne mobile > lissage exponentiel > régression)
    predicted_demand = moving_average or exponential_smoothing or linear_regression
    confidence = "High" if moving_average else ("Medium" if exponential_smoothing else "Low")

    # Déterminer la méthode utilisée
    if moving_average:
        method_name = "moyenne mobile"
    elif exponential_smoothing:
        method_name = "lissage exponentiel"
    else:
        method_name = "régression linéaire"

    # Générer prévisions sur 30 jours
    forecast_30_days = generate_30_day_forecast(df, quantities, model)

    return {
        "predicted_demand": predicted_demand,
        "historical_avg": float(np.mean(quantities)),
        "confidence": confidence,
        "message": f"Prédiction générée via {method_name}.",
        "methods": {
            "moving_average": moving_average,
            "exponential_smoothing": exponential_smoothing,
            "linear_regression": linear_regression
        },
        "forecast_30_days": forecast_30_days
    }

def generate_30_day_forecast(df: pd.DataFrame, quantities: np.ndarray, linear_model: LinearRegression):
    """
    Génère des prévisions sur 30 jours en utilisant régression linéaire et lissage exponentiel
    """
    forecast_days = 30
    predictions = []

    # Utiliser le modèle de régression linéaire pour les prévisions
    base_index = len(df)

    for day in range(forecast_days):
        # Régression linéaire pour tendance
        future_index = np.array([[base_index + day]])
        linear_pred = max(0, linear_model.predict(future_index)[0])

        # Lissage exponentiel pour ajustement saisonnier
        if len(quantities) >= 7:  # Au moins une semaine de données
            # Calculer la moyenne des 7 derniers jours pour saisonnalité
            recent_avg = np.mean(quantities[-7:])
            # Facteur saisonnier basé sur les données récentes
            seasonal_factor = recent_avg / np.mean(quantities) if np.mean(quantities) > 0 else 1.0
            adjusted_pred = linear_pred * seasonal_factor
        else:
            adjusted_pred = linear_pred

        # Appliquer un lissage exponentiel sur les prédictions
        if day == 0:
            smoothed_pred = adjusted_pred
        else:
            alpha = 0.2  # Coefficient de lissage pour les prévisions
            smoothed_pred = alpha * adjusted_pred + (1 - alpha) * predictions[-1]

        # Ajouter une légère variation aléatoire pour simuler l'incertitude
        variation = np.random.normal(0, 5)  # Variation normale avec écart-type de 5
        final_pred = max(0, int(smoothed_pred + variation))

        predictions.append(final_pred)

    return predictions
