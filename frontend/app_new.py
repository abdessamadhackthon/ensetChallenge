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

st.set_page_config(
    page_title="NEURAL INDUSTRY | AGENT AUTONOME",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap');

    :root {
        --primary: #00f2ff;
        --secondary: #7000ff;
        --bg-dark: #0a0e14;
        --card-bg: rgba(255, 255, 255, 0.03);
        --card-border: rgba(255, 255, 255, 0.12);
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
    .state-ACTION { border-color: var(--action); background: rgba(0, 255, 136, 0.06); }
    .state-STABILISATION { border-color: var(--stabilisation); background: rgba(255, 170, 0, 0.06); }

    .glass-card {
        background: var(--card-bg);
        border: 1px solid var(--card-border);
        border-radius: 16px;
        padding: 24px;
        backdrop-filter: blur(10px);
    }

    .metric-box {
        text-align: center;
        padding: 18px;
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
        font-size: 3rem;
        font-weight: 800;
        background: linear-gradient(90deg, #fff, var(--primary));
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }

    #MainMenu, footer, header { visibility: hidden; }
    </style>
""", unsafe_allow_html=True)

if "log_history" not in st.session_state:
    st.session_state.log_history = []


@st.cache_data(ttl=10)
def fetch_system_status(url):
    response = requests.get(f"{url}/system-status", timeout=4)
    response.raise_for_status()
    data = response.json()
    data["api_url"] = url
    return data


def resolve_api_url():
    current = st.session_state.get("api_url")
    if current:
        return current

    for url in API_URLS:
        if not url:
            continue
        try:
            response = requests.get(f"{url}/system-status", timeout=3)
            if response.status_code == 200:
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
            response = requests.get(f"{api_url}{endpoint}", timeout=6)
        else:
            response = requests.post(f"{api_url}{endpoint}", json=payload, timeout=6)

        if response.status_code >= 400:
            try:
                return response.json()
            except ValueError:
                return {"error": response.text}

        return response.json()
    except requests.RequestException as exc:
        return {"error": str(exc)}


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
    st.error(f"Erreur de connexion API: {exc}")
    if st.button("Réessayer"):
        st.session_state.pop("api_url", None)
        st.experimental_rerun()
    st.stop()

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

stock = data.get("stock_agent", {})
maintenance = data.get("maintenance_agent", {})
finance = data.get("financial_agent", {})
prediction = data.get("prediction_agent", {})
coordination = data.get("coordinator_agent", {})
profit = data.get("profit", {})

st.markdown(f"""
    <div class="state-card state-{coordination.get('state', 'OBSERVATION')}">
        <div class="status-badge" style="background:#fff; color:#000; margin-bottom:15px;">ÉTAT DU SYSTÈME</div>
        <h1 style="font-size: 3.8rem; margin: 0; font-weight: 900; letter-spacing: -1px;">{coordination.get('state', 'OBSERVATION')}</h1>
        <h2 style="color: #fff; margin-top: 10px;">Décision : <strong>{coordination.get('decision', 'En attente')}</strong></h2>
        <p style="font-size: 1rem; opacity: 0.8; max-width: 780px; margin: 20px auto;">{coordination.get('reason', 'Aucune décision disponible')}</p>
        {f'<h3 style="color:#00ff88;">Quantité ciblée : {coordination.get("quantity", 0)} unités</h3>' if coordination.get('quantity', 0) else ''}
    </div>
""", unsafe_allow_html=True)

k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f'<div class="metric-box"><p style="opacity:0.7;">Stock actuel</p><h2>{stock.get("current_stock", "n/a")}</h2></div>', unsafe_allow_html=True)
with k2:
    health_color = "#00ff88" if maintenance.get("health_score", 0) >= 60 else "#ff4b4b"
    st.markdown(f'<div class="metric-box"><p style="opacity:0.7;">Santé machine</p><h2 style="color:{health_color};">{maintenance.get("health_score", "n/a")}%</h2></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="metric-box"><p style="opacity:0.7;">Demande prévue</p><h2>{prediction.get("predicted_demand", "n/a")}</h2></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="metric-box"><p style="opacity:0.7;">Cash réservé</p><h2>€{finance.get("cash_reserve", 0):,}</h2></div>', unsafe_allow_html=True)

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
            qty = st.number_input("Quantité à vendre", min_value=1, value=20, step=5, key="sale_qty")
            if st.form_submit_button("Simuler une vente"):
                result = call_api("/simulate-sales", {"quantity": int(qty)})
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
                st.error(result.get("error"))
            else:
                st.success(result.get("message", "Cycle automatique exécuté."))
                st.json({
                    "Résumé": result.get("analysis_summary"),
                    "Actions": result.get("detailed_actions", [])
                })

    st.markdown("---")
    st.markdown("### 🧠 Rapports de l'IA")
    st.markdown(f"**Stock :** {stock.get('alert', 'Aucune alerte')}  ")
    st.markdown(f"**Machine :** {maintenance.get('alert', 'Aucune alerte')}  ")
    st.markdown(f"**Finance :** {finance.get('alert', 'Aucune alerte')}  ")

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
    st.metric("Ratio liquidité", finance.get('liquidity_ratio', 'n/a'))

with col_b:
    st.markdown("### Synthèse")
    st.markdown(f"- **Stock actuel :** {stock.get('current_stock', 'n/a')} unités")
    st.markdown(f"- **Demande prévue :** {prediction.get('predicted_demand', 'n/a')} unités")
    st.markdown(f"- **Santé machine :** {maintenance.get('health_score', 'n/a')}%")

st.markdown("---")

st.markdown("### Journal des décisions récentes")
if st.session_state.log_history:
    history = pd.DataFrame(st.session_state.log_history).iloc[::-1]
    st.dataframe(history, use_container_width=True, hide_index=True)
else:
    st.info("Aucun log disponible pour le moment.")
