"""Score de biais journalier (-100 à +100) à partir de facteurs gratuits Yahoo."""
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

ACTIFS = {"XAUUSD": "GC=F", "BTCUSD": "BTC-USD", "EURUSD": "EURUSD=X"}
EXTERNES = {"Dollar": "DX-Y.NYB", "Taux US 10 ans": "^TNX", "Actions US": "ES=F",
            "Taux US 2 ans": "ZT=F", "VIX": "^VIX"}
# (poids, sens) : -1 = une hausse du facteur pèse sur l'actif. Choix arbitraires.
POIDS = {
    "XAUUSD": {"Dollar": (35, -1), "Taux US 10 ans": (25, -1), "Actions US": (10, -1),
               "Taux US 2 ans": (20, -1), "VIX": (10, 1),  # V1
               "Tendance 20 j": (15, 1), "Élan 5 j": (15, 1)},
    "BTCUSD": {"Dollar": (25, -1), "Taux US 10 ans": (15, -1), "Actions US": (30, 1),
               "Tendance 20 j": (15, 1), "Élan 5 j": (15, 1)},
    # Pas de facteur Dollar pour EURUSD : l'indice dollar est surtout fait d'euro.
    "EURUSD": {"Taux US 10 ans": (40, -1), "Actions US": (20, 1),
               "Tendance 20 j": (20, 1), "Élan 5 j": (20, 1)},
}
SEUIL = 25
FILTRE = ["BTCUSD"]  # V4 : score à 0 si dollar et taux 10 ans sont calmes


@st.cache_data(ttl=900, show_spinner=False)
def journalier(symbole):
    df = yf.Ticker(symbole).history(period="2y", interval="1d")
    df = df.dropna(subset=["Close"])
    if len(df) < 60:
        raise ValueError(f"Historique insuffisant pour {symbole}")
    df.index = pd.to_datetime(df.index.date)
    return df


def elan(close):
    """+1, 0 ou -1 : variation sur 5 jours comparée à la variation habituelle."""
    r = close.pct_change()
    seuil = 0.5 * r.rolling(60).std() * np.sqrt(5)
    v = close.pct_change(5)
    return (v > seuil).astype(int) - (v < -seuil).astype(int)


def calculer(actif):
    prix = journalier(ACTIFS[actif])
    c = prix["Close"]
    signaux, absents = {}, []
    for nom, (poids, sens) in POIDS[actif].items():
        try:
            if nom == "Tendance 20 j":
                s = np.sign(c - c.rolling(20).mean())
            elif nom == "Élan 5 j":
                s = elan(c)
            else:
                s = elan(journalier(EXTERNES[nom])["Close"]).reindex(c.index, method="ffill")
                if nom == "Taux US 2 ans":
                    s = -s  # ZT=F est un prix : il baisse quand le taux monte
            signaux[nom] = s.fillna(0) * sens * poids
        except Exception:
            absents.append(nom)
    table = pd.DataFrame(signaux, index=c.index)
    return prix, table, absents


def bouge(nom, index):
    """Vrai si la variation du jour dépasse la moitié de sa taille habituelle."""
    r = journalier(EXTERNES[nom])["Close"].pct_change()
    b = r.abs() > 0.5 * r.rolling(60).std()
    return b.reindex(index, method="ffill").fillna(False).astype(bool)


def score_final(actif, table):
    """Total des points ramené entre -100 et +100, puis filtre éventuel."""
    total = sum(poids for poids, _ in POIDS[actif].values())
    score = table.sum(axis=1) * 100 / total
    if actif in FILTRE:
        try:
            actif_marche = bouge("Dollar", table.index) | bouge("Taux US 10 ans", table.index)
            score = score.where(actif_marche, 0)
        except Exception:
            st.warning("Filtre non appliqué : dollar ou taux indisponible.")
    return score


def volatilite(prix):
    h, b, p = prix["High"], prix["Low"], prix["Close"].shift()
    tr = pd.concat([h - b, (h - p).abs(), (b - p).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean().dropna()
    ratio = atr.iloc[-1] / atr.tail(90).median()
    return "calme" if ratio < 0.8 else "élevée" if ratio > 1.25 else "normale"


def test_passe(close, score):
    """Score du jour J, mouvement de J+1 à J+2 (un jour de délai, pour ne pas tricher)."""
    futur = (close.shift(-2) / close.shift(-1) - 1).iloc[60:]
    s = score.iloc[60:]
    valides = (s.abs() >= SEUIL) & futur.notna() & (futur != 0)
    n = int(valides.sum())
    reussite = float((np.sign(s[valides]) == np.sign(futur[valides])).mean()) if n else None
    hausses = float((futur.dropna() > 0).mean())
    return n, reussite, hausses


def afficher():
    st.header("Biais du jour")
    st.caption("Score de -100 (baissier) à +100 (haussier). Les poids sont choisis à la "
               "main : ce score n'est pas une probabilité de gain.")
    st.caption("Or (taux 2 ans et VIX) et bitcoin (filtre) : modifications au gain "
               "non démontré. Score descriptif, non prédictif.")
    for colonne, actif in zip(st.columns(3), ACTIFS):
        with colonne:
            st.subheader(actif)
            try:
                prix, table, absents = calculer(actif)
                score = score_final(actif, table)
                v = int(score.iloc[-1])
                brut = int(table.iloc[-1].sum())
                mot = "Haussier" if v >= SEUIL else "Baissier" if v <= -SEUIL else "Neutre"
                couleur = "green" if v >= SEUIL else "red" if v <= -SEUIL else "gray"
                st.markdown(f"## :{couleur}[{mot} {v:+d}]")
                st.progress((v + 100) / 200)
                lignes = table.iloc[-1].sort_values(key=abs, ascending=False)
                st.dataframe(pd.DataFrame({
                    "Facteur": lignes.index,
                    "Poids": [POIDS[actif][n][0] for n in lignes.index],
                    "Points": lignes.astype(int).values,
                }), hide_index=True)
                if brut != v:  # explique l'écart entre la somme et le score
                    st.caption(f"Somme des points : {brut:+d}. Score après ajustement : {v:+d}.")
                if absents:
                    st.warning("Indisponible : " + ", ".join(absents))
                st.write(f"Volatilité : **{volatilite(prix)}**")
                n, reussite, hausses = test_passe(prix["Close"], score)
                if n:
                    st.write(f"Test sur 2 ans : **{n}** cas valides, **{reussite:.0%}** de "
                             "réussite le jour suivant.")
                    st.caption(f"Repère : le prix a monté {hausses:.0%} des jours. Sans frais "
                               "ni spread.")
            except Exception as e:
                st.error(f"Biais indisponible ({type(e).__name__}).")
