import logging
import traceback
import random
import asyncio
from datetime import datetime, timedelta

from fastapi import FastAPI, Depends, BackgroundTasks, Body, HTTPException
from sqlalchemy.orm import Session
from backend.database import SessionLocal, engine, Base, ensure_company_value_column
from backend.models import Product, Machine, SalesHistory, FinancialStatus, DecisionIA, ScenarioTest, Forecast
from backend.agents.stock_agent import check_stock
from backend.agents.prediction_agent import predict_demand
from backend.agents.maintenance_agent import predict_maintenance
from backend.agents.financial_agent import evaluate_financial_health
from backend.agents.production_agent import decide_production
from backend.seed_data import seed_database

# Création des tables
Base.metadata.create_all(bind=engine)
ensure_company_value_column()

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Intelligence Artificielle de Gestion d'Entreprise")

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "Backend FastAPI actif"}

@app.get("/")
def root():
    return {
        "message": "Bienvenue dans l'API de gestion d'entreprise.",
        "info": "Utilisez /system-status pour vérifier l'état ou exécutez backend/seed_data.py pour initialiser la base de données.",
        "endpoints": ["/system-status", "/initialize", "/automatic-maintenance", "/simulate-sales", "/simulate-maintenance", "/produce", "/produce-big-order", "/run-automatic-cycle", "/start-automatic-management", "/automation-status", "/stop-automation", "/scenarios", "/evaluate-scenario/{id}", "/decisions", "/forecast-30-days"]
    }

@app.post("/initialize")
def initialize_system():
    seed_database()
    return {"message": "Base de données initialisée avec succès."}

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_primary_resources(db: Session):
    product = db.query(Product).first()
    machine = db.query(Machine).first()
    finance = db.query(FinancialStatus).order_by(FinancialStatus.id.desc()).first()
    sales_data = db.query(SalesHistory).filter(SalesHistory.product_id == product.id).all() if product else []
    return product, machine, finance, sales_data

def ensure_system_initialized(product, machine, finance):
    if not product or not machine or not finance:
        raise HTTPException(status_code=400, detail="Système non initialisé. Veuillez exécuter /initialize d'abord.")

def validate_positive_quantity(quantity: int, field: str = "quantity"):
    if quantity is None or quantity <= 0:
        raise HTTPException(status_code=400, detail=f"{field} doit être un entier positif.")
    return quantity


def compute_risk_score(stock: int, demand: int, health: float, cash: float, production_cost: float):
    score = 0
    if stock < demand:
        score += 30
    elif stock < demand * 1.5:
        score += 15
    if health < 40:
        score += 40
    elif health < 70:
        score += 20
    if cash < production_cost * 50:
        score += 25
    elif cash < production_cost * 100:
        score += 10
    return min(score, 100)


def sentinel_ai_decision(stock: int, demand: int, health: float, cash: float, production_cost: float):
    if health < 50:
        return "MAINTENANCE_URGENTE", "Santé machine critique - déclencher maintenance immédiate."
    if stock < demand:
        return "ACCELERER_PRODUCTION", "Stock inférieur à la demande prévue - augmenter la production."
    if stock > demand * 2:
        return "REDUIRE_PRODUCTION", "Surstock important détecté - ralentir la production."
    if cash < production_cost * 50:
        return "CONSERVER_CAPITAL", "Liquidités basses - prioriser la conservation de cash."
    return "MAINTIEN", "Maintenir la stratégie actuelle."


