def decide_production(stock_report: dict, prediction_report: dict, maintenance_report: dict, finance_report: dict):
    """
    Agent de Production Intelligent - Moteur de Décision (v2)
    Gérant 3 états : OBSERVATION, ACTION, STABILISATION
    """
    # 1. PARAMÈTRES ET SEUILS
    health_score = int(maintenance_report["health_score"])
    current_stock = int(stock_report["current_stock"])
    forecasted_demand = int(prediction_report["predicted_demand"])
    safety_threshold = 100  # Seuil de sécurité
    
    target_stock = forecasted_demand + safety_threshold
    overstock_threshold = 2 * target_stock
    
    # Init variables de retour
    state = "OBSERVATION"
    decision = "RAS"
    action_type = "none"
    quantity = 0
    reason = "Le système analyse les paramètres opérationnels."

    # 2. LOGIQUE DÉCISIONNELLE (ORDRE DE PRIORITÉ)

    # PRIORITÉ 1 : MAINTENANCE (Si santé < 60%)
    if health_score < 60:
        state = "ACTION"
        decision = "MAINTENANCE"
        action_type = "maintenance"
        reason = f"Santé machine critique ({health_score}%) < 60%. Maintenance préventive immédiate."

    # PRIORITÉ 2 : PRODUCTION (Si stock < demande + seuil)
    elif current_stock < target_stock:
        # Vérification financière
        if finance_report["can_invest_in_production"]:
            state = "ACTION"
            decision = "PRODUCTION"
            action_type = "produce"
            quantity = target_stock - current_stock
            reason = f"Stock ({current_stock}) insuffisant pour couvrir la demande ({forecasted_demand}) + sécurité ({safety_threshold})."
        else:
            state = "OBSERVATION"
            decision = "ATTENTE FINANCIÈRE"
            reason = "Besoin de production détecté, mais trésorerie insuffisante."

    # PRIORITÉ 3 : STABILISATION (Si stock > 2 * (demande + seuil))
    elif current_stock > overstock_threshold:
        state = "STABILISATION"
        decision = "SURSTOCK"
        reason = f"Stock ({current_stock}) très élevé (> {overstock_threshold}). Mise en pause pour équilibrage."

    # SINON : OBSERVATION
    else:
        state = "OBSERVATION"
        decision = "RAS"
        reason = f"Système en équilibre : Stock {current_stock} optimisé pour une demande de {forecasted_demand}."

    return {
        "state": state,
        "decision": decision,
        "action_type": action_type,
        "quantity": quantity,
        "status": state == "ACTION",
        "production_planning": {
            "optimal_quantity": quantity
        },
        "reason": reason,
        "color": "green" if state == "ACTION" else ("blue" if state == "OBSERVATION" else "orange")
    }
