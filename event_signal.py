from datetime import datetime, timedelta, timezone
from statistics import stdev
from zoneinfo import ZoneInfo

import requests

URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
NY = ZoneInfo("America/New_York")


def signal(actuel, consensus, surprises, inverser=False):
    """Renvoie (signal, force, z). Même sens pour les 3 actifs (anti-USD)."""
    if actuel is None or consensus is None or len(surprises) != 10 or stdev(surprises) == 0:
        return "NEUTRE", "faible", None
    z = (actuel - consensus) / stdev(surprises)
    if inverser:
        z = -z
    if abs(z) < 0.5:
        return "NEUTRE", "faible", z
    return ("VENTE" if z > 0 else "ACHAT"), ("fort" if abs(z) >= 1.5 else "modéré"), z


def calendrier():
    reponse = requests.get(URL, timeout=20, headers={"User-Agent": "outil-educatif"})
    reponse.raise_for_status()
    evenements = [(datetime.fromisoformat(e["date"]).astimezone(timezone.utc), e)
                  for e in reponse.json()
                  if e.get("impact") == "High" and e.get("country") in ("USD", "EUR")]
    return sorted([(t, f'{e["country"]} {e["title"]}') for t, e in evenements])


def prochain(evenements, maintenant):
    for t, nom in evenements:
        if t >= maintenant:
            return {"nom": nom, "heure_et": t.astimezone(NY).strftime("%d/%m %H:%M ET")}


def zone_interdite(evenements, maintenant):
    return any(abs(t - maintenant) <= timedelta(minutes=15) for t, _ in evenements)


if __name__ == "__main__":
    historique = [-1, 1] * 5
    ecart = stdev(historique)
    for z, attendu in ((2, "VENTE"), (0, "NEUTRE"), (-2, "ACHAT")):
        assert signal(z * ecart, 0, historique)[0] == attendu
    print("3 cas validés")