def record_ia_decision(db: Session, cycle: int, decision: str, reason: str, score_risk: float, cash_impact: float = 0.0):
    record = DecisionIA(
        cycle=cycle,
        decision=decision,
        raison=reason,
        score_risque=score_risk,
        cash_impact=cash_impact,
        timestamp=datetime.utcnow()
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def produce_units(quantity: int, db: Session):
    product, machine, finance, _ = get_primary_resources(db)
    ensure_system_initialized(product, machine, finance)
    validate_positive_quantity(quantity)

    cost = quantity * product.production_cost
    if finance.cash_reserve < cost:
        raise HTTPException(status_code=400, detail="Fonds insuffisants pour lancer la production.")

    finance.cash_reserve -= cost
    product.stock_level += quantity
    machine.operating_hours += quantity * 0.5
    machine.health_score = max(0.0, machine.health_score - quantity * 0.05)
    db.commit()
    db.refresh(product)
    db.refresh(machine)
    db.refresh(finance)

    return {
        "message": f"Production de {quantity} unités réussie.",
        "quantity": quantity,
        "new_stock_level": product.stock_level,
        "remaining_cash": finance.cash_reserve,
        "machine_health": machine.health_score
    }

@app.get("/system-status")
def get_system_status(db: Session = Depends(get_db)):
    """
    Agent Coordinateur :
    Récupère les informations des différents agents et synthétise une décision globale.
    """
    try:
        # Pour la démo, on prend le premier élément de chaque table
        product = db.query(Product).first()
        machine = db.query(Machine).first()
        finance = db.query(FinancialStatus).order_by(FinancialStatus.id.desc()).first()
        sales_data = db.query(SalesHistory).filter(SalesHistory.product_id == product.id).all() if product else []

        if not product or not machine or not finance:
            return {"error": "Système non initialisé. Veuillez exécuter le script seed_data.py"}

        # Exécution des sous-agents
        stock_report = check_stock(product)
        prediction_report = predict_demand(sales_data)
        maintenance_report = predict_maintenance(machine)
        finance_report = evaluate_financial_health(finance)

        # Calcul de profit selon Profit = Revenu - Coût total
        total_revenue = sum(s.quantity_sold * product.selling_price for s in sales_data)
        total_cost = sum(s.quantity_sold * product.production_cost for s in sales_data)
        profit = total_revenue - total_cost

        # Décision autonome du système basé sur l'IA de coordination
        sentinel_decision, sentinel_reason = sentinel_ai_decision(
            stock=product.stock_level,
            demand=prediction_report.get("predicted_demand", 0),
            health=machine.health_score,
            cash=finance.cash_reserve,
            production_cost=product.production_cost
        )
        sentinel_score = compute_risk_score(
            stock=product.stock_level,
            demand=prediction_report.get("predicted_demand", 0),
            health=machine.health_score,
            cash=finance.cash_reserve,
            production_cost=product.production_cost
        )
        sentinel_record = record_ia_decision(
            db=db,
            cycle=0,
            decision=sentinel_decision,
            reason=sentinel_reason,
            score_risk=sentinel_score,
            cash_impact=0.0
        )

        # Évaluation globale danger / normal
        system_status = "normal"
        if maintenance_report.get("risk_level") == "Critique" or stock_report["current_stock"] < 50 or finance.cash_reserve < product.production_cost * 50:
            system_status = "danger"

        # Prévision de production sur 20 jours (marge 40-100 pièces/jour)
        forecast_daily = max(40, min(prediction_report.get("predicted_demand", 50), 100))
        production_forecast = {
            "daily_target": int(forecast_daily),
            "horizon_days": 20,
            "total_20_days": int(forecast_daily * 20),
            "range_per_day": "40-100",
            "forecast_30_days": prediction_report.get("forecast_30_days", [forecast_daily] * 30)
        }

        # Actions automatiques initiales
        automatic_actions = []

        # Maintenance automatique si nécessaire
        if maintenance_report.get("maintenance_recommended", False):
            try:
                machine.operating_hours = 0
                machine.health_score = 100
                machine.last_maintenance = datetime.utcnow()
                db.commit()
                automatic_actions.append({
                    "type": "maintenance_automatique",
                    "message": "🚨 Maintenance automatique exécutée - Machine réparée.",
                    "timestamp": datetime.utcnow().isoformat()
                })
                # Rechercher à nouveau l'état de la machine après maintenance
                db.refresh(machine)
                maintenance_report = predict_maintenance(machine)
            except Exception as e:
                automatic_actions.append({
                    "type": "erreur_maintenance",
                    "message": f"Erreur lors de la maintenance automatique: {str(e)}"
                })

        # Production automatique si stock inférieur à 200
        if stock_report["current_stock"] < 200:
            # Logique spéciale : si stock très bas (< 50), compter jusqu'à 10 et produire 100
            if stock_report["current_stock"] < 50:
                # Vérifier si on a déjà un compteur en cours
                counter_file = "production_counter.txt"
                try:
                    with open(counter_file, "r") as f:
                        counter = int(f.read().strip())
                except:
                    counter = 0
                
                counter += 1
                
                if counter >= 10:
                    # Produire 100 unités automatiquement
                    production_result = produce_goods(quantity=100, db=db)
                    if "message" in production_result:
                        automatic_actions.append({
                            "type": "production_urgence",
                            "message": f"🚨 PRODUCTION D'URGENCE : Stock très bas détecté - Production automatique de 100 unités après comptage.",
                            "result": production_result,
                            "timestamp": datetime.utcnow().isoformat()
                        })
                        # Reset counter après production
                        counter = 0
                    else:
                        automatic_actions.append({
                            "type": "erreur_production_urgence",
                            "message": f"Échec production urgence: {production_result.get('error', 'Erreur inconnue')}",
                            "timestamp": datetime.utcnow().isoformat()
                        })
                
                # Sauvegarder le compteur
                with open(counter_file, "w") as f:
                    f.write(str(counter))
                
                automatic_actions.append({
                    "type": "compteur_stock_bas",
                    "message": f"📊 Stock très bas détecté - Compteur: {counter}/10 avant production automatique de 100 unités.",
                    "timestamp": datetime.utcnow().isoformat()
                })
            else:
                # Production normale selon la logique existante
                production_decision = decide_production(
                    stock_report=stock_report,
                    prediction_report=prediction_report,
                    maintenance_report=maintenance_report,
                    finance_report=finance_report
                )
                
                if production_decision["status"]:
                    production_quantity = production_decision["production_planning"]["optimal_quantity"]
                    if production_quantity > 0:
                        production_result = produce_goods(quantity=production_quantity, db=db)
                        if "message" in production_result:
                            automatic_actions.append({
                                "type": "production_automatique",
                                "message": f"🏭 Production automatique lancée: {production_quantity} unités (Demande prévue: {prediction_report['predicted_demand']}, Stock sécurité: 100).",
                                "result": production_result,
                                "timestamp": datetime.utcnow().isoformat()
                            })
                        else:
                            automatic_actions.append({
                                "type": "erreur_production",
                                "message": f"Production automatique échouée: {production_result.get('error', 'Erreur inconnue')}",
                                "timestamp": datetime.utcnow().isoformat()
                            })

            # Recalculer les rapports après production
            db.refresh(product)
            db.refresh(machine)
            db.refresh(finance)
            stock_report = check_stock(product)
            prediction_report = predict_demand(sales_data)
            maintenance_report = predict_maintenance(machine)
            finance_report = evaluate_financial_health(finance)

        # Décision finale par l'Agent de Production
        production_decision = decide_production(
            stock_report=stock_report,
            prediction_report=prediction_report,
            maintenance_report=maintenance_report,
            finance_report=finance_report
        )

        return {
            "system_status": system_status,
            "stock_agent": stock_report,
            "prediction_agent": prediction_report,
            "maintenance_agent": maintenance_report,
            "financial_agent": finance_report,
            "production_forecast": production_forecast,
            "coordinator_agent": production_decision,
            "sentinel_decision": {
                "decision": sentinel_decision,
                "reason": sentinel_reason,
                "risk_score": sentinel_score,
                "record_id": sentinel_record.id
            },
            "profit": {
                "total_revenue": total_revenue,
                "total_cost": total_cost,
                "profit": profit
            },
            "automatic_actions": automatic_actions
        }
    except Exception as exc:
        logging.exception('Erreur interne dans /system-status')
        raise HTTPException(status_code=500, detail=f"Erreur interne /system-status: {exc}")

@app.post("/simulate-sales")
def simulate_sales(quantity: int = Body(..., embed=True), db: Session = Depends(get_db)):
    validate_positive_quantity(quantity, "quantity")
    product, machine, finance, _ = get_primary_resources(db)
    ensure_system_initialized(product, machine, finance)

    if product.stock_level <= 100:
        raise HTTPException(
            status_code=400,
            detail=f"Stock insuffisant pour les ventes. Stock actuel: {product.stock_level} unités. Minimum requis: 101 unités."
        )

    if product.stock_level < quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Stock insuffisant. Demandé: {quantity}, Disponible: {product.stock_level}"
        )

    product.stock_level -= quantity
    revenue = quantity * product.selling_price
    finance.cash_reserve += revenue
    company_value_increase = revenue * 0.05
    finance.company_value += company_value_increase

    new_sale = SalesHistory(product_id=product.id, quantity_sold=quantity, sale_date=datetime.utcnow())
    db.add(new_sale)
    db.commit()
    db.refresh(product)
    db.refresh(finance)

    return {
        "message": f"Vente simulée de {quantity} unités.",
        "revenue": revenue,
        "company_value_increase": company_value_increase,
        "new_company_value": finance.company_value,
        "current_stock": product.stock_level
    }

