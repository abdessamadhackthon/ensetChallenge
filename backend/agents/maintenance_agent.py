from backend.models import Machine

def predict_maintenance(machine: Machine):
    """
    Agent de Maintenance Prédictive :
    Détermine si une machine a besoin de maintenance avant de tomber en panne.
    Basé sur les heures de fonctionnement et le score de santé.
    """
    # Heuristique simple simulant un modèle prédictif:
    # La machine nécessite une maintenance si le score de santé est inférieur à 70
    # ou si elle a fonctionné plus de 400 heures depuis la dernière maintenance.
    # La maintenance automatique est activée dès que la santé tombe à 30% ou moins.
    
    maintenance_needed = machine.health_score < 70 or machine.operating_hours > 400
    automatic_maintenance_triggered = machine.health_score <= 30  # Seuil automatique modifié
    
    risk_level = "Faible"
    if automatic_maintenance_triggered or machine.operating_hours > 600:
        risk_level = "Critique"
    elif maintenance_needed:
        risk_level = "Moyen"

    alert = "Machine opérationnelle"
    if automatic_maintenance_triggered:
        alert = "🚨 MAINTENANCE AUTOMATIQUE DÉCLENCHÉE - Santé machine trop faible!"
    elif maintenance_needed:
        alert = f"Maintenance requise (Risque {risk_level})"

    return {
        "machine_id": machine.id,
        "machine_name": machine.name,
        "health_score": machine.health_score,
        "operating_hours": machine.operating_hours,
        "maintenance_recommended": maintenance_needed,
        "automatic_maintenance_triggered": automatic_maintenance_triggered,
        "risk_level": risk_level,
        "alert": alert
    }
