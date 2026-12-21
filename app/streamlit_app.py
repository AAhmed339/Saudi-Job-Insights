"""Saudi Job Insights: Streamlit app over the SQLite warehouse (bilingual, RTL-aware)."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from i18n import t  # noqa: E402

from saudijobs import config  # noqa: E402
from saudijobs.skills import extract_skills, role_family  # noqa: E402

st.set_page_config(page_title="Saudi Job Insights", page_icon="📊", layout="wide")

GREEN, DEEP, SAND, CREAM, INK, CLAY, MUTED = "#006C35", "#004D26", "#C8A96A", "#FAF7F0", "#1F2A24", "#B5562C", "#6B7A70"
NUM = re.compile(r"[+\-−]?\d[\d,.]*%?")
SEQ = [GREEN, SAND, CLAY, "#4E8F6A", "#8C6D3F", "#2F5D50", "#D9C39A", "#7A3E22"]


def css(rtl: bool) -> None:
    d, a = ("rtl", "right") if rtl else ("ltr", "left")
    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800&family=Inter:wght@400;600;800&display=swap');
html, body, [class*="css"], .stMarkdown, button, input, textarea, select {{ font-family: {'Tajawal' if rtl else 'Inter'}, 'Tajawal', sans-serif; }}
[data-testid="stMainBlockContainer"] {{ direction: {d}; text-align: {a}; padding-top: 3.4rem; max-width: 1250px; }}
.js-plotly-plot, [data-testid="stDataFrame"], [data-testid="stSlider"], [data-testid="stCode"] {{ direction: ltr; }}
.hero {{ background: {GREEN}; background-image: repeating-linear-gradient(135deg, rgba(255,255,255,.05) 0 12px, transparent 12px 24px);
  color: {CREAM}; border-radius: 6px; padding: 20px 26px; margin-bottom: 12px; border-{'right' if rtl else 'left'}: 10px solid {SAND}; }}
.hero h1 {{ color: white; font-weight: 800; font-size: 1.9rem; margin: 0; padding: 0; letter-spacing: -.01em; }}
.hero p {{ margin: 4px 0 0 0; color: #E8DFC9; }}
div[role="radiogroup"] {{ gap: 4px; flex-wrap: wrap; }}
div[role="radiogroup"] > label {{ background: white; border: 1px solid #E2D6BC; border-radius: 4px; padding: 4px 12px; gap: 6px; }}
div[role="radiogroup"] > label:has(input:checked) {{ background: {INK}; border-color: {INK}; }}
div[role="radiogroup"] > label:has(input:checked) p {{ color: {SAND}; font-weight: 700; }}
.kpi {{ background: white; border-top: 4px solid {GREEN}; border-radius: 4px; padding: 12px 14px; box-shadow: 0 1px 2px rgba(0,0,0,.06); min-height: 104px; margin-bottom: 12px; }}
.kpi.alt {{ border-top-color: {SAND}; }} .kpi.warn {{ border-top-color: {CLAY}; }}
.kpi .l {{ font-size: .8rem; color: {MUTED}; text-transform: none; }}
.kpi .v {{ font-size: 1.7rem; font-weight: 800; color: {INK}; line-height: 1.25; direction: ltr; unicode-bidi: isolate; }}
.kpi .d {{ font-size: .8rem; color: {GREEN}; }}
.kpi .d bdi {{ direction: ltr; unicode-bidi: isolate; }}
[data-testid="stDecoration"] {{ display: none; }}
header[data-testid="stHeader"] {{ background: transparent; }}
.kpi .d.neg {{ color: {CLAY}; }}
.note {{ background: #F3ECDD; border-{'right' if rtl else 'left'}: 4px solid {SAND}; padding: 8px 12px; border-radius: 4px; font-size: .88rem; margin: 6px 0 10px 0; }}
.sec {{ font-weight: 800; color: {DEEP}; font-size: 1.1rem; margin: 14px 0 4px 0; }}
.footer {{ color: {MUTED}; font-size: .78rem; margin-top: 28px; text-align: center; border-top: 1px solid #E2D6BC; padding-top: 10px; }}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def db_path() -> str:
    if not config.DB_PATH.exists():
        from saudijobs import warehouse
        warehouse.build()
    return str(config.DB_PATH)


@st.cache_data
def q(sql: str) -> pd.DataFrame:
    with sqlite3.connect(db_path()) as con:
        return pd.read_sql_query(sql, con)


@st.cache_data
def metrics() -> dict:
    p = config.REPORTS / "metrics.json"
    return json.loads(p.read_text("utf-8")) if p.exists() else {}


def fig_style(fig: go.Figure, h: int = 360) -> go.Figure:
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=30, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="white",
                      font=dict(family="Tajawal, Inter, sans-serif", color=INK), legend=dict(orientation="h", y=-0.18, title=None),
                      colorway=SEQ)
    fig.update_xaxes(gridcolor="#EEE7D8", nticks=14)
    fig.update_yaxes(gridcolor="#EEE7D8")
    return fig


def kpi(col, label: str, value: str, delta: str = "", kind: str = "", neg: bool = False) -> None:
    # Keep signed numbers such as "+8.7%" in left-to-right order inside Arabic text.
    delta = NUM.sub(lambda m: f"<bdi>{m.group(0)}</bdi>", delta)
    col.markdown(f'<div class="kpi {kind}"><div class="l">{label}</div><div class="v">{value}</div>'
                 f'<div class="d {"neg" if neg else ""}">{delta}</div></div>', unsafe_allow_html=True)


def nat_colors(ar: bool) -> dict:
    return {t("saudi", ar): GREEN, t("non_saudi", ar): SAND, t("male", ar): DEEP, t("female", ar): CLAY,
            "Saudi Arabia": GREEN, "United Arab Emirates": SAND}


def name_col(ar: bool) -> str:
    return "name_ar" if ar else "name_en"


def fmt_int(x: float) -> str:
    return f"{x:,.0f}"


# ------------------------------------------------------------------ pages
def page_overview(ar: bool) -> None:
    k = metrics().get("kpis", {})
    st.caption(f"{t('latest', ar)}: {k.get('period', '')}")
    c = st.columns(4)
    kpi(c[0], t("workers", ar), f"{k['workers'] / 1e6:.2f}M", f"{k['workers_yoy_pct']:+.1f}% {t('yoy', ar)}")
    kpi(c[1], t("saudi_workers", ar), f"{k['saudi_workers'] / 1e6:.2f}M", f"{k['saudi_workers_yoy_pct']:+.1f}% {t('yoy', ar)}")
    kpi(c[2], t("saudization", ar), f"{k['saudization_pct']:.1f}%", kind="alt")
    kpi(c[3], t("female_saudi", ar), f"{k['female_share_of_saudi_workers_pct']:.1f}%", kind="alt")
    c = st.columns(4)
    kpi(c[0], t("unemp", ar), f"{k['saudi_unemployment_pct']:.1f}%", f"{k['saudi_unemployment_change_pp_since_2021Q1']:+.1f} {t('pp', ar)} {t('since21', ar)}", "warn")
    kpi(c[1], t("unemp_f", ar), f"{k['saudi_female_unemployment_pct']:.1f}%", kind="warn")
    kpi(c[2], t("new_part", ar), fmt_int(k["new_participants"]), f"{t('saudi_new', ar)}: {k['saudi_share_of_new_participants_pct']:.0f}%")
    kpi(c[3], t("ict", ar), fmt_int(k["ict_sector_workers"]), f"{k['ict_sector_yoy_pct']:+.0f}% {t('yoy', ar)}")

    nat = q("SELECT period, workers, saudi_workers, saudization_pct FROM v_national_quarter ORDER BY period")
    a, b = st.columns([3, 2])
    with a:
        st.markdown(f'<div class="sec">{t("trend_workers", ar)}</div>', unsafe_allow_html=True)
        fig = go.Figure()
        fig.add_bar(x=nat.period, y=nat.workers / 1e6, name=f"{t('workers', ar)} ({t('millions', ar)})", marker_color="#D9CBA8")
        fig.add_scatter(x=nat.period, y=nat.saudization_pct, name=f"{t('saudization', ar)} %", yaxis="y2", line=dict(color=GREEN, width=3))
        fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False, ticksuffix="%"))
        st.plotly_chart(fig_style(fig), use_container_width=True)
    with b:
        st.markdown(f'<div class="sec">{t("trend_unemp", ar)}</div>', unsafe_allow_html=True)
        u = q("SELECT period, sex, value FROM fact_unemployment_series WHERE nationality='Saudi' ORDER BY period")
        u["sex"] = u.sex.map({"Total": t("total", ar), "Male": t("male", ar), "Female": t("female", ar)})
        fig = px.line(u, x="period", y="value", color="sex",
                      color_discrete_map={t("total", ar): GREEN, t("female", ar): CLAY, t("male", ar): SAND})
        fig.update_traces(line_width=3)
        fig.update_yaxes(ticksuffix="%", title=None)
        fig.update_xaxes(title=None)
        st.plotly_chart(fig_style(fig), use_container_width=True)


def page_regions(ar: bool) -> None:
    n = name_col(ar)
    reg = pd.read_csv(config.EXPORT_DIR / "region_profile_latest.csv") if (config.EXPORT_DIR / "region_profile_latest.csv").exists() else None
    st.markdown(f'<div class="sec">{t("region_table", ar)}</div>', unsafe_allow_html=True)
    if reg is not None:
        show = reg[[n, "workers", "saudization_pct", "female_pct", "hiring_rate_pct", "saudi_share_of_new_pct", "saudi_unemployment_pct"]]
        show.columns = [t("region", ar), t("workers", ar), t("saudization", ar) + " %", t("female", ar) + " %",
                        t("hiring_rate", ar) + " %", t("saudi_new", ar) + " %", t("unemp", ar) + " %"]
        st.dataframe(show.style.format({show.columns[1]: "{:,.0f}"} | {c: "{:.1f}" for c in show.columns[2:]})
                     .background_gradient(subset=[show.columns[2]], cmap="Greens"), hide_index=True, use_container_width=True, height=493)
        st.download_button(t("download_csv", ar), show.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"saudi_regions_{metrics().get('kpis', {}).get('period', 'latest')}.csv", mime="text/csv",
                           key="regcsv")
    else:
        st.warning(t("no_export", ar))
    a, b = st.columns(2)
    with a:
        st.markdown(f'<div class="sec">{t("region_trend", ar)}</div>', unsafe_allow_html=True)
        rq = q("SELECT period, region_code, name_en, name_ar, saudization_pct FROM v_region_quarter ORDER BY period")
        names = rq.drop_duplicates("region_code")[n].tolist()
        pick = st.multiselect(t("pick_regions", ar), names, default=names[:4], key="regpick")
        fig = px.line(rq[rq[n].isin(pick)], x="period", y="saudization_pct", color=n, color_discrete_sequence=SEQ)
        fig.update_yaxes(ticksuffix="%", title=None)
        fig.update_xaxes(title=None)
        st.plotly_chart(fig_style(fig), use_container_width=True)
    with b:
        st.markdown(f'<div class="sec">{t("scatter", ar)}</div>', unsafe_allow_html=True)
        if reg is not None:
            fig = px.scatter(reg, x="saudi_unemployment_pct", y="hiring_rate_pct", size="workers", text=n, size_max=48,
                             color_discrete_sequence=[GREEN])
            fig.update_traces(textposition="top center", marker=dict(opacity=.7, line=dict(color=DEEP, width=1)))
            fig.update_xaxes(title=t("unemp", ar) + " %")
            fig.update_yaxes(title=t("hiring_rate", ar) + " %")
            st.plotly_chart(fig_style(fig), use_container_width=True)
            r = metrics().get("regional", {}).get("spearman_unemployment_vs_hiring_rate", {})
            if r:
                st.markdown(f'<div class="note">Spearman ρ = {r["rho"]} (95% bootstrap CI {r["bootstrap_ci95"][0]} to {r["bootstrap_ci95"][1]}, '
                            f'n = 13). {"ارتباط ضعيف غير حاسم مع 13 منطقة فقط." if ar else "Weak and inconclusive with only 13 regions."}</div>',
                            unsafe_allow_html=True)
    st.markdown(f'<div class="sec">{t("region_activity", ar)}</div>', unsafe_allow_html=True)
    ra = q(f"""SELECT r.{n} AS region, a.{n} AS activity, f.value FROM fact_region_activity f
              JOIN dim_region r USING (region_code) JOIN dim_activity a USING (activity_code)
              WHERE f.period = (SELECT MAX(period) FROM fact_region_activity)""")
    piv = ra.pivot_table(index="activity", columns="region", values="value", aggfunc="sum")
    piv = (piv / piv.sum() * 100).round(1)
    piv = piv.loc[piv.mean(axis=1).sort_values(ascending=False).index]
    fig = px.imshow(piv, color_continuous_scale=["#FAF7F0", SAND, GREEN, DEEP], aspect="auto", text_auto=True)
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=None)
    st.plotly_chart(fig_style(fig, 620), use_container_width=True)


def page_occ(ar: bool) -> None:
    n = name_col(ar)
    a, b = st.columns(2)
    with a:
        st.markdown(f'<div class="sec">{t("occ_mix", ar)}</div>', unsafe_allow_html=True)
        o = q(f"""SELECT d.{n} AS occupation, f.nationality, f.value FROM fact_insured_occupation f JOIN dim_occupation d USING (occupation_code)
                  WHERE f.sex='Total' AND f.nationality IN ('Saudi','Non-Saudi') AND f.period=(SELECT MAX(period) FROM fact_insured_occupation)""")
        o["share"] = o.value / o.groupby("nationality").value.transform("sum") * 100
        o["nationality"] = o.nationality.map({"Saudi": t("saudi", ar), "Non-Saudi": t("non_saudi", ar)})
        fig = px.bar(o, y="occupation", x="share", color="nationality", barmode="group", orientation="h",
                     color_discrete_map=nat_colors(ar))
        fig.update_xaxes(ticksuffix="%", title=None)
        fig.update_yaxes(title=None, categoryorder="total ascending")
        st.plotly_chart(fig_style(fig, 440), use_container_width=True)
    with b:
        st.markdown(f'<div class="sec">{t("new_occ", ar)}</div>', unsafe_allow_html=True)
        no = q(f"""WITH l AS (SELECT DISTINCT period FROM fact_new_occupation ORDER BY period DESC LIMIT 4)
                   SELECT d.{n} AS occupation, f.nationality, SUM(f.value) AS value FROM fact_new_occupation f JOIN dim_occupation d USING (occupation_code)
                   WHERE f.sex='Total' AND f.nationality IN ('Saudi','Non-Saudi') AND f.period IN (SELECT period FROM l)
                   GROUP BY occupation, f.nationality""")
        no["nationality"] = no.nationality.map({"Saudi": t("saudi", ar), "Non-Saudi": t("non_saudi", ar)})
        fig = px.bar(no, y="occupation", x="value", color="nationality", orientation="h", color_discrete_map=nat_colors(ar))
        fig.update_yaxes(title=None, categoryorder="total ascending")
        fig.update_xaxes(title=None)
        st.plotly_chart(fig_style(fig, 440), use_container_width=True)
    st.markdown(f'<div class="sec">{t("sectors", ar)}</div>', unsafe_allow_html=True)
    s = q(f"""SELECT {n} AS activity, workers, saudi_workers, saudization_pct, yoy_growth_pct FROM v_activity_quarter
              WHERE period=(SELECT MAX(period) FROM fact_insured_activity) ORDER BY workers DESC""")
    s.columns = [t("sectors", ar), t("workers", ar), t("saudi_workers", ar), t("saudization", ar) + " %", t("yoy", ar) + " %"]
    st.dataframe(s.style.format({s.columns[1]: "{:,.0f}", s.columns[2]: "{:,.0f}", s.columns[3]: "{:.1f}", s.columns[4]: "{:+.1f}"})
                 .bar(subset=[s.columns[3]], color="#B9D8C4"), hide_index=True, use_container_width=True)
    st.markdown('<div class="note">' + ("القطاع «أخرى / غير محدد» نما بشدة بسبب إعادة تصنيف في السجلات؛ يُستبعد من ترتيب النمو."
                                        if ar else "“Other / not specified” grew sharply because of reclassification in the register; it is excluded from growth rankings.")
                + "</div>", unsafe_allow_html=True)
    st.markdown(f'<div class="sec">{t("ict_trend", ar)}</div>', unsafe_allow_html=True)
    ict = q("SELECT period, workers, saudization_pct FROM v_activity_quarter WHERE activity_code='J' ORDER BY period")
    prof = q("""SELECT period, 100.0*SUM(CASE WHEN nationality='Saudi' THEN value END)/SUM(CASE WHEN nationality='Total' THEN value END) AS sp
                FROM fact_insured_occupation WHERE occupation_code='2' AND sex='Total' GROUP BY period ORDER BY period""")
    fig = go.Figure()
    fig.add_bar(x=ict.period, y=ict.workers, name=t("ict", ar), marker_color="#D9CBA8")
    fig.add_scatter(x=ict.period, y=ict.saudization_pct, name="ICT " + t("saudization", ar) + " %", yaxis="y2", line=dict(color=GREEN, width=3))
    fig.add_scatter(x=prof.period, y=prof.sp, name=t("prof_saud", ar) + " %", yaxis="y2", line=dict(color=CLAY, width=3, dash="dot"))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False, ticksuffix="%"))
    st.plotly_chart(fig_style(fig), use_container_width=True)


EDU_AR = {"No schooling": "بدون تعليم", "Early childhood education": "تعليم الطفولة المبكرة", "Primary education": "ابتدائي",
          "Lower secondary education": "متوسط", "Upper secondary education": "ثانوي", "Post-secondary non-tertiary education": "دبلوم بعد الثانوي",
          "Short-cycle tertiary education": "دبلوم عالٍ قصير", "Bachelor’s or equivalent level": "بكالوريوس", "Master’s or equivalent level": "ماجستير",
          "Doctoral or equivalent level": "دكتوراه", "Agriculture": "الزراعة", "Industry": "الصناعة", "Services": "الخدمات", "Undefined": "غير محدد", "Total": "الإجمالي"}
EDU_ORDER = list(EDU_AR)[:10]


def page_wages(ar: bool) -> None:
    w = q("SELECT breakdown, member, nationality, sex, value FROM fact_wage WHERE period=(SELECT MAX(period) FROM fact_wage)")
    k = metrics().get("kpis", {})
    c = st.columns(3)
    kpi(c[0], t("wage_saudi", ar), fmt_int(k["avg_wage_saudi_sar"]))
    kpi(c[1], t("wage_non_saudi", ar), fmt_int(k["avg_wage_non_saudi_sar"]), kind="alt")
    kpi(c[2], t("wage_ratio", ar), f"{k['avg_wage_ratio_saudi_to_non_saudi']:.2f}×", kind="alt")
    st.markdown(f'<div class="note">{t("wage_note", ar)}</div>', unsafe_allow_html=True)
    lab = (lambda m: EDU_AR.get(m, m)) if ar else (lambda m: m)
    a, b = st.columns([3, 2])
    with a:
        st.markdown(f'<div class="sec">{t("wage_edu", ar)}</div>', unsafe_allow_html=True)
        e = w[(w.breakdown == "education") & (w.sex == "Total") & (w.nationality != "Total") & (w.member != "Total")].copy()
        e["order"] = e.member.map({m: i for i, m in enumerate(EDU_ORDER)})
        e = e.sort_values("order")
        e["member"] = e.member.map(lab)
        e["nationality"] = e.nationality.map({"Saudi": t("saudi", ar), "Non-Saudi": t("non_saudi", ar)})
        fig = px.bar(e, y="member", x="value", color="nationality", barmode="group", orientation="h", color_discrete_map=nat_colors(ar))
        fig.update_yaxes(title=None, autorange="reversed")
        fig.update_xaxes(title=None, tickformat=",")
        st.plotly_chart(fig_style(fig, 470), use_container_width=True)
    with b:
        st.markdown(f'<div class="sec">{t("wage_act", ar)}</div>', unsafe_allow_html=True)
        g = w[(w.breakdown == "activity_group") & (w.nationality == "Saudi") & (w.sex != "Total") & (~w.member.isin(["Total", "Undefined"]))].copy()
        g["member"] = g.member.map(lab)
        g["sex"] = g.sex.map({"Male": t("male", ar), "Female": t("female", ar)})
        fig = px.bar(g, x="member", y="value", color="sex", barmode="group", color_discrete_map=nat_colors(ar))
        fig.update_xaxes(title=None)
        fig.update_yaxes(title=None, tickformat=",")
        st.plotly_chart(fig_style(fig, 400), use_container_width=True)
        st.caption("السعوديون فقط، حسب الجنس" if ar else "Saudi employees only, by sex")


def page_trends(ar: bool) -> None:
    m = metrics()
    f = m.get("forecast", {})
    nat = q("SELECT period, saudi_workers FROM v_national_quarter ORDER BY period")
    fc = pd.DataFrame(f.get("values", []))
    st.markdown(f'<div class="sec">{t("forecast", ar)}</div>', unsafe_allow_html=True)
    fig = go.Figure()
    fig.add_scatter(x=nat.period, y=nat.saudi_workers, name=t("saudi_workers", ar), line=dict(color=GREEN, width=3))
    if len(fc):
        fig.add_scatter(x=list(fc.period) + list(fc.period[::-1]), y=list(fc.upper_80) + list(fc.lower_80[::-1]), fill="toself",
                        fillcolor="rgba(181,86,44,.15)", line=dict(width=0), mode="lines", name="80%", hoverinfo="skip")
        fig.add_scatter(x=fc.period, y=fc.forecast, name=f.get("best_model", ""), line=dict(color=CLAY, width=3, dash="dash"))
    fig.update_yaxes(tickformat=",")
    st.plotly_chart(fig_style(fig, 380), use_container_width=True)
    st.markdown('<div class="note">' + (
        f"النموذج المختار: {f.get('best_model')} بأقل متوسط خطأ في الاختبار الرجعي. الفاصل تجريبي من أخطاء الاختبار؛ النموذج قلّل التقدير تاريخيًا لذا يقع الفاصل فوق الخط. لا يتضمن تغيير المنهجية في 2023 أو الصدمات السياساتية."
        if ar else f"Selected model: {f.get('best_model')} (lowest backtest MAPE). The interval is empirical from backtest errors; the model has historically under-forecast, so the band sits above the line. Methodology change in 2023 and policy shocks are not modelled.")
        + "</div>", unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        st.markdown(f'<div class="sec">{t("backtest", ar)}</div>', unsafe_allow_html=True)
        bt = pd.DataFrame(f.get("mape_by_model_h", {})).T
        bt["mean"] = pd.Series(f.get("mape_by_model", {}))
        st.dataframe(bt.sort_values("mean").style.format("{:.2f}").highlight_min(axis=0, color="#CFE5D6"), use_container_width=True)
    with b:
        st.markdown(f'<div class="sec">{t("trend_tests", ar)}</div>', unsafe_allow_html=True)
        tr = pd.DataFrame(m.get("trends", {})).T[["start", "end", "n", "kendall_tau", "p_value", "theil_sen_slope_per_quarter", "slope_ci95"]]
        st.dataframe(tr, use_container_width=True)


def page_skills(ar: bool) -> None:
    m = metrics().get("postings", {})
    st.markdown(f'<div class="note">{t("sample_note", ar)}</div>', unsafe_allow_html=True)
    c = st.columns(3)
    d = m.get("saudi_data_ai_bi_share", {})
    kpi(c[0], t("data_ai_share", ar), f"{d.get('p', 0) * 100:.1f}%", f"95% CI {d['wilson_ci95'][0] * 100:.1f}–{d['wilson_ci95'][1] * 100:.1f}% · n={d['n']}")
    no = m.get("nationals_only_share", {})
    kpi(c[1], t("nat_only", ar) + " (SA)", f"{no['saudi']['p'] * 100:.1f}%", f"UAE {no['uae']['p'] * 100:.1f}% · Cohen's h {no['cohens_h']}", "alt")
    clf = metrics().get("role_classifier", {}).get("blind_test_v2", {})
    kpi(c[2], t("clf_quality", ar), f"{clf.get('accuracy', 0) * 100:.0f}%", f"macro-F1 {clf.get('macro_f1', 0):.2f} · baseline {clf.get('majority_baseline_accuracy', 0) * 100:.0f}% · n={clf.get('n')}", "alt")
    st.markdown(f'<div class="note">{t("salary_note", ar)}</div>', unsafe_allow_html=True)
    p = q("SELECT country, role_family FROM fact_posting WHERE country IN ('Saudi Arabia','United Arab Emirates')")
    a, b = st.columns(2)
    with a:
        st.markdown(f'<div class="sec">{t("roles", ar)}</div>', unsafe_allow_html=True)
        r = p.groupby(["country", "role_family"]).size().reset_index(name="n")
        r["share"] = r.n / r.groupby("country").n.transform("sum") * 100
        fig = px.bar(r, y="role_family", x="share", color="country", barmode="group", orientation="h", color_discrete_map=nat_colors(ar))
        fig.update_yaxes(title=None, categoryorder="total ascending")
        fig.update_xaxes(title=None, ticksuffix="%")
        st.plotly_chart(fig_style(fig, 520), use_container_width=True)
        rm = m.get("role_mix_saudi_vs_uae", {})
        st.caption(f"χ²={rm.get('chi2')}, dof={rm.get('dof')}, p={rm.get('p_value')}, Cramér's V={rm.get('cramers_v')}")
    with b:
        st.markdown(f'<div class="sec">{t("top_skills", ar)}</div>', unsafe_allow_html=True)
        ctry = st.selectbox(t("country", ar), ["All", "Saudi Arabia", "United Arab Emirates"], key="skillctry")
        where = "" if ctry == "All" else f"WHERE p.country = '{ctry}'"  # value from a fixed list
        sk = q(f"""SELECT b.skill, s.category, COUNT(*) AS n FROM bridge_posting_skill b JOIN fact_posting p USING (posting_id)
                   JOIN dim_skill s USING (skill) {where} GROUP BY b.skill, s.category ORDER BY n DESC LIMIT 15""")
        fig = px.bar(sk, y="skill", x="n", color="category", orientation="h", color_discrete_sequence=SEQ)
        fig.update_yaxes(title=None, categoryorder="total ascending")
        fig.update_xaxes(title=None)
        st.plotly_chart(fig_style(fig, 470), use_container_width=True)
    st.markdown(f'<div class="sec">{t("try", ar)}</div>', unsafe_allow_html=True)
    title = st.text_input(t("title_in", ar), "Senior Data Analyst - Power BI & SQL", key="tryt")
    c1, c2 = st.columns(2)
    c1.markdown(f"**{t('family', ar)}:** {role_family(title)}")
    c2.markdown(f"**{t('skills_found', ar)}:** {', '.join(extract_skills(None, title)) or '—'}")


def page_data(ar: bool) -> None:
    m = metrics()
    dq = m.get("data_quality", {})
    st.markdown(f'<div class="sec">{t("sources", ar)}</div>', unsafe_allow_html=True)
    st.markdown(
        "- **GASTAT Register-based Labour Market Statistics** (quarterly, GOSI + civil service records), "
        "**Labour Force Survey** (unemployment, participation, wages). Public website stats.gov.sa; reuse permitted with attribution under the GASTAT use policy. "
        "Figures here are re-aggregated and are not official statistics.\n"
        "- **Gulf job postings sample**: Hugging Face `rowharbor/gulf-jobs-dubai-uae-saudi`, pinned revision, CC BY 4.0.")
    a, b = st.columns(2)
    with a:
        st.markdown(f'<div class="sec">{t("quality", ar)}</div>', unsafe_allow_html=True)
        if dq.get("validation_failures"):
            st.error(f"{t('checks_fail', ar)}: {dq['validation_failures']}")
        else:
            st.success(t("checks_pass", ar))
        st.markdown("- Saudi + Non-Saudi = Total · Male + Female = Total\n- Members sum to the published total\n"
                    "- Region, occupation and activity totals agree\n- Time series = region-table total")
        st.markdown(f'<div class="sec">{t("repairs", ar)}</div>', unsafe_allow_html=True)
        for r in dq.get("repairs", []):
            st.markdown(f"- `{r}`")
    with b:
        st.markdown(f'<div class="sec">{t("refresh", ar)}</div>', unsafe_allow_html=True)
        st.markdown(t("refresh_text", ar))
        man = config.MANIFEST
        if man.exists():
            files = json.loads(man.read_text("utf-8"))["files"]
            st.dataframe(pd.DataFrame([{"file": k, "period": v.get("period"), "KB": v.get("bytes", 0) // 1024,
                                        "retrieved_utc": v.get("retrieved_utc")} for k, v in files.items()]),
                         hide_index=True, use_container_width=True, height=260)
    st.markdown(f'<div class="sec">{t("sql", ar)}</div>', unsafe_allow_html=True)
    from importlib import import_module
    sys.path.insert(0, str(ROOT / "scripts"))
    queries = import_module("run_sql").named_queries()
    name = st.selectbox(t("query", ar), list(queries), key="sqlq")
    st.code(queries[name].strip(), language="sql")
    st.dataframe(q(queries[name]), hide_index=True, use_container_width=True)


PAGES = [("nav_overview", page_overview), ("nav_regions", page_regions), ("nav_occ", page_occ), ("nav_wages", page_wages),
         ("nav_trends", page_trends), ("nav_skills", page_skills), ("nav_data", page_data)]


def main() -> None:
    if "ar" not in st.session_state:
        st.session_state.ar = st.query_params.get("lang", "en") == "ar"
    ar = st.session_state.ar
    css(ar)
    top = st.columns([6, 1])
    with top[1]:
        if st.button(t("lang", ar), key="langbtn", use_container_width=True):
            st.session_state.ar = not ar
            st.rerun()
    st.markdown(f'<div class="hero"><h1>{t("title", ar)}</h1><p>{t("subtitle", ar)}</p></div>', unsafe_allow_html=True)
    labels = [t(k, ar) for k, _ in PAGES]
    choice = st.radio("nav", labels, horizontal=True, key="nav", label_visibility="collapsed")
    dict(zip(labels, [f for _, f in PAGES]))[choice](ar)
    st.markdown(f'<div class="footer">{t("footer", ar)}</div>', unsafe_allow_html=True)


main()