@app.post("/simulate-maintenance")
def simulate_maintenance(db: Session = Depends(get_db)):
    machine = db.query(Machine).first()
    if machine:
        machine.operating_hours = 0
        machine.health_score = 100
        machine.last_maintenance = datetime.utcnow()
        db.commit()
        return {"message": "Maintenance effectuée. Machine réinitialisée."}
    return {"error": "Aucune machine."}

@app.post("/automatic-maintenance")
def automatic_maintenance(db: Session = Depends(get_db)):
    """
    Maintenance automatique déclenchée quand la santé machine < 40%
    """
    machine = db.query(Machine).first()
    if machine:
        # Maintenance automatique forcée
        machine.operating_hours = 0
        machine.health_score = 100
        machine.last_maintenance = datetime.utcnow()
        db.commit()
        return {
            "message": "🚨 MAINTENANCE AUTOMATIQUE EXÉCUTÉE - Machine réparée d'urgence!",
            "action": "Maintenance automatique déclenchée",
            "timestamp": datetime.utcnow().isoformat()
        }
    return {"error": "Aucune machine trouvée pour maintenance automatique."}

@app.post("/inject-capital")
def inject_capital(amount: float = 50000.0, db: Session = Depends(get_db)):
    return {"error": "Injection de capital externe désactivée. Le capital dépend uniquement des ventes."}

@app.post("/produce")
def produce_goods(quantity: int = Body(..., embed=True), db: Session = Depends(get_db)):
    try:
        return produce_units(quantity=quantity, db=db)
    except HTTPException as exc:
        raise exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/produce-big-order")
def produce_big_order(quantity: int = Body(..., embed=True), db: Session = Depends(get_db)):
    result = produce_units(quantity=quantity, db=db)
    result["order_type"] = "big_order"
    return result

@app.post("/run-automatic-cycle")
def run_automatic_cycle(db: Session = Depends(get_db)):
    """
    Système de Gestion Automatique Intelligent Avancé :
    Analyse complète du système et prend des décisions stratégiques optimales
    """
    product = db.query(Product).first()
    machine = db.query(Machine).first()
    finance = db.query(FinancialStatus).order_by(FinancialStatus.id.desc()).first()
    sales_data = db.query(SalesHistory).filter(SalesHistory.product_id == product.id).all() if product else []

    if not product or not machine or not finance:
        return {"error": "Système non initialisé. Veuillez exécuter /initialize d'abord."}

    # === PHASE 1: ANALYSE INTELLIGENTE DU SYSTÈME ===
    analysis = perform_system_analysis(db, product, machine, finance, sales_data)

    # === PHASE 2: PRIORISATION DES ACTIONS ===
    action_priorities = prioritize_actions(analysis)

    # === PHASE 3: EXÉCUTION DES ACTIONS STRATÉGIQUES ===
    execution_results = execute_strategic_actions(db, action_priorities, analysis)

    # === PHASE 4: OPTIMISATION CONTINUE ===
    optimization_results = perform_continuous_optimization(db, analysis, execution_results)

    # === PHASE 5: RAPPORT FINAL ===
    final_report = generate_automation_report(analysis, execution_results, optimization_results)

    return final_report

@app.get("/forecast-30-days")
def get_30_day_forecast(db: Session = Depends(get_db)):
    """
    Génère des prévisions de demande sur 30 jours en utilisant régression linéaire et lissage exponentiel
    """
    product = db.query(Product).first()
    if not product:
        return {"error": "Aucun produit trouvé"}

    sales_data = db.query(SalesHistory).filter(SalesHistory.product_id == product.id).all()
    prediction_report = predict_demand(sales_data)

    # Créer des objets Forecast pour persister les prévisions
    base_date = datetime.utcnow()
    forecasts = []

    for i, demand in enumerate(prediction_report.get("forecast_30_days", [])):
        forecast_date = base_date + timedelta(days=i)
        forecast = Forecast(
            product_id=product.id,
            forecast_date=forecast_date,
            predicted_demand=demand,
            confidence=prediction_report.get("confidence", "Medium"),
            model_name="Régression Linéaire + Lissage Exponentiel"
        )
        forecasts.append(forecast)

    # Sauvegarder en base
    db.add_all(forecasts)
    db.commit()

    return {
        "product_id": product.id,
        "product_name": product.name,
        "forecast_period": "30 jours",
        "method": "Régression Linéaire + Lissage Exponentiel",
        "confidence": prediction_report.get("confidence", "Medium"),
        "daily_forecasts": [
            {
                "day": i + 1,
                "date": (base_date + timedelta(days=i)).strftime("%Y-%m-%d"),
                "predicted_demand": demand,
                "forecast_id": forecasts[i].id if i < len(forecasts) else None
            }
            for i, demand in enumerate(prediction_report.get("forecast_30_days", []))
        ],
        "total_predicted": sum(prediction_report.get("forecast_30_days", [])),
        "average_daily": round(sum(prediction_report.get("forecast_30_days", [])) / 30, 1)
    }

