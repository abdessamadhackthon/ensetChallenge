from backend.models import Product

def check_stock(product: Product):
    """
    Agent Stock :
    Vérifie l'état des stocks d'un produit. 
    Retourne True s'il faut réapprovisionner/produire.
    """
    needs_replenishment = product.stock_level < 200
    stock_optimal = 200 <= product.stock_level <= 300
    overstock_danger = product.stock_level > 300
    
    alert = "Stock optimal (200-300 unités)"
    if needs_replenishment:
        alert = "⚠️ Stock bas: production automatique requise."
    elif overstock_danger:
        alert = "🚨 DANGER: Surstock critique! Risque de pertes."

    return {
        "product_id": product.id,
        "product_name": product.name,
        "current_stock": product.stock_level,
        "reorder_point": product.reorder_point,
        "needs_replenishment": needs_replenishment,
        "stock_optimal": stock_optimal,
        "overstock_danger": overstock_danger,
        "alert": alert
    }
