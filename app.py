"""SchedM-Check: Schedule M (GMP) self-assessment tool with login. Run: streamlit run app.py"""
import datetime as dt

import pandas as pd
import plotly.express as px
import streamlit as st
from supabase import create_client

from ai_capa import DEFAULT_MODEL, generate_capa
from report import make_pdf
from scoring import ANSWERS, CATEGORY_RANK, calculate

st.set_page_config(page_title="SchedM-Check", page_icon="✅", layout="wide")

DISCLAIMER = ("Yeh ek self-assessment aid hai. Yeh official inspection ya legal advice ka substitute nahi hai. "
              "AI ke CAPA suggestions ko kisi QA expert se verify karwao.")
DOSAGE_FORMS = ["Tablet", "Capsule", "Liquid oral", "Ointment/Cream", "Injectable", "Other"]
PAGES = ["My Units", "New Assessment", "Dashboard", "Gap report & CAPA", "About & Privacy"]
MAX_CAPA_PER_CLICK = 10


# ---------------------------------------------------------------- helpers
def get_client():
    """One Supabase client per user session (never share one client between users)."""
    if "sb" not in st.session_state:
        try:
            url, key = st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"]
        except Exception:
            st.error("SUPABASE_URL / SUPABASE_KEY secrets me set nahi hain. "
                     "`.streamlit/secrets.toml` file check karo (README dekho).")
            st.stop()
        st.session_state.sb = create_client(url, key)
    return st.session_state.sb


def logout(message=None):
    sb = st.session_state.get("sb")
    try:
        if sb:
            sb.auth.sign_out()
    except Exception:
        pass
    st.session_state.clear()
    if message:
        st.session_state["_flash"] = message
    st.rerun()


def run(query):
    """Execute a supabase query, show a friendly error, return list of rows."""
    try:
        return query.execute().data or []
    except Exception as e:
        if "jwt" in str(e).lower():
            logout("Session expire ho gaya. Dobara login karo.")
        st.error(f"Database error: {e}")
        st.stop()


def fetch_all(make_query, page=1000):
    """Supabase returns max ~1000 rows per call, so read in pages."""
    out, start = [], 0
    while True:
        rows = run(make_query().range(start, start + page - 1))
        out += rows
        if len(rows) < page:
            return out
        start += page


def fmt(ts):
    return str(ts or "")[:16].replace("T", " ")


def get_units(sb):
    return run(sb.table("units").select("*").order("created_at", desc=True))


def load_items(sb):
    """Whole checklist (cached for this login session)."""
    if "_items" not in st.session_state:
        rows = fetch_all(lambda: sb.table("checklist_items").select("*").order("id"))
        st.session_state["_items"] = pd.DataFrame(rows)
    return st.session_state["_items"]


def applicable(items, forms_text):
    forms = {f.strip().lower() for f in (forms_text or "").split(",") if f.strip()}

    def ok(tag_text):
        tags = {t.strip().lower() for t in str(tag_text or "All").split(",")}
        return "all" in tags or bool(tags & forms)

    return items[items["applies_to"].apply(ok)]


def load_result_df(sb, aid):
    """Responses joined with checklist details for one assessment."""
    items = load_items(sb).rename(columns={"id": "item_id"})
    resp = fetch_all(lambda: sb.table("responses")
                     .select("item_id,answer,note,capa").eq("assessment_id", aid))
    if not resp or items.empty:
        return pd.DataFrame(columns=["item_id", "answer", "note", "capa", "section", "question",
                                     "category", "weight", "clause_ref"])
    df = pd.DataFrame(resp).merge(
        items[["item_id", "section", "clause_ref", "question", "category", "weight"]], on="item_id")
    for col in ("note", "capa"):
        if col not in df:
            df[col] = ""
        df[col] = df[col].fillna("").astype(str)
    return df


def band_color(band):
    return {"Good": "green", "Needs improvement": "orange", "High risk": "red"}.get(band, "gray")