@app.get("/scenarios")
def list_scenarios(db: Session = Depends(get_db)):
    scenarios = db.query(ScenarioTest).all()
    return {
        "scenarios": [
            {
                "id": scenario.id,
                "nom_scenario": scenario.nom_scenario,
                "stock": scenario.stock,
                "demande": scenario.demande,
                "sante_machine": scenario.sante_machine,
                "cash": scenario.cash,
                "energie": scenario.energie,
                "resultat_attendu": scenario.resultat_attendu
            }
            for scenario in scenarios
        ]
    }

@app.get("/evaluate-scenario/{scenario_id}")
def evaluate_scenario(scenario_id: int, db: Session = Depends(get_db)):
    scenario = db.query(ScenarioTest).filter(ScenarioTest.id == scenario_id).first()
    if not scenario:
        raise HTTPException(status_code=404, detail="Scénario non trouvé.")

    product = db.query(Product).first()
    production_cost = product.production_cost if product else 5.0

    decision, reason = sentinel_ai_decision(
        stock=scenario.stock,
        demand=scenario.demande,
        health=scenario.sante_machine,
        cash=scenario.cash,
        production_cost=production_cost
    )
    score = compute_risk_score(
        stock=scenario.stock,
        demand=scenario.demande,
        health=scenario.sante_machine,
        cash=scenario.cash,
        production_cost=production_cost
    )
    return {
        "scenario": {
            "id": scenario.id,
            "nom_scenario": scenario.nom_scenario,
            "stock": scenario.stock,
            "demande": scenario.demande,
            "sante_machine": scenario.sante_machine,
            "cash": scenario.cash,
            "energie": scenario.energie,
            "resultat_attendu": scenario.resultat_attendu
        },
        "evaluation": {
            "decision": decision,
            "reason": reason,
            "risk_score": score
        }
    }

@app.get("/decisions")
def list_decisions(limit: int = 50, db: Session = Depends(get_db)):
    records = db.query(DecisionIA).order_by(DecisionIA.timestamp.desc()).limit(limit).all()
    return {
        "decisions": [
            {
                "cycle": record.cycle,
                "decision": record.decision,
                "raison": record.raison,
                "score_risque": record.score_risque,
                "cash_impact": record.cash_impact,
                "timestamp": record.timestamp.isoformat()
            }
            for record in records
        ]
    }

def perform_system_analysis(db: Session, product, machine, finance, sales_data):
    """Analyse complète et intelligente de tous les aspects du système"""
    analysis = {
        "timestamp": datetime.utcnow(),
        "system_health": {},
        "market_conditions": {},
        "financial_status": {},
        "operational_efficiency": {},
        "risk_assessment": {}
    }

    # Analyse de santé système
    stock_report = check_stock(product)
    prediction_report = predict_demand(sales_data)
    maintenance_report = predict_maintenance(machine)
    finance_report = evaluate_financial_health(finance)

    analysis["system_health"] = {
        "stock_level": stock_report["current_stock"],
        "stock_status": "critical" if stock_report["current_stock"] < 50 else "low" if stock_report["current_stock"] < 150 else "optimal",
        "machine_health": maintenance_report.get("health_score", machine.health_score),
        "machine_status": "critical" if machine.health_score < 30 else "warning" if machine.health_score < 60 else "good",
        "maintenance_needed": maintenance_report.get("maintenance_recommended", False),
        "operating_hours": machine.operating_hours
    }

    # Analyse des conditions de marché
    recent_sales = sales_data[-30:] if len(sales_data) > 30 else sales_data  # Derniers 30 jours
    avg_daily_sales = sum(s.quantity_sold for s in recent_sales) / max(len(recent_sales), 1)

    analysis["market_conditions"] = {
        "predicted_demand": prediction_report.get("predicted_demand", 0),
        "demand_trend": prediction_report.get("trend", "stable"),
        "avg_daily_sales": avg_daily_sales,
        "market_opportunity": "high" if prediction_report.get("predicted_demand", 0) > avg_daily_sales * 1.2 else "normal",
        "seasonal_factor": prediction_report.get("seasonal_factor", 1.0)
    }

    # Analyse financière
    total_revenue = sum(s.quantity_sold * product.selling_price for s in sales_data)
    total_cost = sum(s.quantity_sold * product.production_cost for s in sales_data)
    current_profit = total_revenue - total_cost

    analysis["financial_status"] = {
        "cash_reserve": finance.cash_reserve,
        "company_value": finance.company_value,
        "current_profit": current_profit,
        "profit_margin": (current_profit / total_revenue * 100) if total_revenue > 0 else 0,
        "liquidity_ratio": finance.cash_reserve / max(product.production_cost * 100, 1),  # Capacité de production
        "financial_health": finance_report.get("overall_health", "unknown")
    }

    # Analyse opérationnelle
    production_capacity = min(
        finance.cash_reserve // product.production_cost,  # Capacité financière
        (100 - machine.health_score) * 10,  # Capacité machine (plus la machine est usée, moins elle peut produire)
        500  # Capacité maximale par cycle
    )

    analysis["operational_efficiency"] = {
        "production_capacity": max(production_capacity, 0),
        "efficiency_ratio": machine.health_score / 100,
        "cost_per_unit": product.production_cost,
        "revenue_per_unit": product.selling_price,
        "profit_per_unit": product.selling_price - product.production_cost
    }

    # Évaluation des risques
    risk_factors = []
    risk_score = 0

    if stock_report["current_stock"] < 50:
        risk_factors.append("stock_critical")
        risk_score += 30
    elif stock_report["current_stock"] < 150:
        risk_factors.append("stock_low")
        risk_score += 15

    if machine.health_score < 30:
        risk_factors.append("machine_failure_imminent")
        risk_score += 40
    elif machine.health_score < 60:
        risk_factors.append("machine_wear")
        risk_score += 20

    if finance.cash_reserve < product.production_cost * 50:
        risk_factors.append("cash_flow_critical")
        risk_score += 35
    elif finance.cash_reserve < product.production_cost * 150:
        risk_factors.append("cash_flow_low")
        risk_score += 15

    if current_profit < 0:
        risk_factors.append("losses")
        risk_score += 25

    analysis["risk_assessment"] = {
        "risk_score": risk_score,
        "risk_level": "critical" if risk_score > 60 else "high" if risk_score > 30 else "medium" if risk_score > 15 else "low",
        "risk_factors": risk_factors,
        "recommended_actions": get_risk_mitigation_actions(risk_factors)
    }

    return analysis

