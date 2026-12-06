from pathlib import Path
import streamlit as st
import duckdb
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

# ─────────────────────────────────────────────────────────────
# LOAD & PREPROCESS DATA
# ─────────────────────────────────────────────────────────────

db_path = Path(__file__).resolve().parents[1] / 'dbt_project' / 'ecommerce.duckdb'
if not db_path.exists():
    st.error('Build the dbt project before launching the dashboard.')
    st.stop()
con = duckdb.connect(str(db_path), read_only=True)
df = con.execute("SELECT * FROM fct_customer_personalities").fetchdf()
con.close()

# Churn flag: customers with recency > 60 are considered churned
df['is_churned'] = (df['recency'] > 60).astype(int)

# Enrich data
df['age'] = 2014 - df['year_birth']  # approximate age at historical dataset reference year
df['age_group'] = pd.cut(df['age'], bins=[0, 30, 40, 50, 60, 100], labels=["<30", "30–39", "40–49", "50–59", "60+"], right=False)
df['income_group'] = pd.cut(df['income'], bins=[0, 30000, 60000, 90000, 120000, float('inf')],
                            labels=["<30k", "30–60k", "60–90k", "90–120k", "120k+"], right=False)
df['children_at_home'] = df['kidhome'] + df['teenhome']

# ─────────────────────────────────────────────────────────────
# SIDEBAR FILTERS
# ─────────────────────────────────────────────────────────────

st.sidebar.header("Filters")
edu_options = df['education'].unique().tolist()
selected_edu = st.sidebar.multiselect("Education Level", edu_options, default=edu_options)
df = df[df['education'].isin(selected_edu)]

# ─────────────────────────────────────────────────────────────
# DASHBOARD LAYOUT
# ─────────────────────────────────────────────────────────────

st.title("Customer Inactivity Dashboard")
st.caption('Inactivity proxy: more than 60 days since last purchase; not observed subscription cancellation. Approximate age uses 2014 as the historical reference year.')
if df.empty:
    st.info('Select at least one education group to display results.')
    st.stop()

# ─────────────────────────────────────────────────────────────
# KEY METRICS
# ─────────────────────────────────────────────────────────────

st.header("Key Metrics")
total_customers = len(df)
churned = df['is_churned'].sum()
churn_rate = churned / total_customers

col1, col2, col3 = st.columns(3)
col1.metric("Total Customers", f"{total_customers:,}")
col2.metric("Inactive", f"{churned:,}")
col3.metric("Inactivity Rate", f"{churn_rate:.1%}")

# ─────────────────────────────────────────────────────────────
# CHURN OVERVIEW PIE CHART
# ─────────────────────────────────────────────────────────────

st.header("Inactivity Overview")
churn_counts = df['is_churned'].value_counts().reindex([0, 1], fill_value=0)

fig, ax = plt.subplots()
ax.pie(churn_counts, labels=["Active", "Inactive"], autopct='%1.1f%%', startangle=90)
ax.axis('equal')
st.pyplot(fig)
plt.close(fig)

# ─────────────────────────────────────────────────────────────
# CHURN BREAKDOWNS
# ─────────────────────────────────────────────────────────────

st.header("Inactivity by Demographics")

def plot_churn_rate(group_col, title, xlabel):
    churn_group = df.groupby(group_col, observed=True)['is_churned'].mean().sort_index()
    fig, ax = plt.subplots()
    bars = ax.bar(churn_group.index.astype(str), churn_group.values, color='skyblue')
    ax.set_ylabel("Inactivity Rate")
    ax.set_ylim(0, 1)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    for bar in bars:
        height = bar.get_height()
        ax.annotate(f'{height:.1%}', xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 3), textcoords="offset points",
                    ha='center', va='bottom')
    st.pyplot(fig)
    plt.close(fig)

plot_churn_rate('age_group', "Inactivity Rate by Age Group", "Age Group")
plot_churn_rate('income_group', "Inactivity Rate by Income Group", "Income Group")
plot_churn_rate('children_at_home', "Inactivity Rate by Children at Home", "Children at Home")
plot_churn_rate('education', "Inactivity Rate by Education", "Education Level")