# ---------------------------------------------------------------- login
def login_page(sb):
    st.title("✅ SchedM-Check")
    st.caption("Revised Schedule M (GMP) self-assessment tool for pharma units")
    flash = st.session_state.pop("_flash", None)
    if flash:
        st.warning(flash)
    tab_login, tab_signup = st.tabs(["Login", "Sign up"])

    with tab_login:
        email = st.text_input("Email", key="li_email")
        pw = st.text_input("Password", type="password", key="li_pw")
        c1, c2 = st.columns(2)
        if c1.button("Login", type="primary"):
            try:
                res = sb.auth.sign_in_with_password({"email": email.strip(), "password": pw})
                st.session_state.user = res.user
                st.rerun()
            except Exception:
                st.error("Login nahi hua. Email/password check karo, aur agar naya account hai to "
                         "pehle email confirm karo.")
        if c2.button("Forgot password?"):
            if not email.strip():
                st.warning("Upar email likho, phir dobara dabao.")
            else:
                try:
                    sb.auth.reset_password_for_email(email.strip())
                except Exception:
                    pass
                st.info("Agar yeh email registered hai to reset link bhej diya gaya hai.")

    with tab_signup:
        email2 = st.text_input("Email", key="su_email")
        pw2 = st.text_input("Password (kam se kam 8 characters)", type="password", key="su_pw")
        st.info("Aapka data sirf aapko dikhega. Tool kya store karta hai, wo 'About & Privacy' page pe likha hai.")
        agree = st.checkbox("Maine privacy notice padh liya hai aur data store hone ki consent deta/deti hoon.")
        if st.button("Create account"):
            if not agree:
                st.warning("Pehle consent checkbox tick karo.")
            elif len(pw2) < 8 or "@" not in email2:
                st.warning("Sahi email aur kam se kam 8 characters ka password do.")
            else:
                try:
                    sb.auth.sign_up({"email": email2.strip(), "password": pw2})
                    st.success("Account ban gaya. Email me aaya confirmation link kholo, phir login karo.")
                except Exception as e:
                    st.error(f"Signup nahi hua: {e}")
    st.caption(DISCLAIMER)


# ---------------------------------------------------------------- pages
def page_units(sb):
    st.header("My Units")
    with st.form("new_unit", clear_on_submit=True):
        name = st.text_input("Unit ka naam")
        forms = st.multiselect("Dosage forms (jo yeh unit banati hai)", DOSAGE_FORMS)
        staff = st.number_input("Staff size", min_value=1, value=10, step=1)
        if st.form_submit_button("Add unit"):
            if not name.strip():
                st.warning("Unit ka naam likho.")
            elif not forms:
                st.warning("Kam se kam ek dosage form chuno.")
            else:
                run(sb.table("units").insert({"unit_name": name.strip(),
                                              "dosage_forms": ",".join(forms),
                                              "staff_size": int(staff)}))
                st.success("Unit add ho gayi.")
                st.rerun()

    units = get_units(sb)
    if not units:
        st.info("Abhi koi unit nahi hai. Upar se add karo.")
        return
    st.dataframe(pd.DataFrame(units)[["unit_name", "dosage_forms", "staff_size", "created_at"]],
                 width="stretch", hide_index=True)
    with st.expander("Unit delete karo (assessments bhi delete honge)"):
        umap = {u["id"]: u["unit_name"] for u in units}
        uid = st.selectbox("Unit", list(umap), format_func=umap.get, key="del_unit")
        sure = st.checkbox("Mujhe pata hai, yeh wapas nahi aayega.", key="del_unit_sure")
        if st.button("Delete unit") and sure:
            run(sb.table("units").delete().eq("id", uid))
            st.rerun()


def page_assessment(sb):
    st.header("New / Resume assessment")
    units = get_units(sb)
    if not units:
        st.info("Pehle 'My Units' me ek unit add karo.")
        return
    umap = {u["id"]: u for u in units}
    uid = st.selectbox("Unit", list(umap), format_func=lambda i: umap[i]["unit_name"])
    unit = umap[uid]

    drafts = run(sb.table("assessments").select("id,created_at")
                 .eq("unit_id", uid).eq("status", "draft").order("created_at", desc=True))
    labels = {"new": "➕ Nayi assessment shuru karo"}
    labels.update({d["id"]: f"Draft ({fmt(d['created_at'])})" for d in drafts})

    key = f"sel_{uid}"
    jump = st.session_state.pop("_jump", None)
    if jump and jump[0] == uid and jump[1] in labels:
        st.session_state[key] = jump[1]
    sel = st.selectbox("Assessment", list(labels), format_func=labels.get, key=key)

    if sel == "new":
        if st.button("Start new assessment", type="primary"):
            row = run(sb.table("assessments").insert({"unit_id": uid, "status": "draft"}))
            st.session_state["_jump"] = (uid, row[0]["id"])
            st.rerun()
        return
    render_questions(sb, unit, sel)