def prioritize_actions(analysis):
    """Détermine les priorités d'action basées sur l'analyse"""
    priorities = {
        "immediate_actions": [],  # Actions critiques à exécuter immédiatement
        "high_priority": [],      # Actions importantes
        "medium_priority": [],    # Actions secondaires
        "low_priority": [],       # Actions d'optimisation
        "strategy": {}           # Stratégie globale
    }

    risk_level = analysis["risk_assessment"]["risk_level"]
    system_health = analysis["system_health"]
    market_conditions = analysis["market_conditions"]
    financial_status = analysis["financial_status"]

    # Actions immédiates (risques critiques)
    if risk_level == "critical":
        if "stock_critical" in analysis["risk_assessment"]["risk_factors"]:
            priorities["immediate_actions"].append({
                "action": "emergency_production",
                "reason": "Stock critique - production d'urgence nécessaire",
                "quantity": 100
            })
        if "machine_failure_imminent" in analysis["risk_assessment"]["risk_factors"]:
            priorities["immediate_actions"].append({
                "action": "emergency_maintenance",
                "reason": "Maintenance machine critique requise"
            })

    # Actions haute priorité
    if system_health["maintenance_needed"]:
        priorities["high_priority"].append({
            "action": "scheduled_maintenance",
            "reason": "Maintenance préventive recommandée"
        })

    if system_health["stock_status"] == "low":
        optimal_production = calculate_optimal_production(analysis)
        if optimal_production > 0:
            priorities["high_priority"].append({
                "action": "stock_replenishment",
                "reason": "Réapprovisionnement stock nécessaire",
                "quantity": optimal_production
            })

    # Actions moyenne priorité - ventes intelligentes
    if system_health["stock_status"] in ["optimal", "good"] and financial_status["liquidity_ratio"] > 0.5:
        sales_strategy = determine_sales_strategy(analysis)
        priorities["medium_priority"].append({
            "action": "strategic_sales",
            "reason": sales_strategy["reason"],
            "quantity": sales_strategy["quantity"],
            "strategy": sales_strategy["type"]
        })

    # Actions basse priorité - optimisation
    if market_conditions["market_opportunity"] == "high":
        priorities["low_priority"].append({
            "action": "market_opportunity",
            "reason": "Opportunité de marché détectée",
            "opportunity": market_conditions["predicted_demand"]
        })

    # Stratégie globale
    priorities["strategy"] = {
        "risk_management": risk_level,
        "growth_focus": "conservative" if risk_level in ["critical", "high"] else "aggressive",
        "market_approach": "defensive" if financial_status["current_profit"] < 0 else "offensive",
        "operational_focus": "maintenance" if system_health["machine_status"] == "critical" else "production"
    }

    return priorities

def execute_strategic_actions(db: Session, priorities, analysis):
    """Exécute les actions stratégiques dans l'ordre de priorité"""
    execution_results = {
        "executed_actions": [],
        "failed_actions": [],
        "system_changes": {},
        "timestamp": datetime.utcnow()
    }

    # Exécuter les actions immédiates d'abord
    for action in priorities["immediate_actions"]:
        result = execute_action(db, action, analysis)
        if result["success"]:
            execution_results["executed_actions"].append(result)
        else:
            execution_results["failed_actions"].append(result)

    # Puis les actions haute priorité
    for action in priorities["high_priority"]:
        result = execute_action(db, action, analysis)
        if result["success"]:
            execution_results["executed_actions"].append(result)
        else:
            execution_results["failed_actions"].append(result)

    # Actions moyenne priorité
    for action in priorities["medium_priority"]:
        result = execute_action(db, action, analysis)
        if result["success"]:
            execution_results["executed_actions"].append(result)
        else:
            execution_results["failed_actions"].append(result)

    # Mise à jour des changements système
    execution_results["system_changes"] = get_system_changes(db, analysis)

    return execution_results

def execute_action(db: Session, action, analysis):
    """Exécute une action spécifique"""
    action_type = action["action"]

    try:
        if action_type == "emergency_production":
            result = produce_goods(quantity=action["quantity"], db=db)
            return {
                "action": action_type,
                "success": True,
                "result": result,
                "quantity": action["quantity"],
                "reason": action["reason"]
            }

        elif action_type == "emergency_maintenance":
            result = simulate_maintenance(db=db)
            return {
                "action": action_type,
                "success": True,
                "result": result,
                "reason": action["reason"]
            }

        elif action_type == "scheduled_maintenance":
            result = automatic_maintenance(db=db)
            return {
                "action": action_type,
                "success": True,
                "result": result,
                "reason": action["reason"]
            }

        elif action_type == "stock_replenishment":
            result = produce_goods(quantity=action["quantity"], db=db)
            return {
                "action": action_type,
                "success": True,
                "result": result,
                "quantity": action["quantity"],
                "reason": action["reason"]
            }

        elif action_type == "strategic_sales":
            result = simulate_sales(quantity=action["quantity"], db=db)
            return {
                "action": action_type,
                "success": "message" in result,
                "result": result,
                "quantity": action["quantity"],
                "strategy": action.get("strategy", "standard"),
                "reason": action["reason"]
            }

        else:
            return {
                "action": action_type,
                "success": False,
                "error": f"Action non reconnue: {action_type}",
                "reason": action.get("reason", "Unknown")
            }

    except Exception as e:
        return {
            "action": action_type,
            "success": False,
            "error": str(e),
            "reason": action.get("reason", "Unknown")
        }

