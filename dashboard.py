"""Affichage du tableau de bord (thème sombre). Les calculs sont dans les autres fichiers."""
from datetime import datetime, timedelta, timezone
from html import escape

import pandas as pd
import streamlit as st

import biais
import data_fetch
import event_signal
import macro_context
import risk_plan

prix = st.cache_data(ttl=900, show_spinner=False)(data_fetch.prix)
macro = st.cache_data(ttl=3600, show_spinner=False)(macro_context.scores)
calendrier = st.cache_data(ttl=3600, show_spinner=False)(event_signal.calendrier)

MADA = timezone(timedelta(hours=3))  # heure de Madagascar
NOMS = {"XAUUSD": "Or", "BTCUSD": "Bitcoin", "EURUSD": "Euro-dollar"}
VERT, ROUGE, GRIS = "#2ee6a6", "#ff5c7a", "#8b9bb8"

CSS = """<style>
.carte{background:linear-gradient(160deg,#141d33,#0d1424);border:1px solid #25345a;
 border-radius:16px;padding:18px;margin-bottom:12px;box-shadow:0 0 24px #1b3a7a33;color:#e8eefc}
.haut{display:flex;justify-content:space-between;align-items:baseline}
.gris{color:#8b9bb8;font-size:.82rem}
.mot{font-size:2rem;font-weight:800;letter-spacing:2px;margin-top:8px}
.jauge{position:relative;height:10px;border-radius:5px;margin:10px 0 4px;
 background:linear-gradient(90deg,#ff5c7a,#5b6680 50%,#2ee6a6)}
.point{position:absolute;top:-4px;width:18px;height:18px;margin-left:-9px;border-radius:50%;
 background:#fff;box-shadow:0 0 12px #fff}
.ligne{display:flex;justify-content:space-between;padding:6px 0;border-top:1px solid #222f4f}
</style>"""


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


def courbe(valeurs, couleur):
    """Petite courbe des dernières heures, dessinée en SVG."""
    bas, haut = min(valeurs), max(valeurs)
    pts = " ".join(f"{i * 300 / (len(valeurs) - 1):.1f},{65 - 60 * (v - bas) / ((haut - bas) or 1):.1f}"
                   for i, v in enumerate(valeurs))
    return (f'<svg viewBox="0 0 300 70" width="100%" height="70" preserveAspectRatio="none">'
            f'<polyline points="{pts}" fill="none" stroke="{couleur}" stroke-width="2"/></svg>')


def ligne(gauche, droite, couleur="#e8eefc"):
    return f'<div class="ligne"><span>{gauche}</span><b style="color:{couleur}">{droite}</b></div>'