def render_questions(sb, unit, aid):
    items = applicable(load_items(sb), unit.get("dosage_forms"))
    items = items[items["active"] != False]  # noqa: E712  (keep rows where active is True/None)
    if items.empty:
        st.warning("Is unit ke liye checklist me koi question nahi mila. Supabase me checklist import karo "
                   "(README step dekho).")
        return

    cache_key = f"_resp_{aid}"
    if cache_key not in st.session_state:
        rows = fetch_all(lambda: sb.table("responses").select("item_id,answer,note").eq("assessment_id", aid))
        st.session_state[cache_key] = {r["item_id"]: r for r in rows}
    saved = st.session_state[cache_key]

    sections = list(dict.fromkeys(items["section"]))
    tabs = st.tabs(sections)
    for tab, sec in zip(tabs, sections):
        with tab:
            for _, it in items[items["section"] == sec].iterrows():
                iid = int(it["id"])
                prev = saved.get(iid, {})
                idx = ANSWERS.index(prev["answer"]) if prev.get("answer") in ANSWERS else None
                cref = it.get("clause_ref")
                ref = f" · {cref}" if pd.notna(cref) and cref else ""
                st.markdown(f"**{it['question']}**  \n`{it['category']}`{ref}")
                st.radio("Answer", ANSWERS, index=idx, horizontal=True,
                         key=f"a_{aid}_{iid}", label_visibility="collapsed")
                st.text_input("Note / evidence (optional)", value=prev.get("note") or "",
                              key=f"n_{aid}_{iid}")
                st.divider()

    def current_rows():
        out = []
        for iid in items["id"].astype(int):
            ans = st.session_state.get(f"a_{aid}_{iid}")
            if ans:
                out.append({"assessment_id": aid, "item_id": iid, "answer": ans,
                            "note": (st.session_state.get(f"n_{aid}_{iid}") or "").strip() or None})
        return out

    def save():
        rows = current_rows()
        if rows:
            run(sb.table("responses").upsert(rows, on_conflict="assessment_id,item_id"))
        st.session_state[cache_key] = {r["item_id"]: r for r in rows}
        return rows

    rows = current_rows()
    total = len(items)
    st.progress(len(rows) / total, text=f"{len(rows)} / {total} questions answered")

    c1, c2 = st.columns(2)
    if c1.button("💾 Save draft"):
        save()
        st.success("Draft save ho gaya. Aap baad me resume kar sakte ho.")
    if c2.button("✅ Finalize & calculate score", type="primary"):
        if len(rows) < total:
            st.warning(f"Abhi {total - len(rows)} questions baaki hain. Sab answer karo (jo lagu nahi, uske liye N/A).")
        else:
            rows = save()
            df = pd.DataFrame(rows).merge(
                items.rename(columns={"id": "item_id"})[["item_id", "section", "question", "category", "weight"]],
                on="item_id")
            res = calculate(df)
            run(sb.table("assessments").update({
                "status": "final", "overall_score": res["overall"],
                "finalized_at": dt.datetime.now(dt.timezone.utc).isoformat()}).eq("id", aid))
            st.success(f"Assessment final ho gayi. Overall score: {res['overall']}% ({res['band']}). "
                       "Dashboard aur Gap report page dekho.")


def final_assessments(sb):
    """List of (assessment row, unit name) for all final assessments, newest first."""
    units = {u["id"]: u["unit_name"] for u in get_units(sb)}
    rows = run(sb.table("assessments").select("*").eq("status", "final").order("created_at", desc=True))
    return [(r, units.get(r["unit_id"], "?")) for r in rows]


def page_dashboard(sb):
    st.header("Dashboard")
    finals = final_assessments(sb)
    if not finals:
        st.info("Abhi koi final assessment nahi hai. 'New Assessment' me ek poori karo.")
        return
    labels = {a["id"]: f"{name} · {fmt(a['finalized_at'] or a['created_at'])} · {a['overall_score']}%"
              for a, name in finals}
    aid = st.selectbox("Assessment", list(labels), format_func=labels.get)
    sel, unit_name = next((a, n) for a, n in finals if a["id"] == aid)

    res = calculate(load_result_df(sb, aid))
    m1, m2, m3 = st.columns(3)
    m1.metric("Overall score", f"{res['overall']}%")
    m2.markdown(f"**Band:** :{band_color(res['band'])}[{res['band']}]")
    m3.metric("Critical gaps", len(res["critical_gaps"]))

    if not res["sections"].empty:
        fig = px.bar(res["sections"], x="section", y="score", range_y=[0, 100], text="score",
                     labels={"section": "Section", "score": "Score %"})
        st.plotly_chart(fig, width="stretch")

    st.subheader("Critical gaps")
    if res["critical_gaps"].empty:
        st.success("Koi Critical gap nahi mila.")
    else:
        st.dataframe(res["critical_gaps"][["section", "question"]], width="stretch", hide_index=True)

    same_unit = [a for a, n in finals if a["unit_id"] == sel["unit_id"]]
    if len(same_unit) >= 2:
        st.subheader(f"Progress: {unit_name}")
        prog = pd.DataFrame([{"date": fmt(a["finalized_at"] or a["created_at"]), "score": float(a["overall_score"])}
                             for a in reversed(same_unit)])
        st.plotly_chart(px.line(prog, x="date", y="score", markers=True, range_y=[0, 100]),
                        width="stretch")