def perform_continuous_optimization(db: Session, analysis, execution_results):
    """Optimisation continue basée sur les résultats d'exécution"""
    optimization_results = {
        "performance_metrics": {},
        "recommendations": [],
        "next_cycle_adjustments": {}
    }

    # Calculer les métriques de performance
    executed_count = len(execution_results["executed_actions"])
    failed_count = len(execution_results["failed_actions"])
    success_rate = executed_count / max(executed_count + failed_count, 1) * 100

    optimization_results["performance_metrics"] = {
        "actions_executed": executed_count,
        "actions_failed": failed_count,
        "success_rate": success_rate,
        "system_improvement": calculate_system_improvement(analysis, execution_results["system_changes"])
    }

    # Générer des recommandations
    if success_rate < 70:
        optimization_results["recommendations"].append({
            "type": "process_optimization",
            "priority": "high",
            "message": "Taux de succès des actions faible - révision des seuils de décision recommandée"
        })

    if analysis["risk_assessment"]["risk_score"] > 40:
        optimization_results["recommendations"].append({
            "type": "risk_mitigation",
            "priority": "high",
            "message": "Niveau de risque élevé - stratégie plus conservatrice recommandée"
        })

    # Ajustements pour le prochain cycle
    optimization_results["next_cycle_adjustments"] = {
        "risk_threshold_adjustment": 0.9 if success_rate > 90 else 1.1,
        "production_multiplier": 1.05 if analysis["market_conditions"]["market_opportunity"] == "high" else 0.95,
        "sales_aggressiveness": "increase" if analysis["financial_status"]["current_profit"] > 0 else "decrease"
    }

    return optimization_results

def generate_automation_report(analysis, execution_results, optimization_results):
    """Génère un rapport complet du cycle automatique"""
    return {
        "message": "Cycle automatique intelligent terminé avec succès",
        "analysis_summary": {
            "risk_level": analysis["risk_assessment"]["risk_level"],
            "system_health": analysis["system_health"]["machine_status"],
            "market_opportunity": analysis["market_conditions"]["market_opportunity"],
            "financial_health": analysis["financial_status"]["financial_health"]
        },
        "execution_summary": {
            "actions_executed": len(execution_results["executed_actions"]),
            "actions_failed": len(execution_results["failed_actions"]),
            "success_rate": len(execution_results["executed_actions"]) / max(len(execution_results["executed_actions"]) + len(execution_results["failed_actions"]), 1) * 100
        },
        "system_changes": execution_results["system_changes"],
        "optimization_insights": optimization_results["recommendations"],
        "next_cycle_strategy": optimization_results["next_cycle_adjustments"],
        "detailed_actions": execution_results["executed_actions"],
        "timestamp": analysis["timestamp"].isoformat(),
        "ai_decision_summary": f"""
        🤖 Décision IA : {len(execution_results['executed_actions'])} actions exécutées avec un taux de succès de {len(execution_results['executed_actions']) / max(len(execution_results['executed_actions']) + len(execution_results['failed_actions']), 1) * 100:.1f}%.
        Stratégie adoptée : {analysis['risk_assessment']['risk_level']} risk management avec focus {analysis['operational_efficiency']['efficiency_ratio']:.1f} efficiency ratio.
        """
    }

# Fonctions utilitaires pour l'analyse intelligente

def get_risk_mitigation_actions(risk_factors):
    """Détermine les actions de mitigation des risques"""
    actions = []
    for factor in risk_factors:
        if factor == "stock_critical":
            actions.append("Augmenter la production d'urgence")
        elif factor == "machine_failure_imminent":
            actions.append("Maintenance immédiate requise")
        elif factor == "cash_flow_critical":
            actions.append("Réduire les ventes ou optimiser les coûts")
    return actions

def calculate_optimal_production(analysis):
    """Calcule la quantité optimale de production"""
    predicted_demand = analysis["market_conditions"]["predicted_demand"]
    current_stock = analysis["system_health"]["stock_level"]
    safety_stock = 100
    machine_efficiency = analysis["operational_efficiency"]["efficiency_ratio"]

    optimal_quantity = max(0, predicted_demand + safety_stock - current_stock)
    adjusted_quantity = int(optimal_quantity * machine_efficiency)

    # Limiter entre 50 et 300 unités
    return max(50, min(adjusted_quantity, 300))

def determine_sales_strategy(analysis):
    """Détermine la stratégie de ventes optimale"""
    stock_level = analysis["system_health"]["stock_level"]
    predicted_demand = analysis["market_conditions"]["predicted_demand"]
    financial_health = analysis["financial_status"]["liquidity_ratio"]

    if stock_level > 300 and financial_health > 1.0:
        # Ventes agressives si stock élevé et trésorerie bonne
        quantity = min(int(predicted_demand * 1.2), stock_level - 100)
        return {
            "type": "aggressive",
            "quantity": max(20, quantity),
            "reason": "Stock élevé et trésorerie solide - opportunité de ventes agressives"
        }
    elif stock_level > 200:
        # Ventes normales
        quantity = min(int(predicted_demand * 0.9), stock_level - 100)
        return {
            "type": "standard",
            "quantity": max(10, quantity),
            "reason": "Conditions normales - ventes standard optimisées"
        }
    else:
        # Ventes conservatrices
        quantity = min(30, max(5, stock_level - 110))
        return {
            "type": "conservative",
            "quantity": quantity,
            "reason": "Stock limité - ventes conservatrices pour préserver l'inventaire"
        }

def calculate_system_improvement(original_analysis, system_changes):
    """Calcule l'amélioration du système après les actions"""
    improvement = 0

    if "stock_level" in system_changes:
        stock_change = system_changes["stock_level"] - original_analysis["system_health"]["stock_level"]
        improvement += stock_change * 0.1  # +0.1 point par unité de stock

    if "machine_health" in system_changes:
        health_change = system_changes["machine_health"] - original_analysis["system_health"]["machine_health"]
        improvement += health_change * 0.5  # +0.5 point par point de santé

    if "cash_reserve" in system_changes:
        cash_change = system_changes["cash_reserve"] - original_analysis["financial_status"]["cash_reserve"]
        improvement += cash_change * 0.001  # +0.001 point par euro

    return improvement

def get_system_changes(db: Session, original_analysis):
    """Obtient les changements du système après exécution"""
    product = db.query(Product).first()
    machine = db.query(Machine).first()
    finance = db.query(FinancialStatus).order_by(FinancialStatus.id.desc()).first()

    return {
        "stock_level": product.stock_level if product else 0,
        "machine_health": machine.health_score if machine else 0,
        "cash_reserve": finance.cash_reserve if finance else 0,
        "company_value": finance.company_value if finance else 0
    }

