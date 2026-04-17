from backend.database import SessionLocal, engine, Base
from backend.models import (
    Product,
    Machine,
    SalesHistory,
    FinancialStatus,
    ScenarioTest,
    RawMaterial,
    StockMovement,
    Forecast,
    ProductionOrder,
    PredictionModel,
)
import datetime
import random

def seed_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    
    # 1. Produit
    prod = Product(
        name="Produit Électronique Alpha",
        stock_level=120,
        reorder_point=50,
        production_cost=20.0,
        selling_price=45.0
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)

    # 2. Machine
    machine = Machine(
        name="Assembleuse Robotique T-800",
        operating_hours=380.0,
        health_score=75.0,
        last_maintenance=datetime.datetime.utcnow() - datetime.timedelta(days=30)
    )
    db.add(machine)
    
    # 3. Finance
    finance = FinancialStatus(
        cash_reserve=125000.0,
        liabilities=45000.0,
        company_value=100000.0  # Valeur initiale de l'entreprise
    )
    db.add(finance)

    # 4. Historique de "ventes" sur les 30 derniers jours pour le ML
    base_date = datetime.datetime.utcnow() - datetime.timedelta(days=30)
    for i in range(30):
        # Tendance légèrement à la hausse avec un peu de bruit
        qty = int(80 + (i * 1.5) + random.randint(-15, 15))
        sale = SalesHistory(
            product_id=prod.id,
            sale_date=base_date + datetime.timedelta(days=i),
            quantity_sold=abs(qty)
        )
        db.add(sale)

    db.commit()

    # 5. Scénarios de test pour valider tous les cas
    scenarios = [
        ScenarioTest(
            nom_scenario="SURSTOCK",
            stock=300,
            demande=20,
            sante_machine=90.0,
            cash=200000.0,
            energie=120.0,
            resultat_attendu="ralentir production"
        ),
        ScenarioTest(
            nom_scenario="PENURIE",
            stock=10,
            demande=100,
            sante_machine=85.0,
            cash=80000.0,
            energie=90.0,
            resultat_attendu="augmenter production"
        ),
        ScenarioTest(
            nom_scenario="MACHINE FATIGUEE",
            stock=120,
            demande=50,
            sante_machine=45.0,
            cash=90000.0,
            energie=100.0,
            resultat_attendu="maintenance obligatoire"
        ),
        ScenarioTest(
            nom_scenario="OPTIMUM",
            stock=100,
            demande=95,
            sante_machine=80.0,
            cash=110000.0,
            energie=95.0,
            resultat_attendu="stabilisation"
        )
    ]
    db.add_all(scenarios)
    db.commit()
    db.close()
    print("Vibration: Données d'essai générées avec succès (Produit, Machine, Finance, ML data, scénarios).")

if __name__ == "__main__":
    seed_database()
