import json
import subprocess
import sys
from pathlib import Path

DEPOT = "https://github.com/fisseralpino51-prog/macro-scanner"
VERSION = "db0b9156deeea42b744f11515376059157aec962"  # version figée
DOSSIER = Path("/tmp/macro-scanner")
NOMS = {"XAUUSD": "XAU", "BTCUSD": "BTC", "EURUSD": "EUR"}


def _lancer(*commande, **options):
    subprocess.run(commande, check=True, capture_output=True, timeout=240, **options)


def scores():
    if not (DOSSIER / ".git").exists():
        _lancer("git", "clone", "-q", DEPOT, str(DOSSIER))
    _lancer("git", "-C", str(DOSSIER), "checkout", "-q", VERSION)
    fichier = DOSSIER / "output" / "ultimo.json"
    fichier.unlink(missing_ok=True)
    _lancer(sys.executable, "-m", "scanner.run", "--print", cwd=DOSSIER)
    data = json.loads(fichier.read_text(encoding="utf-8"))
    resultat = {a: data["assets"][n]["score"] for a, n in NOMS.items()}
    return resultat, len(data.get("errors", []))
