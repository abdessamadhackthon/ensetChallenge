from backend.models import FinancialStatus

def evaluate_financial_health(finance: FinancialStatus):
    """
    Agent Financier :
    Améliore la gestion financière et prédit le risque de faillite.
    """
    liquidity_ratio = finance.cash_reserve / (finance.liabilities if finance.liabilities > 0 else 1)
    
    # Nouveau seuil critique: budget < 50,000 €
    budget_critical = finance.cash_reserve < 50000
    
    # Heuristique pour la santé financière
    bankruptcy_risk = "Faible"
    if liquidity_ratio < 1.0 or budget_critical:
        bankruptcy_risk = "Élevé"
    elif liquidity_ratio < 1.5:
        bankruptcy_risk = "Moyen"
        
    can_invest_in_production = liquidity_ratio > 1.2 and not budget_critical

    alert = f"Risque de faillite: {bankruptcy_risk}"
    if budget_critical:
        alert = f"🚨 ALERTE BUDGÉTAIRE CRITIQUE: {finance.cash_reserve}€ < 50,000€ - Actions d'urgence requises!"

    capital = round(max(0.0, finance.company_value - finance.liabilities), 2)

    return {
        "cash_reserve": finance.cash_reserve,
        "liabilities": finance.liabilities,
        "company_value": finance.company_value,
        "capital": capital,
        "liquidity_ratio": round(liquidity_ratio, 2),
        "bankruptcy_risk": bankruptcy_risk,
        "budget_critical": budget_critical,
        "can_invest_in_production": can_invest_in_production,
        "alert": alert
    }