def carte(actif, sens, force, capital, risque_pct, score_macro):
    """Dessine la carte d'un actif et renvoie ses données."""
    journ, table, absents = biais.calculer(actif)
    serie = biais.score_final(actif, table)
    v = int(serie.iloc[-1])
    if v >= biais.SEUIL:
        mot, couleur, phrase = "HAUSSIER ▲", VERT, "Contexte récent plutôt favorable."
    elif v <= -biais.SEUIL:
        mot, couleur, phrase = "BAISSIER ▼", ROUGE, "Contexte récent plutôt défavorable."
    else:
        mot, couleur, phrase = "NEUTRE ●", GRIS, "Pas de direction nette."

    df, source = prix(actif)
    dernier, atr = float(df["close"].iloc[-1]), data_fetch.atr(df)
    avant = df["close"].asof(df.index[-1] - pd.Timedelta(hours=24))
    var = 100 * (dernier / avant - 1)
    stop, cible, montant = risk_plan.plan(sens, dernier, atr, capital, risque_pct)
    d = 5 if actif == "EURUSD" else 2

    facteurs = ""
    for nom, pts in table.iloc[-1].sort_values(key=abs, ascending=False).items():
        avis, c = (("▲ pour", VERT) if pts > 0 else ("▼ contre", ROUGE) if pts < 0
                   else ("● rien à signaler", GRIS))
        facteurs += ligne(nom, avis, c)

    infos = ligne("Volatilité", biais.volatilite(journ)) + ligne("Mouvement horaire (ATR)", f"{atr:.{d}f}")
    infos += ligne("Signal publication", f"{sens} ({force})")
    if stop is not None:
        infos += ligne("Stop / objectif", f"{stop:.{d}f} / {cible:.{d}f}")
    infos += ligne("Risque maximal", f"{montant:.2f}")
    infos += ligne("Score macro", score_macro if score_macro is not None else "indisponible")

    st.html(f"""<div class="carte">
<div class="haut"><b>{NOMS[actif]} · {actif}</b>
<span style="color:{VERT if var >= 0 else ROUGE}">{var:+.2f} % sur 24 h</span></div>
<div style="font-size:1.6rem">{dernier:,.{d}f}</div>
{courbe(df["close"].tail(48).tolist(), VERT if var >= 0 else ROUGE)}
<div class="mot" style="color:{couleur}">{mot}</div>
<div>{phrase} Score <b>{v:+d}</b> sur 100</div>
<div class="jauge"><div class="point" style="left:{(v + 100) / 2}%"></div></div>
<div class="haut gris"><span>-100</span><span>0</span><span>+100</span></div>
<p class="gris">CE QUI COMPTE AUJOURD'HUI</p>{facteurs}
<p class="gris">POUR TRADER</p>{infos}
<p class="gris">Source : {source}. Dernière barre : {df.index[-1]:%d/%m %H:%M %Z}</p></div>""")
    if absents:
        st.warning("Indisponible : " + ", ".join(absents))

    n, reussite, hausses = biais.test_passe(journ["Close"], serie)
    with st.expander("Que vaut ce score ?"):
        if n:
            st.write(f"Sur 2 ans : {reussite:.0%} de réussite sur {n} cas. Toujours dire le "
                     f"même sens : {max(hausses, 1 - hausses):.0%}. Sans frais.")
        st.write("Aucun avantage démontré : le score décrit le contexte, il ne prévoit pas.")
    return {"actif": actif, "prix_dernier": dernier, "atr_14": atr, "score_macro": score_macro,
            "signal_event": sens, "force_signal": force, "stop_suggere": stop,
            "target_suggere": cible}


def afficher():
    st.set_page_config(page_title="Analyse fondamentale", layout="wide")
    st.html(CSS)
    donnees, capital, risque_pct = saisie()
    maintenant = datetime.now(timezone.utc)
    st.title("⚡ Or · Bitcoin · Euro-dollar")
    st.caption(f"{maintenant.astimezone(MADA):%d/%m/%Y %H:%M} à Madagascar. Outil éducatif, "
               "pas un conseil en investissement. Score descriptif, non prédictif.")

    bloque = False
    try:
        evenements = calendrier()
        bloque = event_signal.zone_interdite(evenements, maintenant)
        suivant = next(((t, n) for t, n in evenements if t >= maintenant), None)
        if suivant:
            t, nom = suivant
            minutes = int((t - maintenant).total_seconds() // 60)
            st.info(f"⏱ Prochaine annonce : {escape(nom)}, le {t.astimezone(MADA):%d/%m à %H:%M} "
                    f"(dans {minutes // 60} h {minutes % 60:02d})")
        else:
            st.info("Plus d'annonce à fort impact dans le calendrier de la semaine.")
    except Exception:
        st.error("Calendrier indisponible : la règle des ±15 min ne peut pas être vérifiée.")
    if bloque:
        st.error("⛔ Annonce à moins de 15 min : aucun signal.")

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

    fiches = []
    for colonne, actif in zip(st.columns(3), data_fetch.SYMBOLES):
        with colonne:
            try:
                fiches.append(carte(actif, sens, force, capital, risque_pct, scores.get(actif)))
            except Exception as e:
                st.error(f"{actif} indisponible ({type(e).__name__}).")
    if z is not None:
        st.caption(f"z = {z:.2f}. Signal non validé par un backtest.")
    with st.expander("Données au format du schéma"):
        st.json(fiches)