def page_report(sb):
    st.header("Gap report & CAPA")
    finals = final_assessments(sb)
    if not finals:
        st.info("Pehle ek assessment finalize karo.")
        return
    labels = {a["id"]: f"{name} · {fmt(a['finalized_at'] or a['created_at'])} · {a['overall_score']}%"
              for a, name in finals}
    aid = st.selectbox("Assessment", list(labels), format_func=labels.get)
    sel, unit_name = next((a, n) for a, n in finals if a["id"] == aid)

    df = load_result_df(sb, aid)
    res = calculate(df)
    gaps = df[df["answer"].isin(["No", "Partial"])].copy()
    gaps["rank"] = gaps["category"].map(CATEGORY_RANK)
    gaps = gaps.sort_values(["rank", "weight"], ascending=[True, False]).drop(columns="rank")

    st.write(f"**Gaps:** {len(gaps)}  ·  **Score:** {res['overall']}% ({res['band']})")
    todo = gaps[gaps["capa"] == ""]
    if len(todo):
        if st.button(f"🤖 AI CAPA banao ({min(len(todo), MAX_CAPA_PER_CLICK)} gaps)"):
            api_key = st.secrets.get("GEMINI_API_KEY", "")
            model = st.secrets.get("GEMINI_MODEL", DEFAULT_MODEL)
            done, last_err = 0, None
            bar = st.progress(0.0)
            batch = todo.head(MAX_CAPA_PER_CLICK)
            for n, r in enumerate(batch.itertuples(), start=1):
                text, err = generate_capa(r.question, r.category, r.answer, r.note, api_key, model)
                if text:
                    run(sb.table("responses").update({"capa": text})
                        .eq("assessment_id", aid).eq("item_id", int(r.item_id)))
                    done += 1
                else:
                    last_err = err
                bar.progress(n / len(batch))
            if last_err:
                st.warning(f"{done} CAPA ban gaye. Kuch fail hue: {last_err}")
            else:
                st.success(f"{done} CAPA ban gaye.")
            st.rerun()
        st.caption(f"Free API limit bachane ke liye ek baar me max {MAX_CAPA_PER_CLICK} gaps. Baaki ke liye dobara dabao.")

    for r in gaps.itertuples():
        with st.expander(f"[{r.category}] {r.section}: {r.question[:90]}  — {r.answer}"):
            st.write(r.question)
            if r.note:
                st.caption(f"Note: {r.note}")
            if r.capa:
                st.text(r.capa)
            else:
                st.caption("CAPA abhi nahi bana.")

    pdf = make_pdf(unit_name, fmt(sel["finalized_at"] or sel["created_at"]), res["overall"], res["band"],
                   res["sections"], gaps)
    st.download_button("⬇️ PDF report download", pdf, file_name="schedm_report.pdf", mime="application/pdf")


def page_about(sb):
    st.header("About & Privacy")
    st.warning(DISCLAIMER)
    st.subheader("Score kaise nikalta hai")
    st.write("Yes = 1, Partial = 0.5, No = 0, N/A score se bahar. Har question ka weight hota hai "
             "(Critical zyada). Section score = jode hue weighted marks / total weight x 100. "
             "Bands: 85% se upar Good, 60-84% Needs improvement, 60% se neeche High risk.")
    st.subheader("Aapka data")
    st.write("Store hota hai: aapki email (login ke liye), aapki units, assessments, aapke answers aur notes, "
             "aur AI se bane CAPA. Har user ka data alag hai aur dusre users ko nahi dikhta. "
             "AI CAPA banate waqt sirf question, aapka answer aur note Google Gemini API ko bheja jata hai, "
             "isliye notes me confidential cheezein (company ke naam, patient data) mat likho.")
    st.subheader("Apna data delete karo")
    st.write("Neeche ka button aapki saari units, assessments aur answers delete kar deta hai. "
             "Login account hatwane ke liye tool ke admin ko email karo.")
    sure = st.checkbox("Mujhe pata hai, saara data delete ho jayega.")
    if st.button("Delete all my data") and sure:
        for u in get_units(sb):
            run(sb.table("units").delete().eq("id", u["id"]))
        for k in [k for k in st.session_state if k.startswith(("_resp_", "a_", "n_"))]:
            del st.session_state[k]
        st.success("Aapka saara data delete ho gaya.")


# ---------------------------------------------------------------- main
def main():
    sb = get_client()
    if not st.session_state.get("user"):
        login_page(sb)
        st.stop()
    with st.sidebar:
        st.title("✅ SchedM-Check")
        st.caption(f"Login: {st.session_state.user.email}")
        page = st.radio("Menu", PAGES, label_visibility="collapsed")
        if st.button("Logout"):
            logout()
    {"My Units": page_units, "New Assessment": page_assessment, "Dashboard": page_dashboard,
     "Gap report & CAPA": page_report, "About & Privacy": page_about}[page](sb)
    st.divider()
    st.caption(DISCLAIMER)


main()