@app.post("/start-automatic-management")
def start_automatic_management(
    background_tasks: BackgroundTasks,
    cycles: int = Body(10, embed=True),
    interval_seconds: int = Body(30, embed=True),
    adaptive_mode: bool = Body(True, embed=True)
):
    """
    Lance la gestion automatique intelligente avec plusieurs cycles
    cycles: nombre de cycles à exécuter (défaut: 10)
    interval_seconds: intervalle entre les cycles en secondes (défaut: 30)
    adaptive_mode: si True, ajuste automatiquement les paramètres selon les performances
    """
    if automation_status["is_running"]:
        raise HTTPException(status_code=409, detail="Une automatisation est déjà en cours.")

    update_automation_status(cycle_num=0, is_running=True)
    automation_status["total_cycles"] = cycles
    automation_status["performance_history"] = []
    automation_status["adaptation_factors"] = {
        "risk_threshold": 1.0,
        "production_multiplier": 1.0,
        "sales_aggressiveness": 1.0,
        "interval_adjustment": 1.0
    }

    background_tasks.add_task(run_intelligent_automation, cycles, interval_seconds, adaptive_mode)
    return {
        "message": f"🤖 Gestion automatique intelligente lancée pour {cycles} cycles avec un intervalle de {interval_seconds} secondes",
        "status": "running",
        "mode": "adaptive" if adaptive_mode else "fixed",
        "estimated_duration": cycles * interval_seconds,
        "features": [
            "Analyse intelligente du système",
            "Priorisation stratégique des actions",
            "Gestion adaptative des risques",
            "Optimisation continue des performances",
            "Apprentissage automatique des patterns"
        ]
    }

async def run_intelligent_automation(cycles: int, interval_seconds: int, adaptive_mode: bool):
    """Système d'automatisation intelligente avec apprentissage adaptatif"""
    global automation_status
    
    # Initialiser le statut
    update_automation_status(cycle_num=0, is_running=True)
    automation_status["total_cycles"] = cycles
    automation_status["performance_history"] = []
    
    performance_history = []
    adaptation_factors = {
        "risk_threshold": 1.0,
        "production_multiplier": 1.0,
        "sales_aggressiveness": 1.0,
        "interval_adjustment": 1.0
    }

    for cycle in range(cycles):
        # Vérifier si l'automatisation doit s'arrêter
        if not automation_status["is_running"]:
            print("🛑 Automatisation arrêtée par l'utilisateur")
            break
            
        cycle_start = datetime.utcnow()
        update_automation_status(cycle_num=cycle + 1)

        # Créer une nouvelle session DB pour chaque cycle
        db = SessionLocal()
        try:
            # Appliquer les facteurs d'adaptation si mode adaptatif
            if adaptive_mode and cycle > 0:
                apply_adaptation_factors(db, adaptation_factors)

            # Exécuter un cycle automatique intelligent
            cycle_result = run_automatic_cycle_sync(db)

            # Analyser les performances du cycle
            cycle_performance = analyze_cycle_performance(cycle_result)
            performance_history.append(cycle_performance)
            update_automation_status(performance=cycle_performance)

            # Adapter les facteurs pour le prochain cycle si mode adaptatif
            if adaptive_mode and cycle < cycles - 1:
                adaptation_factors = adapt_strategy(performance_history, adaptation_factors)
                automation_status["adaptation_factors"] = adaptation_factors.copy()

            success_rate = cycle_performance.get("success_rate", 0)
            actions_count = cycle_performance.get("actions_executed", 0)

            print(f"🤖 Cycle {cycle + 1}/{cycles} terminé: {actions_count} actions, {success_rate:.1f}% succès")

            # Rapport détaillé tous les 5 cycles
            if (cycle + 1) % 5 == 0:
                avg_recent = sum(p.get('success_rate', 0) for p in performance_history[-5:])/5
                print(f"📊 Performance cumulée: {avg_recent:.1f}% succès moyen (5 derniers cycles)")

        except Exception as e:
            print(f"❌ Erreur cycle {cycle + 1}: {str(e)}")
            # En cas d'erreur, réduire l'agressivité pour les prochains cycles
            if adaptive_mode:
                adaptation_factors["risk_threshold"] *= 1.2
                adaptation_factors["sales_aggressiveness"] *= 0.8
        finally:
            db.close()

        # Calculer l'intervalle ajusté
        adjusted_interval = interval_seconds * adaptation_factors["interval_adjustment"]
        adjusted_interval = max(5, min(adjusted_interval, 300))  # Limiter entre 5s et 5min

        # Attendre l'intervalle ajusté avant le prochain cycle
        if cycle < cycles - 1 and automation_status["is_running"]:
            await asyncio.sleep(adjusted_interval)

    # Finaliser le statut
    update_automation_status(is_running=False)
    
    # Rapport final
    final_performance = {
        "total_cycles": cycle + 1,  # cycle est 0-indexé
        "average_success_rate": sum(p.get("success_rate", 0) for p in performance_history) / max(len(performance_history), 1),
        "total_actions": sum(p.get("actions_executed", 0) for p in performance_history),
        "adaptation_factors": adaptation_factors,
        "completion_time": (datetime.utcnow() - automation_status["start_time"]).total_seconds() if automation_status["start_time"] else 0
    }

    print(f"🎯 Automatisation terminée: {final_performance['average_success_rate']:.1f}% taux de succès moyen, {final_performance['total_actions']} actions exécutées")

def run_automatic_cycle_sync(db: Session):
    """Version synchrone du cycle automatique intelligent pour l'arrière-plan"""
    product = db.query(Product).first()
    machine = db.query(Machine).first()
    finance = db.query(FinancialStatus).order_by(FinancialStatus.id.desc()).first()
    sales_data = db.query(SalesHistory).filter(SalesHistory.product_id == product.id).all() if product else []

    if not product or not machine or not finance:
        return {"error": "Système non initialisé"}

    # === PHASE 1: ANALYSE INTELLIGENTE ===
    analysis = perform_system_analysis(db, product, machine, finance, sales_data)

    # === PHASE 2: PRIORISATION ===
    action_priorities = prioritize_actions(analysis)

    # === PHASE 3: EXÉCUTION ===
    execution_results = execute_strategic_actions(db, action_priorities, analysis)

    # === PHASE 4: OPTIMISATION ===
    optimization_results = perform_continuous_optimization(db, analysis, execution_results)

    # === PHASE 5: RAPPORT ===
    return generate_automation_report(analysis, execution_results, optimization_results)

