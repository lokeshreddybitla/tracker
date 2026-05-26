"""
app.py — AI Expense Tracker (Streamlit)
Run: streamlit run app.py
"""
import os
import sys
import json
from datetime import datetime, date, timedelta
import calendar

# ── path setup ───────────────────────────────────────────────────────────────
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from config import (
    APP_NAME, CURRENCY_SYMBOLS, PAYMENT_METHODS,
    RECURRING_PERIODS, INCOME_SOURCES
)
from database.db_manager import DatabaseManager
from services.gemini_service import GeminiService
from services.export_service import export_to_csv, export_to_excel
from utils.file_handler import get_file_type, prepare_for_gemini, process_zip

# ── page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title=APP_NAME,
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── inject CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── global ── */
[data-testid="stAppViewContainer"] { background: #0f1117; }
[data-testid="stSidebar"] { background: #1a1d27; border-right: 1px solid #2d2f3e; }
h1,h2,h3,h4 { color: #e8eaf6; }

/* ── metric cards ── */
.metric-card {
    background: linear-gradient(135deg, #1e2235, #252942);
    border: 1px solid #2d3055;
    border-radius: 16px;
    padding: 1.2rem 1.5rem;
    margin-bottom: 0.5rem;
    box-shadow: 0 4px 20px rgba(0,0,0,0.3);
}
.metric-title { font-size: 0.82rem; color: #9e9fbd; letter-spacing: 0.05em; text-transform: uppercase; }
.metric-value { font-size: 2rem; font-weight: 700; margin: 0.2rem 0; }
.metric-sub   { font-size: 0.78rem; color: #7f8090; }
.green { color: #26de81; }
.red   { color: #fc5c65; }
.blue  { color: #45aaf2; }
.purple{ color: #a55eea; }
.orange{ color: #fd9644; }

/* ── bill card ── */
.bill-card {
    background: #1e2235;
    border: 1px solid #2d3055;
    border-radius: 12px;
    padding: 1rem;
    margin: 0.5rem 0;
}

/* ── insight box ── */
.insight-box {
    border-radius: 10px;
    padding: 0.9rem 1rem;
    margin: 0.4rem 0;
    font-size: 0.88rem;
}
.insight-warning { background: #3d2b1f; border-left: 4px solid #fd9644; }
.insight-tip     { background: #1f3028; border-left: 4px solid #26de81; }
.insight-info    { background: #1a2a3d; border-left: 4px solid #45aaf2; }
.insight-success { background: #1f3028; border-left: 4px solid #26de81; }

/* ── tag pill ── */
.tag { display:inline-block; background:#2d3055; color:#9e9fbd;
       border-radius:20px; padding:2px 10px; font-size:0.75rem; margin:2px; }

/* ── sidebar nav ── */
[data-testid="stSidebar"] .stButton > button {
    width: 100%; text-align: left; background: transparent;
    border: none; color: #9e9fbd; font-size: 0.95rem;
    padding: 0.6rem 1rem; border-radius: 8px; transition: all .2s;
}
[data-testid="stSidebar"] .stButton > button:hover {
    background: #252942; color: #e8eaf6;
}
</style>
""", unsafe_allow_html=True)

# ── session state defaults ────────────────────────────────────────────────────
if "page" not in st.session_state:
    st.session_state.page = "Dashboard"
if "gemini" not in st.session_state:
    st.session_state.gemini = None
if "edit_expense_id" not in st.session_state:
    st.session_state.edit_expense_id = None

# ── singletons ────────────────────────────────────────────────────────────────
@st.cache_resource
def get_db():
    os.makedirs(os.path.join(ROOT, "data"),    exist_ok=True)
    os.makedirs(os.path.join(ROOT, "uploads"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "exports"), exist_ok=True)
    return DatabaseManager()

db = get_db()

def get_gemini() -> GeminiService:
    if st.session_state.gemini is None:
        key = db.get_setting("gemini_api_key", os.getenv("GEMINI_API_KEY", ""))
        st.session_state.gemini = GeminiService(key)
    return st.session_state.gemini

def currency() -> str:
    code = db.get_setting("currency", "INR")
    return CURRENCY_SYMBOLS.get(code, "₹")

def fmt(amount: float) -> str:
    return f"{currency()}{amount:,.2f}"

# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────
def sidebar():
    with st.sidebar:
        st.markdown(f"## 💰 {APP_NAME}")
        st.markdown("---")
        pages = [
            ("📊", "Dashboard"),
            ("➕", "Add Expense"),
            ("📋", "All Expenses"),
            ("💵", "Income"),
            ("🎯", "Budget"),
            ("📈", "Analytics"),
            ("🤖", "AI Bill Analyzer"),
            ("⚙️",  "Settings"),
        ]
        for icon, name in pages:
            label = f"{icon}  {name}"
            if st.button(label, key=f"nav_{name}",
                         use_container_width=True):
                st.session_state.page = name
                st.rerun()

        st.markdown("---")
        now = datetime.now()
        cur_month = f"{now.year}-{now.month:02d}"
        total_exp = db.get_total_expenses(f"{cur_month}-01", f"{cur_month}-31")
        total_inc = db.get_total_income(f"{cur_month}-01", f"{cur_month}-31")
        st.markdown(f"""
<div style='background:#1e2235;border-radius:12px;padding:1rem;'>
  <div style='font-size:0.75rem;color:#9e9fbd;'>THIS MONTH</div>
  <div style='color:#fc5c65;font-size:1.1rem;font-weight:600;'>⬇ {fmt(total_exp)}</div>
  <div style='color:#26de81;font-size:1.1rem;font-weight:600;'>⬆ {fmt(total_inc)}</div>
  <div style='color:#9e9fbd;font-size:0.8rem;'>Net: <span style='color:{"#26de81" if total_inc>=total_exp else "#fc5c65"}'>{fmt(total_inc - total_exp)}</span></div>
</div>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────
def page_dashboard():
    st.title("📊 Dashboard")
    now   = datetime.now()
    year  = now.year
    month = now.month
    m_start = f"{year}-{month:02d}-01"
    m_end   = f"{year}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}"
    y_start = f"{year}-01-01"
    y_end   = f"{year}-12-31"

    total_exp_m  = db.get_total_expenses(m_start, m_end)
    total_inc_m  = db.get_total_income(m_start, m_end)
    total_exp_y  = db.get_total_expenses(y_start, y_end)
    total_inc_y  = db.get_total_income(y_start, y_end)
    net_m = total_inc_m - total_exp_m
    savings_rate = (net_m / total_inc_m * 100) if total_inc_m > 0 else 0

    # ── KPI row ──
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-title">Monthly Expenses</div>
            <div class="metric-value red">{fmt(total_exp_m)}</div>
            <div class="metric-sub">Year total: {fmt(total_exp_y)}</div>
        </div>""", unsafe_allow_html=True)
    with c2:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-title">Monthly Income</div>
            <div class="metric-value green">{fmt(total_inc_m)}</div>
            <div class="metric-sub">Year total: {fmt(total_inc_y)}</div>
        </div>""", unsafe_allow_html=True)
    with c3:
        color = "green" if net_m >= 0 else "red"
        st.markdown(f"""<div class="metric-card">
            <div class="metric-title">Net Savings</div>
            <div class="metric-value {color}">{fmt(net_m)}</div>
            <div class="metric-sub">This month</div>
        </div>""", unsafe_allow_html=True)
    with c4:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-title">Savings Rate</div>
            <div class="metric-value blue">{savings_rate:.1f}%</div>
            <div class="metric-sub">of monthly income</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("---")
    col_left, col_right = st.columns([3, 2])

    # ── Monthly trend ──
    with col_left:
        monthly_exp = db.get_yearly_monthly_totals(year)
        monthly_inc = db.get_yearly_monthly_income(year)
        month_names = [calendar.month_abbr[int(r['month'])] for r in monthly_exp]
        exp_vals    = [r['total'] for r in monthly_exp]

        inc_dict = {r['month']: r['total'] for r in monthly_inc}
        inc_vals = [inc_dict.get(r['month'], 0) for r in monthly_exp]

        fig = go.Figure()
        fig.add_bar(name="Expenses", x=month_names, y=exp_vals,
                    marker_color="#fc5c65", opacity=0.85)
        fig.add_bar(name="Income",   x=month_names, y=inc_vals,
                    marker_color="#26de81", opacity=0.85)
        fig.update_layout(
            title="Monthly Income vs Expenses",
            barmode="group",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#9e9fbd"),
            legend=dict(bgcolor="rgba(0,0,0,0)"),
            height=320,
        )
        st.plotly_chart(fig, use_container_width=True)

    # ── Category pie ──
    with col_right:
        cat_data = db.get_monthly_category_totals(month, year)
        if cat_data:
            cats  = [r['category'] for r in cat_data]
            vals  = [r['total']    for r in cat_data]
            fig2  = px.pie(names=cats, values=vals, hole=0.55,
                           title="Expenses by Category",
                           color_discrete_sequence=px.colors.qualitative.Pastel)
            fig2.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#9e9fbd"),
                height=320,
                showlegend=True,
                legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=10)),
            )
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No expense data for this month yet.")

    # ── Budget progress ──
    budgets = db.get_budgets(month, year)
    cat_totals = {r['category']: r['total'] for r in cat_data} if cat_data else {}
    if budgets:
        st.markdown("### 🎯 Budget Progress")
        cols = st.columns(min(len(budgets), 3))
        for i, b in enumerate(budgets):
            spent = cat_totals.get(b['category'], 0)
            pct   = min(spent / b['amount'] * 100, 100) if b['amount'] > 0 else 0
            color = "#fc5c65" if pct > 90 else "#fd9644" if pct > 70 else "#26de81"
            with cols[i % 3]:
                st.markdown(f"""<div class="metric-card">
                    <div class="metric-title">{b['category']}</div>
                    <div class="metric-value" style="font-size:1.3rem;color:{color}">{fmt(spent)}</div>
                    <div class="metric-sub">of {fmt(b['amount'])} budget ({pct:.0f}%)</div>
                </div>""", unsafe_allow_html=True)
                st.progress(pct / 100)

    # ── Recent transactions ──
    st.markdown("### 🕒 Recent Transactions")
    recent = db.get_recent_expenses(8)
    if recent:
        for e in recent:
            st.markdown(f"""
<div style="display:flex;justify-content:space-between;align-items:center;
            background:#1e2235;border-radius:10px;padding:0.7rem 1rem;margin:4px 0;
            border-left:4px solid #fc5c65;">
  <div>
    <span style="color:#e8eaf6;font-weight:600;">{e['title']}</span>
    <span style="background:#2d3055;color:#9e9fbd;border-radius:20px;
                 padding:2px 10px;font-size:0.75rem;margin-left:8px;">{e['category']}</span>
    {"<span style='background:#27ae60;color:#fff;border-radius:20px;padding:2px 8px;font-size:0.72rem;margin-left:4px;'>🔁 Recurring</span>" if e.get('is_recurring') else ""}
  </div>
  <div style="text-align:right;">
    <div style="color:#fc5c65;font-weight:700;">{fmt(e['amount'])}</div>
    <div style="color:#7f8090;font-size:0.77rem;">{e['date']} · {e['payment_method']}</div>
  </div>
</div>""", unsafe_allow_html=True)
    else:
        st.info("No expenses recorded yet. Add your first expense!")

# ─────────────────────────────────────────────────────────────────────────────
# ADD / EDIT EXPENSE
# ─────────────────────────────────────────────────────────────────────────────
def page_add_expense():
    editing = st.session_state.edit_expense_id is not None
    st.title("✏️ Edit Expense" if editing else "➕ Add Expense")

    existing = {}
    if editing:
        existing = db.get_expense_by_id(st.session_state.edit_expense_id)
        if not existing:
            st.error("Expense not found.")
            st.session_state.edit_expense_id = None
            return

    categories   = db.get_category_names()
    gemini_svc   = get_gemini()

    with st.form("expense_form", clear_on_submit=not editing):
        c1, c2 = st.columns(2)
        with c1:
            title = st.text_input("Title *", value=existing.get('title', ''),
                                  placeholder="e.g. Lunch at Café")
        with c2:
            amount = st.number_input("Amount *", min_value=0.01, step=0.01,
                                     value=float(existing.get('amount', 0.01)))
        c3, c4 = st.columns(2)
        with c3:
            default_cat = existing.get('category', categories[0] if categories else 'Others')
            cat_idx = categories.index(default_cat) if default_cat in categories else 0
            category = st.selectbox("Category *", categories, index=cat_idx)
        with c4:
            default_date = date.fromisoformat(existing['date']) if existing.get('date') else date.today()
            exp_date = st.date_input("Date *", value=default_date)
        c5, c6 = st.columns(2)
        with c5:
            pm_idx = PAYMENT_METHODS.index(existing['payment_method']) \
                if existing.get('payment_method') in PAYMENT_METHODS else 0
            payment_method = st.selectbox("Payment Method", PAYMENT_METHODS, index=pm_idx)
        with c6:
            tags = st.text_input("Tags (comma-separated)",
                                 value=existing.get('tags', ''),
                                 placeholder="food, work, client")
        description = st.text_area("Description / Notes",
                                   value=existing.get('description', ''),
                                   height=80)
        is_recurring = st.checkbox("Recurring Expense",
                                   value=bool(existing.get('is_recurring', False)))
        recurring_period = ""
        if is_recurring:
            rp_idx = RECURRING_PERIODS.index(existing['recurring_period']) \
                if existing.get('recurring_period') in RECURRING_PERIODS else 2
            recurring_period = st.selectbox("Frequency", RECURRING_PERIODS, index=rp_idx)

        col_btn1, col_btn2, col_btn3 = st.columns([2, 1, 1])
        with col_btn1:
            submitted = st.form_submit_button(
                "💾 Update Expense" if editing else "✅ Add Expense",
                use_container_width=True, type="primary"
            )
        with col_btn2:
            ai_cat = st.form_submit_button("🤖 Auto-Category", use_container_width=True)
        with col_btn3:
            if editing:
                cancel = st.form_submit_button("❌ Cancel", use_container_width=True)
            else:
                cancel = False

        if cancel:
            st.session_state.edit_expense_id = None
            st.session_state.page = "All Expenses"
            st.rerun()

        if ai_cat and title and gemini_svc.is_configured():
            suggested = gemini_svc.categorize(title, description)
            st.info(f"🤖 Suggested category: **{suggested}**")

        if submitted:
            if not title or amount <= 0:
                st.error("Please fill in Title and a valid Amount.")
            else:
                data = dict(
                    title=title, amount=amount, category=category,
                    date=str(exp_date), description=description,
                    payment_method=payment_method, tags=tags,
                    is_recurring=int(is_recurring),
                    recurring_period=recurring_period
                )
                if editing:
                    db.update_expense(st.session_state.edit_expense_id, data)
                    st.success("✅ Expense updated!")
                    st.session_state.edit_expense_id = None
                    st.session_state.page = "All Expenses"
                    st.rerun()
                else:
                    db.add_expense(data)
                    st.success(f"✅ Expense '{title}' added — {fmt(amount)}")

# ─────────────────────────────────────────────────────────────────────────────
# ALL EXPENSES
# ─────────────────────────────────────────────────────────────────────────────
def page_all_expenses():
    st.title("📋 All Expenses")

    # ── filters ──
    with st.expander("🔍 Filters", expanded=True):
        fc1, fc2, fc3, fc4, fc5 = st.columns(5)
        with fc1:
            cats = ["All"] + db.get_category_names()
            filt_cat = st.selectbox("Category", cats)
        with fc2:
            filt_pm = st.selectbox("Payment", ["All"] + PAYMENT_METHODS)
        with fc3:
            filt_start = st.date_input("From", value=date(date.today().year, 1, 1))
        with fc4:
            filt_end = st.date_input("To", value=date.today())
        with fc5:
            filt_search = st.text_input("Search", placeholder="title / tag …")

    filters = dict(
        category=filt_cat,
        payment_method=filt_pm,
        start_date=str(filt_start),
        end_date=str(filt_end),
        search=filt_search,
    )
    expenses = db.get_expenses(filters)

    # ── action bar ──
    a1, a2, a3, a4 = st.columns([3, 1, 1, 1])
    with a1:
        st.markdown(f"**{len(expenses)} expense(s) found — Total: {fmt(sum(e['amount'] for e in expenses))}**")
    with a2:
        if expenses:
            csv_bytes = export_to_csv(expenses)
            st.download_button("⬇ CSV", csv_bytes, "expenses.csv", "text/csv",
                               use_container_width=True)
    with a3:
        if expenses:
            try:
                xl_bytes = export_to_excel(expenses)
                st.download_button("⬇ Excel", xl_bytes, "expenses.xlsx",
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                   use_container_width=True)
            except Exception:
                pass
    with a4:
        if st.button("➕ Add New", use_container_width=True):
            st.session_state.page = "Add Expense"
            st.rerun()

    if not expenses:
        st.info("No expenses match the current filters.")
        return

    # ── table ──
    df = pd.DataFrame(expenses)[['id','date','title','category','amount','payment_method','tags','is_recurring']]
    df['amount'] = df['amount'].apply(fmt)
    df['is_recurring'] = df['is_recurring'].apply(lambda x: "🔁" if x else "")
    df.columns = ['ID','Date','Title','Category','Amount','Method','Tags','Recurring']
    st.dataframe(df.set_index('ID'), use_container_width=True, height=380)

    # ── edit / delete ──
    st.markdown("#### Edit or Delete")
    ec1, ec2, ec3 = st.columns([2, 1, 1])
    with ec1:
        exp_ids = [e['id'] for e in expenses]
        exp_labels = [f"#{e['id']} — {e['date']} — {e['title']} ({fmt(e['amount'])})"
                      for e in expenses]
        sel_idx = st.selectbox("Select expense", range(len(exp_ids)),
                               format_func=lambda i: exp_labels[i])
        sel_id = exp_ids[sel_idx]
    with ec2:
        if st.button("✏️ Edit", use_container_width=True):
            st.session_state.edit_expense_id = sel_id
            st.session_state.page = "Add Expense"
            st.rerun()
    with ec3:
        if st.button("🗑️ Delete", use_container_width=True, type="secondary"):
            db.delete_expense(sel_id)
            st.success("Deleted.")
            st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# INCOME
# ─────────────────────────────────────────────────────────────────────────────
def page_income():
    st.title("💵 Income")
    tab_add, tab_list = st.tabs(["➕ Add Income", "📋 All Income"])

    with tab_add:
        with st.form("income_form", clear_on_submit=True):
            i1, i2 = st.columns(2)
            with i1:
                inc_title = st.text_input("Title *", placeholder="e.g. Monthly Salary")
            with i2:
                inc_amount = st.number_input("Amount *", min_value=0.01, step=0.01, value=1.00)
            i3, i4 = st.columns(2)
            with i3:
                inc_source = st.selectbox("Source", INCOME_SOURCES)
            with i4:
                inc_date = st.date_input("Date", value=date.today())
            inc_desc = st.text_area("Notes", height=70)
            inc_recurring = st.checkbox("Recurring")
            inc_period = ""
            if inc_recurring:
                inc_period = st.selectbox("Frequency", RECURRING_PERIODS)
            submitted = st.form_submit_button("💾 Add Income", type="primary",
                                              use_container_width=True)
            if submitted:
                if not inc_title or inc_amount <= 0:
                    st.error("Fill in Title and Amount.")
                else:
                    db.add_income(dict(
                        title=inc_title, amount=inc_amount, source=inc_source,
                        date=str(inc_date), description=inc_desc,
                        is_recurring=int(inc_recurring), recurring_period=inc_period
                    ))
                    st.success(f"✅ Income '{inc_title}' — {fmt(inc_amount)} added!")

    with tab_list:
        lc1, lc2 = st.columns(2)
        with lc1:
            l_start = st.date_input("From", value=date(date.today().year, 1, 1), key="il_s")
        with lc2:
            l_end = st.date_input("To", value=date.today(), key="il_e")
        income_list = db.get_income({'start_date': str(l_start), 'end_date': str(l_end)})
        if income_list:
            total_inc = sum(i['amount'] for i in income_list)
            st.markdown(f"**{len(income_list)} record(s) — Total: {fmt(total_inc)}**")
            # source breakdown
            src_data = {}
            for i in income_list:
                src_data[i['source']] = src_data.get(i['source'], 0) + i['amount']
            fig = px.pie(names=list(src_data.keys()), values=list(src_data.values()),
                         title="Income by Source", hole=0.4,
                         color_discrete_sequence=px.colors.qualitative.Safe)
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#9e9fbd"),
                              height=280)
            st.plotly_chart(fig, use_container_width=True)

            df_inc = pd.DataFrame(income_list)[['id','date','title','source','amount','is_recurring']]
            df_inc['amount'] = df_inc['amount'].apply(fmt)
            df_inc['is_recurring'] = df_inc['is_recurring'].apply(lambda x: "🔁" if x else "")
            df_inc.columns = ['ID','Date','Title','Source','Amount','Recurring']
            st.dataframe(df_inc.set_index('ID'), use_container_width=True)

            # delete
            del1, del2 = st.columns([3, 1])
            with del1:
                del_id = st.selectbox("Select to delete",
                                      [i['id'] for i in income_list],
                                      format_func=lambda x: next(
                                          f"#{i['id']} {i['title']}" for i in income_list if i['id']==x))
            with del2:
                if st.button("🗑️ Delete", use_container_width=True):
                    db.delete_income(del_id)
                    st.success("Deleted.")
                    st.rerun()

            csv_bytes = export_to_csv(income_list)
            st.download_button("⬇ Download CSV", csv_bytes, "income.csv", "text/csv")
        else:
            st.info("No income records in the selected period.")

# ─────────────────────────────────────────────────────────────────────────────
# BUDGET
# ─────────────────────────────────────────────────────────────────────────────
def page_budget():
    st.title("🎯 Budget Manager")
    now   = datetime.now()
    bc1, bc2 = st.columns(2)
    with bc1:
        sel_month = st.selectbox("Month", range(1, 13), index=now.month - 1,
                                 format_func=lambda m: calendar.month_name[m])
    with bc2:
        sel_year = st.number_input("Year", min_value=2020, max_value=2035,
                                   value=now.year)

    categories = db.get_category_names()
    budgets    = db.get_budgets(sel_month, sel_year)
    budget_map = {b['category']: b for b in budgets}

    cat_totals_raw = db.get_monthly_category_totals(sel_month, sel_year)
    cat_spent = {r['category']: r['total'] for r in cat_totals_raw}

    st.markdown("### ➕ Set / Update Budget")
    with st.form("budget_form", clear_on_submit=True):
        bf1, bf2, bf3 = st.columns(3)
        with bf1:
            b_cat = st.selectbox("Category", categories)
        with bf2:
            b_amt = st.number_input("Budget Amount", min_value=0.0, step=100.0, value=5000.0)
        with bf3:
            st.markdown("<br>", unsafe_allow_html=True)
            b_submit = st.form_submit_button("💾 Save Budget", use_container_width=True,
                                             type="primary")
        if b_submit and b_amt > 0:
            db.set_budget(b_cat, b_amt, sel_month, sel_year)
            st.success(f"Budget set: {b_cat} → {fmt(b_amt)}")
            st.rerun()

    st.markdown("### 📊 Budget vs Actual")
    if not budgets:
        st.info("No budgets set for this month. Set one above!")
    else:
        for b in budgets:
            cat    = b['category']
            budget = b['amount']
            spent  = cat_spent.get(cat, 0)
            remain = budget - spent
            pct    = min(spent / budget * 100, 100) if budget > 0 else 0
            color  = "#fc5c65" if pct > 90 else "#fd9644" if pct > 70 else "#26de81"
            over   = spent > budget
            st.markdown(f"""
<div class="metric-card" style="margin-bottom:0.7rem;">
  <div style="display:flex;justify-content:space-between;">
    <span style="color:#e8eaf6;font-weight:600;">{cat}</span>
    <span style="color:{color};font-weight:700;">
      {fmt(spent)} / {fmt(budget)}
      {"🚨 OVER BUDGET" if over else f"  ({pct:.0f}%)"}
    </span>
  </div>
  <div style="background:#2d3055;border-radius:10px;height:8px;margin-top:8px;">
    <div style="background:{color};width:{pct:.0f}%;height:8px;border-radius:10px;transition:width .3s;"></div>
  </div>
  <div style="display:flex;justify-content:space-between;margin-top:6px;">
    <span style="color:#9e9fbd;font-size:0.78rem;">Remaining: <span style="color:{color}">{fmt(remain)}</span></span>
    <form method="post" style="display:inline;"></form>
  </div>
</div>""", unsafe_allow_html=True)
            del_key = f"del_budget_{b['id']}"
            if st.button(f"🗑️ Remove {cat} budget", key=del_key):
                db.delete_budget(b['id'])
                st.rerun()

    # Bar chart comparison
    if budgets:
        cats_b = [b['category'] for b in budgets]
        bud_v  = [b['amount']   for b in budgets]
        spe_v  = [cat_spent.get(b['category'], 0) for b in budgets]
        fig = go.Figure()
        fig.add_bar(name="Budget", x=cats_b, y=bud_v,  marker_color="#45aaf2")
        fig.add_bar(name="Spent",  x=cats_b, y=spe_v,  marker_color="#fc5c65")
        fig.update_layout(barmode="group", paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#9e9fbd"),
                          height=320, title="Budget vs Actual Spending")
        st.plotly_chart(fig, use_container_width=True)

# ─────────────────────────────────────────────────────────────────────────────
# ANALYTICS
# ─────────────────────────────────────────────────────────────────────────────
def page_analytics():
    st.title("📈 Analytics & Reports")
    now  = datetime.now()
    year = st.number_input("Year", min_value=2020, max_value=2035,
                           value=now.year, key="an_year")

    monthly_exp = db.get_yearly_monthly_totals(year)
    monthly_inc = db.get_yearly_monthly_income(year)
    exp_dict = {r['month']: r['total'] for r in monthly_exp}
    inc_dict = {r['month']: r['total'] for r in monthly_inc}
    months = [f"{m:02d}" for m in range(1, 13)]
    m_labels = [calendar.month_abbr[m] for m in range(1, 13)]
    exp_vals = [exp_dict.get(m, 0) for m in months]
    inc_vals = [inc_dict.get(m, 0) for m in months]
    net_vals = [inc_vals[i] - exp_vals[i] for i in range(12)]

    # Trend line
    fig_trend = go.Figure()
    fig_trend.add_scatter(x=m_labels, y=exp_vals, name="Expenses",
                          line=dict(color="#fc5c65", width=2.5), mode="lines+markers")
    fig_trend.add_scatter(x=m_labels, y=inc_vals, name="Income",
                          line=dict(color="#26de81", width=2.5), mode="lines+markers")
    fig_trend.add_scatter(x=m_labels, y=net_vals, name="Net",
                          line=dict(color="#45aaf2", width=2, dash="dash"),
                          mode="lines+markers")
    fig_trend.update_layout(title=f"Full Year {year} Trend", height=340,
                            paper_bgcolor="rgba(0,0,0,0)",
                            plot_bgcolor="rgba(0,0,0,0)",
                            font=dict(color="#9e9fbd"),
                            legend=dict(bgcolor="rgba(0,0,0,0)"))
    st.plotly_chart(fig_trend, use_container_width=True)

    # Monthly breakdown selector
    st.markdown("### Category Breakdown by Month")
    sel_month = st.select_slider("Month", options=range(1, 13),
                                 format_func=lambda m: calendar.month_name[m],
                                 value=now.month)
    cat_data = db.get_monthly_category_totals(sel_month, year)

    if cat_data:
        ac1, ac2 = st.columns(2)
        with ac1:
            fig_pie = px.pie(names=[r['category'] for r in cat_data],
                             values=[r['total'] for r in cat_data],
                             hole=0.5, title="Category Distribution",
                             color_discrete_sequence=px.colors.qualitative.Bold)
            fig_pie.update_layout(paper_bgcolor="rgba(0,0,0,0)",
                                  font=dict(color="#9e9fbd"), height=340)
            st.plotly_chart(fig_pie, use_container_width=True)
        with ac2:
            fig_bar = px.bar(x=[r['category'] for r in cat_data],
                             y=[r['total'] for r in cat_data],
                             title="Expenses by Category",
                             color=[r['total'] for r in cat_data],
                             color_continuous_scale="Reds")
            fig_bar.update_layout(paper_bgcolor="rgba(0,0,0,0)",
                                  plot_bgcolor="rgba(0,0,0,0)",
                                  font=dict(color="#9e9fbd"),
                                  height=340, showlegend=False)
            st.plotly_chart(fig_bar, use_container_width=True)

    # AI Insights
    st.markdown("### 🤖 AI Financial Insights")
    gemini_svc = get_gemini()
    if not gemini_svc.is_configured():
        st.warning("Configure your Gemini API key in Settings to unlock AI insights.")
    else:
        if st.button("✨ Generate AI Insights", type="primary"):
            summary = {
                "year": year,
                "monthly_expenses": dict(zip(m_labels, exp_vals)),
                "monthly_income":   dict(zip(m_labels, inc_vals)),
                "total_expenses": sum(exp_vals),
                "total_income":   sum(inc_vals),
                "category_breakdown": {r['category']: r['total'] for r in cat_data} if cat_data else {},
            }
            with st.spinner("Analysing your finances…"):
                result = gemini_svc.get_insights(summary)
            if "error" in result and not result.get("insights"):
                st.error(f"Error: {result['error']}")
            else:
                score = result.get("score", "N/A")
                summary_text = result.get("summary", "")
                st.markdown(f"""
<div class="metric-card" style="margin-bottom:1rem;">
  <div style="display:flex;justify-content:space-between;align-items:center;">
    <div>
      <div class="metric-title">Financial Health Score</div>
      <div class="metric-value blue">{score}<span style="font-size:1rem;color:#9e9fbd;">/10</span></div>
    </div>
  </div>
  <div style="color:#c5c6d0;font-size:0.88rem;margin-top:0.5rem;">{summary_text}</div>
</div>""", unsafe_allow_html=True)
                type_class = {
                    "warning": "insight-warning",
                    "tip":     "insight-tip",
                    "info":    "insight-info",
                    "success": "insight-success",
                }
                type_icon = {"warning": "⚠️", "tip": "💡", "info": "ℹ️", "success": "✅"}
                for ins in result.get("insights", []):
                    cls  = type_class.get(ins.get("type","info"), "insight-info")
                    icon = type_icon.get(ins.get("type","info"), "ℹ️")
                    st.markdown(f"""
<div class="insight-box {cls}">
  <strong>{icon} {ins['title']}</strong><br>
  <span style="color:#c5c6d0;">{ins['description']}</span>
</div>""", unsafe_allow_html=True)

    # Export section
    st.markdown("### 📥 Export Data")
    all_expenses = db.get_expenses()
    all_income   = db.get_income()
    ex1, ex2 = st.columns(2)
    with ex1:
        if all_expenses:
            st.download_button("⬇ Download All Expenses (CSV)",
                               export_to_csv(all_expenses), "all_expenses.csv",
                               "text/csv", use_container_width=True)
    with ex2:
        try:
            xl = export_to_excel(all_expenses, all_income)
            st.download_button("⬇ Download Full Report (Excel)", xl,
                               "expense_report.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               use_container_width=True)
        except Exception:
            pass

# ─────────────────────────────────────────────────────────────────────────────
# AI BILL ANALYZER
# ─────────────────────────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────────────────────────
# AI BILL ANALYZER  ── Enhanced with Auto-Add & Inline Edit
# ─────────────────────────────────────────────────────────────────────────────

def _analysis_session_key(fname: str) -> str:
    """Return a stable session-state key for a given filename result."""
    return f"ba_result_{fname.replace(' ', '_').replace('.', '_')}"


def page_bill_analyzer():
    st.title("🤖 Smart Bill Analyzer")
    st.markdown(
        "Upload any **receipt image, PDF, Word doc, text file, or ZIP archive**. "
        "Gemini AI will read the bill, extract every expense detail, let you "
        "**edit the fields**, then **add it to your tracker in one click** — "
        "either as a single total or as individual line items."
    )

    gemini_svc = get_gemini()
    if not gemini_svc.is_configured():
        st.error("⚠️ Gemini API key not configured. Go to **Settings** to add your key.")
        if st.button("⚙️ Go to Settings"):
            st.session_state.page = "Settings"
            st.rerun()
        return

    # ── 1. Upload widget ──────────────────────────────────────────────────────
    uploaded = st.file_uploader(
        "Drop your bill / receipt here",
        type=["jpg", "jpeg", "png", "gif", "bmp", "webp",
              "pdf", "docx", "doc", "txt", "csv", "zip"],
        accept_multiple_files=True,
        help="Supports images (JPG/PNG/WEBP), PDF, Word (.docx), plain text, CSV, or a ZIP containing any of these.",
    )

    if not uploaded:
        st.markdown("""
<div style="background:#1e2235;border:1px dashed #3d4166;border-radius:14px;
            padding:1.5rem;text-align:center;color:#9e9fbd;margin:1rem 0;">
  📂  Drag & drop a bill above — or click <b>Browse files</b><br>
  <span style="font-size:0.82rem;">JPG · PNG · PDF · DOCX · TXT · CSV · ZIP</span>
</div>""", unsafe_allow_html=True)
        _show_analysis_history()
        return

    # ── 2. Analyse button ─────────────────────────────────────────────────────
    col_btn, col_clr = st.columns([3, 1])
    with col_btn:
        run_analysis = st.button("🔍 Analyse Bills", type="primary", use_container_width=True)
    with col_clr:
        if st.button("🗑️ Clear Results", use_container_width=True):
            for k in list(st.session_state.keys()):
                if k.startswith("ba_result_"):
                    del st.session_state[k]
            st.rerun()

    if run_analysis:
        all_files = []  # list of (fname, file_bytes)
        for upload in uploaded:
            raw = upload.read()
            fname = upload.name
            if get_file_type(fname) == "zip":
                inner = process_zip(raw)
                for f in inner:
                    if "error" in f:
                        st.warning(f"ZIP entry skipped: {f['error']}")
                    else:
                        all_files.append((f["name"], f["data"]))
            else:
                all_files.append((fname, raw))

        progress = st.progress(0, text="Starting analysis…")
        for idx, (fname, fbytes) in enumerate(all_files):
            progress.progress((idx) / len(all_files), text=f"Analysing `{fname}`…")
            skey = _analysis_session_key(fname)
            res = _analyze_single(gemini_svc, fbytes, fname)
            res["source_file"] = fname
            st.session_state[skey] = res
        progress.progress(1.0, text="✅ Analysis complete!")

    # ── 3. Render results stored in session state ─────────────────────────────
    result_keys = [k for k in st.session_state if k.startswith("ba_result_")]
    if result_keys:
        st.markdown("---")
        st.markdown(f"### 📋 Analysis Results ({len(result_keys)} file(s))")

        # Summary banner
        valid = [st.session_state[k] for k in result_keys if "error" not in st.session_state[k]]
        grand_total = sum(r.get("total", 0) for r in valid)
        if valid:
            st.markdown(f"""
<div style="background:linear-gradient(135deg,#1e2235,#252942);border:1px solid #2d3055;
            border-radius:14px;padding:1rem 1.5rem;margin-bottom:1rem;
            display:flex;justify-content:space-between;align-items:center;">
  <div>
    <div style="color:#9e9fbd;font-size:0.78rem;text-transform:uppercase;letter-spacing:.05em;">Bills Detected</div>
    <div style="color:#e8eaf6;font-size:1.6rem;font-weight:700;">{len(valid)} receipt(s)</div>
  </div>
  <div style="text-align:right;">
    <div style="color:#9e9fbd;font-size:0.78rem;text-transform:uppercase;">Grand Total</div>
    <div style="color:#fc5c65;font-size:1.8rem;font-weight:700;">{fmt(grand_total)}</div>
  </div>
</div>""", unsafe_allow_html=True)

        for skey in result_keys:
            _render_analysis_v2(st.session_state[skey], skey)

    st.markdown("---")
    _show_analysis_history()


# ─────────────────────────────────────────────────────────────────────────────
def _analyze_single(gemini_svc, file_bytes: bytes, filename: str) -> dict:
    """Run Gemini analysis on a single file and persist to DB."""
    prep = prepare_for_gemini(file_bytes, filename)
    if prep["error"]:
        return {"error": prep["error"], "source_file": filename}
    if prep["mode"] == "image":
        result = gemini_svc.analyze_image(prep["data"], filename)
    else:
        result = gemini_svc.analyze_text(prep["data"], filename)
    if "error" not in result:
        db.save_analysis(filename, result, result.get("total", 0))
    return result


# ─────────────────────────────────────────────────────────────────────────────
def _render_analysis_v2(result: dict, skey: str):
    """
    Rich, editable bill card with:
      • Edit every extracted field inline
      • Add as single total expense
      • Add each line item as individual expense
      • Mark all items added
    """
    fname = result.get("source_file", "Unknown")

    if "error" in result:
        st.error(f"❌ **{fname}**: {result['error']}")
        return

    categories   = db.get_category_names()
    store        = result.get("store_name", "Unknown Store")
    total        = result.get("total", 0.0)
    bill_date    = result.get("date", str(date.today()))
    category     = result.get("category", "Others")
    items        = result.get("items", [])
    tax          = result.get("tax", 0.0)
    discount     = result.get("discount", 0.0)
    subtotal     = result.get("subtotal", 0.0)
    payment_det  = result.get("payment_method", "Cash")
    notes        = result.get("notes", "")
    bill_no      = result.get("bill_number", "")

    with st.expander(f"📄 {fname}  ·  **{store}**  ·  {fmt(total)}", expanded=True):

        # ── Summary KPI row ──────────────────────────────────────────────────
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.markdown(f"""<div class="metric-card">
                <div class="metric-title">🏪 Merchant</div>
                <div style="color:#e8eaf6;font-weight:600;font-size:1rem;">{store}</div>
                {"<div class='metric-sub'>Bill #"+bill_no+"</div>" if bill_no else ""}
            </div>""", unsafe_allow_html=True)
        with k2:
            st.markdown(f"""<div class="metric-card">
                <div class="metric-title">💰 Total</div>
                <div class="metric-value red" style="font-size:1.5rem;">{fmt(total)}</div>
                {"<div class='metric-sub'>Subtotal: "+fmt(subtotal)+"</div>" if subtotal else ""}
            </div>""", unsafe_allow_html=True)
        with k3:
            st.markdown(f"""<div class="metric-card">
                <div class="metric-title">🏷️ Category</div>
                <div style="color:#45aaf2;font-weight:600;font-size:1rem;">{category}</div>
            </div>""", unsafe_allow_html=True)
        with k4:
            tax_disc = []
            if tax:      tax_disc.append(f"Tax {fmt(tax)}")
            if discount: tax_disc.append(f"Disc -{fmt(discount)}")
            st.markdown(f"""<div class="metric-card">
                <div class="metric-title">📅 Date</div>
                <div style="color:#e8eaf6;font-weight:600;font-size:1rem;">{bill_date or "—"}</div>
                {"<div class='metric-sub'>"+" · ".join(tax_disc)+"</div>" if tax_disc else ""}
            </div>""", unsafe_allow_html=True)

        st.markdown("---")

        # ── TABS: Edit Details | Line Items | Add to Tracker ─────────────────
        tab_edit, tab_items, tab_add = st.tabs(
            ["✏️ Edit Details", "🛒 Line Items", "➕ Add to Tracker"]
        )

        # ─ TAB 1: Edit extracted fields ──────────────────────────────────────
        with tab_edit:
            st.markdown("##### Edit the AI-extracted values before saving")
            e1, e2 = st.columns(2)
            with e1:
                ed_store = st.text_input("Merchant / Store", value=store,
                                         key=f"{skey}_store")
                ed_total = st.number_input("Total Amount", value=float(total),
                                           min_value=0.0, step=0.01,
                                           key=f"{skey}_total")
                ed_subtotal = st.number_input("Subtotal", value=float(subtotal or 0),
                                              min_value=0.0, step=0.01,
                                              key=f"{skey}_subtotal")
            with e2:
                ed_date = st.date_input(
                    "Bill Date",
                    value=date.fromisoformat(bill_date) if bill_date else date.today(),
                    key=f"{skey}_date"
                )
                resolved_cat = category if category in categories else "Others"
                cat_idx = categories.index(resolved_cat) if resolved_cat in categories else 0
                ed_cat = st.selectbox("Category", categories, index=cat_idx,
                                      key=f"{skey}_cat")
                pm_list = ["Cash", "Credit Card", "Debit Card", "UPI",
                           "Net Banking", "Wallet", "Cheque", "Other"]
                pm_det_clean = payment_det if payment_det in pm_list else "Cash"
                ed_pm = st.selectbox("Payment Method", pm_list,
                                     index=pm_list.index(pm_det_clean),
                                     key=f"{skey}_pm")
            ed_tax      = st.number_input("Tax", value=float(tax or 0), min_value=0.0,
                                          step=0.01, key=f"{skey}_tax")
            ed_discount = st.number_input("Discount", value=float(discount or 0),
                                          min_value=0.0, step=0.01,
                                          key=f"{skey}_discount")
            ed_notes    = st.text_area("Notes", value=notes or "",
                                       height=68, key=f"{skey}_notes")

            if st.button("💾 Save Edits", key=f"{skey}_save_edits"):
                result.update({
                    "store_name": ed_store, "total": ed_total,
                    "subtotal": ed_subtotal, "date": str(ed_date),
                    "category": ed_cat, "payment_method": ed_pm,
                    "tax": ed_tax, "discount": ed_discount, "notes": ed_notes,
                })
                st.session_state[skey] = result
                st.success("✅ Edits saved — switch to **Add to Tracker** to import.")
                st.rerun()

        # ─ TAB 2: Line items table (editable count + price) ──────────────────
        with tab_items:
            if not items:
                st.info("No individual line items were detected in this bill.")
            else:
                st.markdown(f"**{len(items)} item(s) detected by AI**")
                # Show editable dataframe
                df_items = pd.DataFrame(items)
                # Make sure expected columns exist
                for col, default in [("name","Item"),("quantity",1),
                                     ("unit_price",0.0),("total_price",0.0)]:
                    if col not in df_items.columns:
                        df_items[col] = default

                edited_df = st.data_editor(
                    df_items[["name","quantity","unit_price","total_price"]],
                    column_config={
                        "name":        st.column_config.TextColumn("Item Name"),
                        "quantity":    st.column_config.NumberColumn("Qty", min_value=0, step=1),
                        "unit_price":  st.column_config.NumberColumn("Unit Price", min_value=0.0, format="%.2f"),
                        "total_price": st.column_config.NumberColumn("Total", min_value=0.0, format="%.2f"),
                    },
                    use_container_width=True,
                    hide_index=True,
                    num_rows="dynamic",
                    key=f"{skey}_items_editor",
                )
                if st.button("💾 Save Item Edits", key=f"{skey}_save_items"):
                    result["items"] = edited_df.to_dict("records")
                    st.session_state[skey] = result
                    st.success("✅ Item list updated.")
                    st.rerun()

        # ─ TAB 3: Add to Tracker ─────────────────────────────────────────────
        with tab_add:
            # Pull current edited values from session state or result
            cur_store  = st.session_state.get(f"{skey}_store",  result.get("store_name",""))
            cur_total  = st.session_state.get(f"{skey}_total",  result.get("total", 0.0))
            cur_date   = st.session_state.get(f"{skey}_date",   result.get("date", str(date.today())))
            cur_cat    = st.session_state.get(f"{skey}_cat",    result.get("category","Others"))
            cur_pm     = st.session_state.get(f"{skey}_pm",     result.get("payment_method","Cash"))
            cur_notes  = st.session_state.get(f"{skey}_notes",  result.get("notes",""))
            cur_items  = result.get("items", [])

            already_added = st.session_state.get(f"{skey}_added", False)

            if already_added:
                st.success("✅ This bill has already been added to your tracker!")
                if st.button("↩️ Undo / Re-add", key=f"{skey}_undo"):
                    st.session_state[f"{skey}_added"] = False
                    st.rerun()
            else:
                # Option A — single total expense
                st.markdown("#### Option A — Add as Single Expense")
                st.markdown(f"""
<div style="background:#1a2a3d;border-left:4px solid #45aaf2;border-radius:8px;
            padding:0.8rem 1rem;margin-bottom:0.8rem;">
  <b>Title:</b> Bill: {cur_store}<br>
  <b>Amount:</b> <span style="color:#fc5c65;font-weight:700;">{fmt(float(cur_total))}</span> &nbsp;·&nbsp;
  <b>Category:</b> {cur_cat} &nbsp;·&nbsp;
  <b>Date:</b> {cur_date} &nbsp;·&nbsp;
  <b>Payment:</b> {cur_pm}
</div>""", unsafe_allow_html=True)

                if st.button("✅ Add Single Expense", key=f"{skey}_add_single",
                             type="primary", use_container_width=True):
                    resolved = cur_cat if cur_cat in categories else "Others"
                    bill_date_str = str(cur_date) if not isinstance(cur_date, str) else cur_date
                    db.add_expense(dict(
                        title=f"Bill: {cur_store}",
                        amount=float(cur_total),
                        category=resolved,
                        date=bill_date_str,
                        description=(f"AI-extracted from {fname}. "
                                     f"Items: {len(cur_items)}. Notes: {cur_notes}").strip(". "),
                        payment_method=cur_pm if cur_pm in ["Cash","Credit Card","Debit Card",
                                                             "UPI","Net Banking","Wallet","Cheque","Other"]
                                       else "Cash",
                        tags="ai-import,bill",
                        ai_analyzed=1,
                    ))
                    st.session_state[f"{skey}_added"] = True
                    st.success(f"✅ '{cur_store}' added — {fmt(float(cur_total))}")
                    st.balloons()
                    st.rerun()

                # Option B — add each line item separately
                if cur_items:
                    st.markdown("#### Option B — Add Each Item as Separate Expense")
                    items_total = sum(float(i.get("total_price") or i.get("unit_price", 0))
                                      for i in cur_items)
                    st.markdown(f"""
<div style="background:#1f3028;border-left:4px solid #26de81;border-radius:8px;
            padding:0.8rem 1rem;margin-bottom:0.8rem;">
  {len(cur_items)} expense(s) will be added · combined total
  <span style="color:#26de81;font-weight:700;">{fmt(items_total)}</span>
</div>""", unsafe_allow_html=True)

                    # Preview items
                    for i, item in enumerate(cur_items[:8]):
                        item_name  = item.get("name", f"Item {i+1}")
                        item_total = float(item.get("total_price") or item.get("unit_price", 0))
                        item_qty   = item.get("quantity", 1)
                        st.markdown(
                            f"<div style='display:flex;justify-content:space-between;"
                            f"padding:4px 0;color:#c5c6d0;font-size:0.88rem;'>"
                            f"<span>• {item_name} × {item_qty}</span>"
                            f"<span style='color:#fc5c65;'>{fmt(item_total)}</span></div>",
                            unsafe_allow_html=True
                        )
                    if len(cur_items) > 8:
                        st.markdown(f"<div style='color:#7f8090;font-size:0.8rem;'>…and {len(cur_items)-8} more</div>",
                                    unsafe_allow_html=True)

                    if st.button("✅ Add All Items as Expenses", key=f"{skey}_add_items",
                                 use_container_width=True):
                        bill_date_str = str(cur_date) if not isinstance(cur_date, str) else cur_date
                        resolved = cur_cat if cur_cat in categories else "Others"
                        pm_clean = cur_pm if cur_pm in ["Cash","Credit Card","Debit Card",
                                                         "UPI","Net Banking","Wallet","Cheque","Other"]\
                                          else "Cash"
                        added_count = 0
                        for item in cur_items:
                            item_name  = item.get("name", "Bill Item")
                            item_amt   = float(item.get("total_price") or
                                               item.get("unit_price", 0))
                            item_qty   = item.get("quantity", 1)
                            if item_amt <= 0:
                                continue
                            db.add_expense(dict(
                                title=f"{item_name} × {item_qty}  [{cur_store}]",
                                amount=item_amt,
                                category=resolved,
                                date=bill_date_str,
                                description=f"Line item from bill: {cur_store} (via {fname})",
                                payment_method=pm_clean,
                                tags="ai-import,bill,line-item",
                                ai_analyzed=1,
                            ))
                            added_count += 1
                        st.session_state[f"{skey}_added"] = True
                        st.success(f"✅ {added_count} expense(s) added from {cur_store}!")
                        st.balloons()
                        st.rerun()

                # Option C — add only specific items
                if cur_items:
                    st.markdown("#### Option C — Pick Which Items to Add")
                    selected_items = []
                    for i, item in enumerate(cur_items):
                        item_name  = item.get("name", f"Item {i+1}")
                        item_total = float(item.get("total_price") or item.get("unit_price", 0))
                        item_qty   = item.get("quantity", 1)
                        label = f"{item_name} × {item_qty}  —  {fmt(item_total)}"
                        if st.checkbox(label, key=f"{skey}_chk_{i}", value=True):
                            selected_items.append(item)

                    if selected_items:
                        sel_total = sum(
                            float(x.get("total_price") or x.get("unit_price", 0))
                            for x in selected_items
                        )
                        st.markdown(f"Selected: **{len(selected_items)} item(s)** · "
                                    f"Total: **{fmt(sel_total)}**")
                        if st.button(f"✅ Add {len(selected_items)} Selected Item(s)",
                                     key=f"{skey}_add_selected", use_container_width=True):
                            bill_date_str = str(cur_date) if not isinstance(cur_date, str) else cur_date
                            resolved = cur_cat if cur_cat in categories else "Others"
                            pm_clean = cur_pm if cur_pm in ["Cash","Credit Card","Debit Card",
                                                             "UPI","Net Banking","Wallet","Cheque","Other"]\
                                              else "Cash"
                            for item in selected_items:
                                item_name = item.get("name", "Bill Item")
                                item_amt  = float(item.get("total_price") or
                                                  item.get("unit_price", 0))
                                item_qty  = item.get("quantity", 1)
                                if item_amt <= 0:
                                    continue
                                db.add_expense(dict(
                                    title=f"{item_name} × {item_qty}  [{cur_store}]",
                                    amount=item_amt,
                                    category=resolved,
                                    date=bill_date_str,
                                    description=f"Selected line item from {cur_store} (via {fname})",
                                    payment_method=pm_clean,
                                    tags="ai-import,bill,line-item",
                                    ai_analyzed=1,
                                ))
                            st.success(f"✅ {len(selected_items)} selected item(s) added!")
                            st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
def _show_analysis_history():
    analyses = db.get_analyses()
    if not analyses:
        return
    st.markdown("### 🕒 Previous Bill Analyses")
    for a in analyses[:15]:
        analysis = a.get("analysis", {})
        store    = analysis.get("store_name", a["file_name"])
        total    = a["total_amount"]
        ts       = a["created_at"][:16]
        badge    = "✅ Imported" if a.get("imported") else ""
        items_n  = len(analysis.get("items", []))
        cat      = analysis.get("category", "")
        st.markdown(f"""
<div class="bill-card" style="display:flex;justify-content:space-between;align-items:center;">
  <div>
    <div style="color:#e8eaf6;font-weight:600;">{store}</div>
    <div style="color:#9e9fbd;font-size:0.78rem;">
      {a['file_name']} · {ts}
      {" · <span style='background:#27ae60;color:#fff;border-radius:10px;padding:1px 8px;font-size:0.72rem;'>"+badge+"</span>" if badge else ""}
    </div>
  </div>
  <div style="text-align:right;">
    <div style="color:#fc5c65;font-weight:700;font-size:1rem;">{fmt(total)}</div>
    <div style="color:#9e9fbd;font-size:0.75rem;">{cat}{" · " + str(items_n) + " items" if items_n else ""}</div>
  </div>
</div>""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# SETTINGS
# ─────────────────────────────────────────────────────────────────────────────
def page_settings():
    st.title("⚙️ Settings")
    tab_api, tab_prefs, tab_cats = st.tabs(
        ["🔑 Gemini API", "🌍 Preferences", "🏷️ Categories"]
    )

    with tab_api:
        st.markdown("### Google Gemini API Key")
        st.markdown(
            "Get your free API key at [aistudio.google.com](https://aistudio.google.com/app/apikey)"
        )
        current_key = db.get_setting("gemini_api_key", "")
        display_key = ("*" * (len(current_key) - 8) + current_key[-8:]) if len(current_key) > 8 else ""
        if display_key:
            st.success(f"✅ API key configured: `{display_key}`")
        else:
            st.warning("⚠️ No API key set. AI features are disabled.")

        new_key = st.text_input("Enter / Replace API Key", type="password",
                                placeholder="AIza…")
        if st.button("💾 Save API Key", type="primary"):
            if new_key.strip():
                try:
                    test_svc = GeminiService(new_key.strip())
                    db.set_setting("gemini_api_key", new_key.strip())
                    st.session_state.gemini = test_svc
                    st.success("✅ API key saved and validated!")
                except Exception as e:
                    st.error(f"❌ Invalid key: {e}")
            else:
                st.error("Please enter a valid API key.")

        if current_key and st.button("🗑️ Clear API Key", type="secondary"):
            db.set_setting("gemini_api_key", "")
            st.session_state.gemini = None
            st.success("API key cleared.")
            st.rerun()

    with tab_prefs:
        st.markdown("### Currency")
        cur_code = db.get_setting("currency", "INR")
        codes = list(CURRENCY_SYMBOLS.keys())
        cur_idx = codes.index(cur_code) if cur_code in codes else 0
        new_cur = st.selectbox("Currency", codes, index=cur_idx,
                               format_func=lambda c: f"{CURRENCY_SYMBOLS[c]} {c}")
        if st.button("💾 Save Preferences", type="primary"):
            db.set_setting("currency", new_cur)
            st.success("✅ Preferences saved!")

        st.markdown("### Export All Data")
        all_exp = db.get_expenses()
        all_inc = db.get_income()
        if all_exp or all_inc:
            try:
                xl = export_to_excel(all_exp or [], all_inc or [])
                st.download_button("⬇ Export Everything (Excel)", xl,
                                   "expense_tracker_backup.xlsx",
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                   use_container_width=True)
            except Exception:
                pass

    with tab_cats:
        st.markdown("### Manage Categories")
        cats = db.get_categories()
        # display current
        for cat in cats:
            cc1, cc2, cc3 = st.columns([3, 1, 1])
            with cc1:
                st.markdown(f"{cat['icon']} **{cat['name']}**")
            with cc2:
                bgt = st.number_input("Budget", min_value=0.0, step=100.0,
                                      value=float(cat.get('monthly_budget') or 0),
                                      key=f"cb_{cat['name']}",
                                      label_visibility="collapsed")
                if st.button("💾", key=f"cs_{cat['name']}"):
                    db.update_category_budget(cat['name'], bgt)
                    st.success(f"Budget for {cat['name']} updated.")
            with cc3:
                if st.button("🗑️", key=f"cd_{cat['name']}"):
                    db.delete_category(cat['name'])
                    st.rerun()

        st.markdown("### ➕ Add New Category")
        with st.form("cat_form", clear_on_submit=True):
            nc1, nc2, nc3, nc4 = st.columns([2, 1, 1, 1])
            with nc1:
                new_cat_name  = st.text_input("Category Name")
            with nc2:
                new_cat_icon  = st.text_input("Icon (emoji)", value="📦")
            with nc3:
                new_cat_color = st.color_picker("Color", value="#808080")
            with nc4:
                st.markdown("<br>", unsafe_allow_html=True)
                add_cat = st.form_submit_button("Add", type="primary",
                                                use_container_width=True)
            if add_cat and new_cat_name:
                ok = db.add_category(new_cat_name, new_cat_color, new_cat_icon)
                if ok:
                    st.success(f"✅ Category '{new_cat_name}' added!")
                    st.rerun()
                else:
                    st.error("Category already exists.")

# ─────────────────────────────────────────────────────────────────────────────
# ROUTER
# ─────────────────────────────────────────────────────────────────────────────
def main():
    sidebar()
    page = st.session_state.page
    if   page == "Dashboard":       page_dashboard()
    elif page == "Add Expense":     page_add_expense()
    elif page == "All Expenses":    page_all_expenses()
    elif page == "Income":          page_income()
    elif page == "Budget":          page_budget()
    elif page == "Analytics":       page_analytics()
    elif page == "AI Bill Analyzer": page_bill_analyzer()
    elif page == "Settings":        page_settings()
    else:
        page_dashboard()

if __name__ == "__main__":
    main()
