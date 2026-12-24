from datetime import datetime, timezone

import altair as alt
import streamlit as st

import biais
import data_fetch
import event_signal
import macro_context
import risk_plan

prix = st.cache_data(ttl=900, show_spinner=False)(data_fetch.prix)
macro = st.cache_data(ttl=3600, show_spinner=False)(macro_context.scores)
calendrier = st.cache_data(ttl=3600, show_spinner=False)(event_signal.calendrier)


def saisie():
    st.sidebar.header("Publication américaine")
    st.sidebar.caption("Recopiez les chiffres du calendrier, tous dans la même unité.")
    actuel = st.sidebar.number_input("Chiffre réel (actual)", value=None, format="%.3f")
    consensus = st.sidebar.number_input("Consensus (forecast)", value=None, format="%.3f")
    texte = st.sidebar.text_input("10 dernières surprises, séparées par ;")
    inverser = st.sidebar.checkbox("Un chiffre plus haut affaiblit le dollar (chômage)")
    try:
        surprises = [float(x.replace(",", ".")) for x in texte.split(";") if x.strip()]
    except ValueError:
        st.sidebar.error("Saisissez seulement des nombres séparés par ;")
        surprises = []
    if surprises and len(surprises) != 10:
        st.sidebar.warning(f"{len(surprises)} surprises saisies, il en faut 10.")
    capital = st.sidebar.number_input("Capital", min_value=0.0, value=1000.0)
    risque = st.sidebar.slider("Risque par trade (%)", 0.1, 1.0, 1.0, 0.1)
    return (actuel, consensus, surprises, inverser), capital, risque


def afficher():
    st.set_page_config(page_title="Analyse fondamentale", layout="wide")
    st.title("Or, bitcoin et euro-dollar")
    st.warning("Outil éducatif — ne constitue pas un conseil en investissement. Les "
               "performances passées ne préjugent pas des performances futures.")
    donnees, capital, risque_pct = saisie()
    maintenant = datetime.now(timezone.utc)
    st.write(f"{maintenant:%d/%m/%Y %H:%M} UTC, "
             f"{maintenant.astimezone(event_signal.NY):%H:%M} à New York")

    evenements, suivant, bloque = None, None, False
    try:
        evenements = calendrier()
        suivant = event_signal.prochain(evenements, maintenant)
        bloque = event_signal.zone_interdite(evenements, maintenant)
        st.info(f"Prochain événement : {suivant['nom']}, {suivant['heure_et']}" if suivant
                else "Aucun autre événement à fort impact dans le calendrier de la semaine.")
    except Exception:
        st.error("Calendrier indisponible : la règle des ±15 min ne peut pas être vérifiée.")
    if bloque:
        st.error("Événement à fort impact à moins de 15 min : aucun signal.")

    biais.afficher()  # section « Biais du jour »

    scores = {}
    try:
        with st.spinner("Contexte macro en cours"):
            scores, nb_erreurs = macro()
        if nb_erreurs:
            st.warning(f"Contexte macro partiel : {nb_erreurs} source(s) en erreur.")
    except Exception as e:
        st.error(f"Contexte macro indisponible ({type(e).__name__}).")

    sens, force, z = event_signal.signal(*donnees)
    if bloque:
        sens, force = "NEUTRE", "faible"

    for colonne, actif in zip(st.columns(3), data_fetch.SYMBOLES):
        with colonne:
            st.subheader(actif)
            try:
                df, source = prix(actif)
            except Exception as e:
                st.error(str(e))
                continue
            dernier, atr = float(df["close"].iloc[-1]), data_fetch.atr(df)
            stop, cible, montant = risk_plan.plan(sens, dernier, atr, capital, risque_pct)
            decimales = 5 if actif == "EURUSD" else 2
            st.metric("Dernier prix", f"{dernier:.{decimales}f}")
            barres = df["close"].tail(24).reset_index(drop=True).rename("prix").reset_index()
            courbe = alt.Chart(barres).mark_line().encode(
                x=alt.X("index:Q", title=None),
                y=alt.Y("prix:Q", title=None, scale=alt.Scale(zero=False),
                        axis=alt.Axis(format=f".{4 if actif == 'EURUSD' else 0}f")),
            ).properties(height=180)
            st.altair_chart(courbe, width="stretch")
            st.write(f"Signal : **{sens}** ({force})")
            if stop is not None:
                st.write(f"Stop {stop:.{decimales}f}, objectif {cible:.{decimales}f}")
            st.write(f"ATR(14) : {atr:.{decimales}f}")
            score = scores.get(actif)
            st.write(f"Score macro : {score if score is not None else 'indisponible'}")
            st.write(f"Risque maximal : {montant:.2f}")
            st.caption(f"Source : {source}. Dernière barre : {df.index[-1]}")
            with st.expander("Données au format du schéma"):
                st.json({"actif": actif, "prix_dernier": dernier, "atr_14": atr,
                         "score_macro": score, "signal_event": sens, "force_signal": force,
                         "stop_suggere": stop, "target_suggere": cible,
                         "timestamp_utc": maintenant.isoformat(timespec="seconds"),
                         "prochain_event": suivant})
    if z is not None:
        st.caption(f"z = {z:.2f}. Signal non validé par un backtest ; BTC traité comme "
                   "anti-dollar par hypothèse simplificatrice.")
