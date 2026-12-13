"""Garde des fenêtres système (macOS) pendant un lot.

Une session lancée avec un faux HOME peut faire ouvrir à macOS la fenêtre « Trousseau introuvable »
(processus SecurityAgent). Le 2026-12-06, R-0003 en a ouvert des centaines sur l'écran de l'utilisateur.
La garde refuse de démarrer si une telle fenêtre est déjà ouverte, puis surveille : à la première
fenêtre nouvelle, elle la ferme en moins de 0,1 s. Le journal macOS du 2026-12-06 montre la cause : Chrome lancé
par une session (SecItemAdd « Chrome Safe Storage », erreur -25307, pas de trousseau par défaut) fait demander à authd
la création d'un trousseau. Non reproduit ensuite. `arreter_lot` : appelle aussi `sur_arret` à la première fenêtre."""
import os
import signal
import subprocess
import sys
import threading

NOM = "SecurityAgent"


def pids_agent(nom=NOM):
    """PIDs vivants du processus `nom` (vide hors macOS)."""
    if sys.platform != "darwin":
        return set()
    r = subprocess.run(["pgrep", "-x", nom], capture_output=True, text=True)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"pgrep a échoué ({r.returncode}) : {r.stderr.strip()}")
    return {int(p) for p in r.stdout.split()}


class Garde:
    def __init__(self, sur_arret, lister=pids_agent, tuer=None, intervalle=0.05, arreter_lot=False):
        self.sur_arret, self.lister, self.intervalle = sur_arret, lister, intervalle
        self.arreter_lot, self.fermees = arreter_lot, 0
        self.tuer = tuer or (lambda pid: os.kill(pid, signal.SIGTERM))
        self.declenchee = False
        self._stop = threading.Event()
        self._fil = None

    def demarrer(self):
        deja = self.lister()
        if deja:
            raise RuntimeError(f"une fenêtre système ({NOM}) est déjà ouverte : ferme-la avant de lancer le banc")
        self._fil = threading.Thread(target=self._boucle, daemon=True)
        self._fil.start()

    def verifier(self):
        """Un passage : ferme toute fenêtre ouverte et déclenche l'arrêt. Rend True si une fenêtre a été vue."""
        vus = self.lister()
        for pid in vus:
            try:
                self.tuer(pid)
                self.fermees += 1
            except ProcessLookupError:
                pass
        if vus and self.arreter_lot and not self.declenchee:
            self.declenchee = True
            self.sur_arret(f"fenêtre système {NOM} ouverte pendant le lot : fermée, lot arrêté")
        return bool(vus)

    def _boucle(self):
        while not self._stop.wait(self.intervalle):
            self.verifier()

    def arreter(self):
        self._stop.set()
        if self._fil:
            self._fil.join(timeout=5)
        self.verifier()