def analyze_cycle_performance(cycle_result):
    """Analyse les performances d'un cycle"""
    return {
        "timestamp": datetime.utcnow(),
        "success_rate": cycle_result.get("execution_summary", {}).get("success_rate", 0),
        "actions_executed": cycle_result.get("execution_summary", {}).get("actions_executed", 0),
        "risk_level": cycle_result.get("analysis_summary", {}).get("risk_level", "unknown"),
        "system_improvement": cycle_result.get("system_changes", {}).get("improvement", 0)
    }

def adapt_strategy(performance_history, current_factors):
    """Adapte la stratégie basée sur l'historique des performances"""
    recent_cycles = performance_history[-3:]  # Analyser les 3 derniers cycles
    avg_success_rate = sum(c.get("success_rate", 0) for c in recent_cycles) / max(len(recent_cycles), 1)

    new_factors = current_factors.copy()

    if avg_success_rate > 85:
        # Performance excellente - devenir plus agressif
        new_factors["risk_threshold"] *= 0.95
        new_factors["production_multiplier"] *= 1.05
        new_factors["sales_aggressiveness"] *= 1.1
        new_factors["interval_adjustment"] *= 0.9  # Réduire l'intervalle
    elif avg_success_rate > 70:
        # Bonne performance - maintenir avec ajustements mineurs
        new_factors["risk_threshold"] *= 0.98
        new_factors["production_multiplier"] *= 1.02
        new_factors["sales_aggressiveness"] *= 1.05
    elif avg_success_rate < 50:
        # Mauvaise performance - devenir plus conservateur
        new_factors["risk_threshold"] *= 1.1
        new_factors["production_multiplier"] *= 0.9
        new_factors["sales_aggressiveness"] *= 0.8
        new_factors["interval_adjustment"] *= 1.2  # Augmenter l'intervalle

    # Limiter les facteurs dans des plages raisonnables
    new_factors["risk_threshold"] = max(0.5, min(new_factors["risk_threshold"], 2.0))
    new_factors["production_multiplier"] = max(0.5, min(new_factors["production_multiplier"], 2.0))
    new_factors["sales_aggressiveness"] = max(0.3, min(new_factors["sales_aggressiveness"], 2.0))
    new_factors["interval_adjustment"] = max(0.5, min(new_factors["interval_adjustment"], 2.0))

    return new_factors

def apply_adaptation_factors(db: Session, factors):
    """Applique les facteurs d'adaptation au système"""
    # Cette fonction pourrait modifier temporairement les seuils de décision
    # Pour l'instant, on stocke les facteurs dans une variable globale ou un cache
    # Dans une vraie implémentation, on pourrait les sauvegarder en DB
    global adaptation_factors_cache
    adaptation_factors_cache = factors

# Cache des facteurs d'adaptation
adaptation_factors_cache = {
    "risk_threshold": 1.0,
    "production_multiplier": 1.0,
    "sales_aggressiveness": 1.0,
    "interval_adjustment": 1.0
}

# Variable globale pour suivre l'état de l'automatisation
automation_status = {
    "is_running": False,
    "current_cycle": 0,
    "total_cycles": 0,
    "start_time": None,
    "performance_history": [],
    "adaptation_factors": adaptation_factors_cache.copy()
}

@app.get("/automation-status")
def get_automation_status():
    """Obtient l'état actuel de l'automatisation intelligente"""
    if automation_status["is_running"]:
        elapsed_time = (datetime.utcnow() - automation_status["start_time"]).total_seconds() if automation_status["start_time"] else 0
        progress = (automation_status["current_cycle"] / automation_status["total_cycles"]) * 100 if automation_status["total_cycles"] > 0 else 0
        
        return {
            "status": "running",
            "current_cycle": automation_status["current_cycle"],
            "total_cycles": automation_status["total_cycles"],
            "progress_percentage": progress,
            "elapsed_time": elapsed_time,
            "estimated_remaining": (automation_status["total_cycles"] - automation_status["current_cycle"]) * 30,  # Estimation basée sur 30s par cycle
            "performance_summary": {
                "average_success_rate": sum(p.get("success_rate", 0) for p in automation_status["performance_history"]) / max(len(automation_status["performance_history"]), 1),
                "total_actions": sum(p.get("actions_executed", 0) for p in automation_status["performance_history"])
            },
            "adaptation_factors": automation_status["adaptation_factors"]
        }
    else:
        return {
            "status": "idle",
            "message": "Aucune automatisation en cours"
        }

@app.post("/stop-automation")
def stop_automation():
    """Arrête l'automatisation en cours"""
    global automation_status
    if automation_status["is_running"]:
        automation_status["is_running"] = False
        return {
            "message": "Automatisation arrêtée",
            "cycles_completed": automation_status["current_cycle"],
            "final_performance": {
                "average_success_rate": sum(p.get("success_rate", 0) for p in automation_status["performance_history"]) / max(len(automation_status["performance_history"]), 1),
                "total_actions": sum(p.get("actions_executed", 0) for p in automation_status["performance_history"])
            }
        }
    else:
        return {"message": "Aucune automatisation en cours"}

# Fonction utilitaire pour mettre à jour le statut d'automatisation
def update_automation_status(cycle_num=None, performance=None, is_running=None):
    """Met à jour le statut global de l'automatisation"""
    global automation_status
    if cycle_num is not None:
        automation_status["current_cycle"] = cycle_num
    if performance is not None:
        automation_status["performance_history"].append(performance)
    if is_running is not None:
        automation_status["is_running"] = is_running
        automation_status["start_time"] = datetime.utcnow() if is_running else None


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
