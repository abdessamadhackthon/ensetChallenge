import os
import requests
import pandas as pd
import streamlit as st
from datetime import datetime

API_ENV_URL = os.getenv("API_BASE_URL")
API_URLS = [API_ENV_URL] if API_ENV_URL else [
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:8010",
    "http://127.0.0.1:8001"
]
LOCAL_LOGO = os.path.join(os.path.dirname(__file__), "industrial_ai_logo.png.png")
SESSION = requests.Session()

st.set_page_config(
    page_title="NEURAL INDUSTRY | AGENT AUTONOME",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- CUSTOM THEME & CSS ---
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap');

    :root {
        --primary: #00f2ff;
        --secondary: #7000ff;
        --bg-dark: #0a0e14;
        --card-bg: rgba(255, 255, 255, 0.03);
        --card-border: rgba(255, 255, 255, 0.1);
        --success: #00ff88;
        --warning: #ffaa00;
        --danger: #ff4b4b;
        --observation: #00d4ff;
        --action: #00ff88;
        --stabilisation: #ffaa00;
    }

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
        background-color: var(--bg-dark);
        color: #fff;
    }

    .stApp {
        background: radial-gradient(circle at top right, #1a1f2b, #0a0e14);
    }

    .state-card {
        padding: 40px;
        border-radius: 24px;
        text-align: center;
        margin-bottom: 30px;
        border: 2px solid;
    }
    .state-OBSERVATION { border-color: var(--observation); background: rgba(0, 212, 255, 0.05); }
    .state-ACTION { border-color: var(--action); background: rgba(0, 255, 136, 0.05); animation: pulse 2s infinite; }
    .state-STABILISATION { border-color: var(--stabilisation); background: rgba(255, 170, 0, 0.05); }

    @keyframes pulse {
        0% { box-shadow: 0 0 0 0 rgba(0, 255, 136, 0.4); }
        70% { box-shadow: 0 0 0 20px rgba(0, 255, 136, 0); }
        100% { box-shadow: 0 0 0 0 rgba(0, 255, 136, 0); }
    }

    .glass-card {
        background: var(--card-bg);
        border: 1px solid var(--card-border);
        border-radius: 16px;
        padding: 24px;
        backdrop-filter: blur(10px);
    }

    .metric-box {
        text-align: center;
        padding: 20px;
        background: rgba(255,255,255,0.02);
        border-radius: 16px;
        border: 1px solid var(--card-border);
    }

    .status-badge {
        padding: 6px 16px;
        border-radius: 20px;
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        display: inline-block;
    }

    .main-title {
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(90deg, #fff, var(--primary));
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }

    #MainMenu, footer, header {visibility: hidden;}
    </style>
    """, unsafe_allow_html=True)

# --- API CORE ---
@st.cache_data(ttl=10)
def fetch_system_status(url):
    response = SESSION.get(f"{url}/system-status", timeout=10)
    response.raise_for_status()
    result = response.json()
    result["api_url"] = url
    return result


def render_status_lamp(is_danger: bool, label: str):
    color = "#ff4b4b" if is_danger else "#00ff88"
    return f'<span style="display:inline-flex; align-items:center; gap:10px; font-weight:700; color:#fff;"><span style="width:14px; height:14px; border-radius:50%; background:{color}; display:inline-block;"></span>{label}</span>'


def resolve_api_url():
    if "api_url" in st.session_state and st.session_state.api_url:
        return st.session_state.api_url

    for url in API_URLS:
        if not url:
            continue
        try:
            # Vérifier d'abord le health-check pour valider la disponibilité rapide du backend
            health_response = SESSION.get(f"{url}/health", timeout=3)
            if health_response.status_code == 200:
                st.session_state.api_url = url
                return url

            # Si /health existe mais renvoie un code non-200, vérifier /system-status ensuite
            status_response = SESSION.get(f"{url}/system-status", timeout=6)
            if status_response.status_code == 200:
                st.session_state.api_url = url
                return url

            root_response = SESSION.get(f"{url}/", timeout=3)
            if root_response.status_code == 200:
                st.session_state.api_url = url
                return url
        except requests.RequestException:
            continue

    return None


def call_api(endpoint, payload=None):
    api_url = resolve_api_url()
    if not api_url:
        return {"error": "API_OFFLINE"}

    try:
        if payload is None:
            response = SESSION.get(f"{api_url}{endpoint}", timeout=10)
        else:
            response = SESSION.post(f"{api_url}{endpoint}", json=payload, timeout=10)

        if response.status_code >= 400:
            try:
                return response.json()
            except ValueError:
                return {"error": response.text}

        return response.json()
    except requests.RequestException as exc:
        return {"error": str(exc)}


# --- INITIALIZATION ---
if "log_history" not in st.session_state:
    st.session_state.log_history = []
if "auto_start_requested" not in st.session_state:
    st.session_state.auto_start_requested = False

# --- DATA FETCH ---
api_url = resolve_api_url()
if api_url is None:
    st.error("🚨 Impossible de joindre le backend. Assurez-vous que le serveur FastAPI est démarré.")
    if st.button("Réessayer"):
        st.session_state.pop("api_url", None)
        st.experimental_rerun()
    st.stop()

try:
    data = fetch_system_status(api_url)
except Exception as exc:
    st.error(f"Erreur de connexion API : {exc}")
    if st.button("Réessayer"):
        st.session_state.pop("api_url", None)
        st.experimental_rerun()
    st.stop()

# --- HEADER ---
logo_column, title_column = st.columns([1, 4])
with logo_column:
    if os.path.exists(LOCAL_LOGO):
        st.image(LOCAL_LOGO, use_column_width=True)
    else:
        st.image("https://www.smartpoint.fr/wp-content/uploads/architecture-agentique-ia.jpg", use_column_width=True)

with title_column:
    st.markdown('<h1 class="main-title">NEURAL INDUSTRY 4.0</h1>', unsafe_allow_html=True)
    st.markdown('<p style="color: #00ff88; font-weight: 700;">Tableau de bord intelligent de gestion industrielle</p>', unsafe_allow_html=True)
    st.markdown(f'<p style="opacity:0.8;">Backend connecté à : <strong>{api_url}</strong></p>', unsafe_allow_html=True)

if "error" in data:
    st.error(f"⚠️ {data['error']}")
    st.stop()

# Extract Data
stock = data.get("stock_agent", {})
maintenance = data.get("maintenance_agent", {})
finance = data.get("financial_agent", {})
coordination = data.get("coordinator_agent", {})
prediction = data.get("prediction_agent", {})
profit = data.get("profit", {})
forecast = data.get("production_forecast", {})
system_status = data.get("system_status", "normal")
system_status = data.get("system_status", "normal")

# --- UI RENDERING ---
st.session_state.cycle = st.session_state.get("cycle", 0) + 1

state = coordination.get("state", "OBSERVATION")
state_color = "#00ff88" if state == "ACTION" else "#00d4ff" if state == "OBSERVATION" else "#ffaa00"

stock_is_danger = stock.get("current_stock", 0) < 50
machine_is_danger = maintenance.get("risk_level", "").lower() == "critique" or maintenance.get("health_score", 100) < 60
finance_is_danger = finance.get("cash_reserve", 0) < 50000 or finance.get("liquidity_ratio", 1.0) < 0.4
system_is_danger = system_status == "danger"

# Log tracking
st.session_state.log_history.append({
    "cycle": st.session_state.cycle,
    "timestamp": datetime.now().strftime("%H:%M:%S"),
    "state": state,
    "decision": coordination.get("decision", "Analyse en cours"),
    "quantity": coordination.get("quantity", 0),
    "reason": coordination.get("reason", "Aucune décision disponible")
})
if len(st.session_state.log_history) > 20:
    st.session_state.log_history.pop(0)

# 1. State Hub
st.markdown(f"""
    <div class="state-card state-{state}">
        <div class="status-badge" style="background:#fff; color:#000; margin-bottom:15px;">ÉTAT DU SYSTÈME</div>
        <div style="display:flex; align-items:center; justify-content:center; gap:14px; margin-bottom:18px;">
            {render_status_lamp(system_is_danger, 'DANGER' if system_is_danger else 'NORMAL')}
            <span style="color:{'#ff4b4b' if system_is_danger else '#00ff88'}; font-weight:700;">{system_status.upper()}</span>
        </div>
        <h1 style="font-size: 3.8rem; margin: 0; font-weight: 900; letter-spacing: -1px;">{state}</h1>
        <h2 style="color: #fff; margin-top: 10px;">Décision : <strong>{coordination.get('decision', 'En attente')}</strong></h2>
        <p style="font-size: 1rem; opacity: 0.8; max-width: 780px; margin: 20px auto;">{coordination.get('reason', 'Aucune décision disponible')}</p>
        {f'<h3 style="color:{state_color};">Quantité ciblée : {coordination.get("quantity", 0)} unités</h3>' if coordination.get('quantity', 0) else ''}
    </div>
""", unsafe_allow_html=True)

# 2. Key Performance Indicators
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f'<div class="metric-box"><p style="opacity:0.7;">Stock actuel</p><h2>{stock.get("current_stock", "N/A")}</h2></div>', unsafe_allow_html=True)
with k2:
    health_color = "#00ff88" if maintenance.get("health_score", 0) >= 60 else "#ff4b4b"
    st.markdown(f'<div class="metric-box"><p style="opacity:0.7;">Santé machine</p><h2 style="color:{health_color};">{maintenance.get("health_score", "N/A")}%</h2></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="metric-box"><p style="opacity:0.7;">Demande prévue</p><h2>{prediction.get("predicted_demand", "N/A")}</h2></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="metric-box"><p style="opacity:0.7;">Tendance production</p><h2>{forecast.get("daily_target", "N/A")} / jour</h2></div>', unsafe_allow_html=True)

if data.get("automatic_actions"):
    st.markdown("### 🔄 TÂCHES AUTOMATIQUES EXECUTÉES")
    for action in data.get("automatic_actions", []):
        st.markdown(f"- **{action.get('type', 'action')}** : {action.get('message')}  ")
        if action.get("timestamp"):
            st.markdown(f"  - {action.get('timestamp')}")

st.markdown("---")

main_col, side_col = st.columns([2, 1])
with main_col:
    with st.expander("🔧 Contrôles manuels"):
        with st.form("production_form"):
            qty = st.number_input("Quantité à produire", min_value=1, value=50, step=10)
            if st.form_submit_button("Lancer la production"):
                result = call_api("/produce", {"quantity": int(qty)})
                if result.get("error"):
                    st.error(result["error"])
                else:
                    st.success(result.get("message", "Production démarrée."))
                st.experimental_rerun()

        with st.form("sale_form"):
            sale_qty = st.number_input("Quantité de vente", min_value=1, value=20, step=5, key="sale_qty")
            if st.form_submit_button("Simuler une vente"):
                result = call_api("/simulate-sales", {"quantity": int(sale_qty)})
                if result.get("error"):
                    st.error(result["error"])
                else:
                    st.success(result.get("message", "Vente simulée."))
                st.experimental_rerun()

        if st.button("Effectuer une maintenance manuelle"):
            result = call_api("/simulate-maintenance")
            if result.get("error"):
                st.error(result["error"])
            else:
                st.success(result.get("message", "Maintenance effectuée."))
            st.experimental_rerun()

        if st.button("Exécuter un cycle automatique"):
            result = call_api("/run-automatic-cycle")
            if result.get("error"):
                st.error(result["error"])
            else:
                st.success(result.get("message", "Cycle automatique exécuté."))
                st.json({
                    "Résumé": result.get("analysis_summary"),
                    "Actions": result.get("detailed_actions", [])
                })

    st.markdown("---")
    st.markdown("### 🧠 Rapports IA")
st.markdown(f"- {render_status_lamp(stock_is_danger, '⚠️ Stock danger' if stock_is_danger else '✅ Stock normal')} : {stock.get('alert', 'Aucune alerte')}", unsafe_allow_html=True)
st.markdown(f"- {render_status_lamp(machine_is_danger, '⚠️ Machine danger' if machine_is_danger else '✅ Machine normale')} : {maintenance.get('alert', 'Aucune alerte')}", unsafe_allow_html=True)
st.markdown(f"- {render_status_lamp(finance_is_danger, '⚠️ Finance danger' if finance_is_danger else '✅ Finance normale')} : {finance.get('alert', 'Aucune alerte')}", unsafe_allow_html=True)
with side_col:
    st.markdown("### Automatisation")
    auto_status = call_api("/automation-status")
    if auto_status.get("status") == "running":
        st.success("Automatisation en cours")
        st.write(auto_status)
        if st.button("Arrêter l'automatisation"):
            result = call_api("/stop-automation")
            if result.get("error"):
                st.error(result["error"])
            else:
                st.success(result.get("message", "Automatisation arrêtée."))
            st.experimental_rerun()
    else:
        st.warning("Aucune automatisation en cours")
        if st.checkbox("Démarrer automatiquement l'automatisation au chargement", key="auto_start_enable"):
            if not st.session_state.auto_start_requested:
                result = call_api("/start-automatic-management", {"cycles": 10, "interval_seconds": 20, "adaptive_mode": True})
                st.session_state.auto_start_requested = True
                if result.get("error"):
                    st.error(result["error"])
                else:
                    st.success(result.get("message", "Automatisation lancée."))
                st.experimental_rerun()
        with st.form("start_auto_form"):
            cycles = st.number_input("Cycles", min_value=1, max_value=50, value=5, step=1)
            interval = st.number_input("Intervalle (secondes)", min_value=5, max_value=300, value=30, step=5)
            adaptive = st.checkbox("Mode adaptatif", value=True)
            if st.form_submit_button("Démarrer l'automatisation"):
                result = call_api("/start-automatic-management", {"cycles": int(cycles), "interval_seconds": int(interval), "adaptive_mode": adaptive})
                if result.get("error"):
                    st.error(result["error"])
                else:
                    st.success(result.get("message", "Automatisation lancée."))
                st.experimental_rerun()

st.markdown("---")

col_a, col_b = st.columns(2)
with col_a:
    st.markdown("### Indicateurs financiers")
    st.metric("Cash réservé", f"€{finance.get('cash_reserve', 0):,.0f}")
    st.metric("Valeur entreprise", f"€{finance.get('company_value', 0):,.0f}")
    st.metric("Ratio liquidité", finance.get('liquidity_ratio', 'N/A'))

with col_b:
    st.markdown("### Synthèse")
    st.markdown(f"- **Stock actuel :** {stock.get('current_stock', 'N/A')} unités")
    st.markdown(f"- **Demande prévue :** {prediction.get('predicted_demand', 'N/A')} unités")
    st.markdown(f"- **Santé machine :** {maintenance.get('health_score', 'N/A')}%")
    if forecast:
        st.markdown(f"- **Prévision 20 jours :** {forecast.get('total_20_days', 'N/A')} unités ({forecast.get('daily_target', 'N/A')} / jour)")
        forecast_30 = forecast.get('forecast_30_days', [])
        if forecast_30:
            st.markdown(f"- **Prévision 30 jours :** {sum(forecast_30)} unités totales (moyenne: {sum(forecast_30)//30} / jour)")

st.markdown("---")

st.markdown("### 📈 Prévisions de Demande - 30 Jours")
if forecast and forecast.get('forecast_30_days'):
    forecast_data = forecast['forecast_30_days']
    days = list(range(1, 31))

    # Créer un DataFrame pour le graphique
    forecast_df = pd.DataFrame({
        'Jour': days,
        'Demande Prévue': forecast_data
    })

    # Afficher les métriques
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total 30 jours", f"{sum(forecast_data)} unités")
    with col2:
        st.metric("Moyenne journalière", f"{sum(forecast_data)//30} unités")
    with col3:
        st.metric("Pic de demande", f"{max(forecast_data)} unités")

    # Graphique des prévisions
    st.line_chart(forecast_df.set_index('Jour'))

    # Bouton pour obtenir les prévisions détaillées
    if st.button("🔍 Obtenir Prévisions Détaillées"):
        result = call_api("/forecast-30-days")
        if result.get("error"):
            st.error(result["error"])
        else:
            st.success("Prévisions générées et sauvegardées !")
            st.json(result)
else:
    st.info("Aucune prévision disponible. Les données seront générées automatiquement.")

st.markdown("---")

st.markdown("### Journal des décisions récentes")
if st.session_state.log_history:
    history = pd.DataFrame(st.session_state.log_history).iloc[::-1]
    st.dataframe(history, use_container_width=True, hide_index=True)
else:
    st.info("Aucun log disponible pour le moment.")
