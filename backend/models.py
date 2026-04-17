from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime
from backend.database import Base
from datetime import datetime

class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    stock_level = Column(Integer, default=0)
    reorder_point = Column(Integer, default=20)
    production_cost = Column(Float, default=10.0)
    selling_price = Column(Float, default=25.0)
    category = Column(String, default="Produit fini")
    sku = Column(String, index=True, default="")

class RawMaterial(Base):
    __tablename__ = "raw_materials"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    stock_level = Column(Integer, default=0)
    reorder_point = Column(Integer, default=10)
    unit_cost = Column(Float, default=1.0)
    supplier = Column(String, default="Fournisseur interne")
    lead_time_days = Column(Integer, default=7)

class StockMovement(Base):
    __tablename__ = "stock_movements"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, index=True, nullable=True)
    raw_material_id = Column(Integer, index=True, nullable=True)
    movement_type = Column(String, default="in")
    quantity = Column(Integer, default=0)
    timestamp = Column(DateTime, default=datetime.utcnow)
    source = Column(String, default="")
    destination = Column(String, default="")
    description = Column(String, default="")

class Forecast(Base):
    __tablename__ = "forecasts"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, index=True)
    forecast_date = Column(DateTime, default=datetime.utcnow)
    predicted_demand = Column(Integer, default=0)
    confidence = Column(String, default="Medium")
    model_name = Column(String, default="modèle IA")
    created_at = Column(DateTime, default=datetime.utcnow)

class ProductionOrder(Base):
    __tablename__ = "production_orders"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    scheduled_quantity = Column(Integer, default=0)
    actual_quantity = Column(Integer, default=0)
    due_date = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="pending")
    priority = Column(String, default="normal")
    notes = Column(String, default="")

class PredictionModel(Base):
    __tablename__ = "prediction_models"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    version = Column(String, default="1.0")
    model_type = Column(String, default="régression")
    accuracy = Column(Float, default=0.0)
    last_trained = Column(DateTime, default=datetime.utcnow)
    notes = Column(String, default="")

class Machine(Base):
    __tablename__ = "machines"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    operating_hours = Column(Float, default=0.0)
    last_maintenance = Column(DateTime, default=datetime.utcnow)
    health_score = Column(Float, default=100.0)  # 0 to 100, 100 is healthy
    is_active = Column(Boolean, default=True)

class SalesHistory(Base):
    __tablename__ = "sales_history"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, index=True)
    sale_date = Column(DateTime, default=datetime.utcnow)
    quantity_sold = Column(Integer, default=0)

class FinancialStatus(Base):
    __tablename__ = "financial_status"
    
    id = Column(Integer, primary_key=True, index=True)
    date = Column(DateTime, default=datetime.utcnow)
    cash_reserve = Column(Float, default=50000.0)
    liabilities = Column(Float, default=10000.0)
    company_value = Column(Float, default=100000.0)  # Valeur initiale de l'entreprise


class DecisionIA(Base):
    __tablename__ = "decisions_ia"

    id = Column(Integer, primary_key=True, index=True)
    cycle = Column(Integer, default=0)
    decision = Column(String, default="")
    raison = Column(String, default="")
    score_risque = Column(Float, default=0.0)
    cash_impact = Column(Float, default=0.0)
    timestamp = Column(DateTime, default=datetime.utcnow)


class ScenarioTest(Base):
    __tablename__ = "scenarios_test"

    id = Column(Integer, primary_key=True, index=True)
    nom_scenario = Column(String(100), index=True)
    stock = Column(Integer, default=0)
    demande = Column(Integer, default=0)
    sante_machine = Column(Float, default=100.0)
    cash = Column(Float, default=0.0)
    energie = Column(Float, default=0.0)
    resultat_attendu = Column(String(100), default="")
