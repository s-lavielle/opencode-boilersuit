"""Tests de tools/urlrelay.py (ouverture d'URL : local puis relais démon).

Pourquoi : seule une commande exécutée sur l'hôte peut lancer le
navigateur de l'utilisateur ; le relais par démon (file
`opencode-home/url-relay/`) sert les commandes qui tournent dans un
conteneur (image d'outillage). Ces tests verrouillent le protocole par
fichiers (demande atomique, réponse `<id>.done`) et la chaîne
local → relais → causes cumulées.
"""

import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import urlrelay  # noqa: E402


class FakeDaemon:
    """Démon facture : répond aux demandes de la file comme urlrelayd.sh."""

    def __init__(self, relay_dir: Path, answer: str = "ok", delay: float = 0.0):
        self.relay_dir = relay_dir
        self.answer = answer
        self.delay = delay
        self.seen: list[str] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        while not self._stop.is_set():
            for req in self.relay_dir.glob("*.url"):
                done = req.with_suffix(".done")
                if done.exists():
                    continue
                if self.delay:
                    time.sleep(self.delay)
                self.seen.append(req.read_text(encoding="utf-8"))
                done.write_text(self.answer + "\n", encoding="utf-8")
            time.sleep(0.02)

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)


class RequestTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.relay_dir = Path(self._tmp.name)
        patcher = mock.patch.object(urlrelay, "RELAY_DIR", self.relay_dir)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_requete_reussie(self):
        daemon = FakeDaemon(self.relay_dir)
        self.addCleanup(daemon.close)

        ok, detail = urlrelay.request("http://x")

        self.assertTrue(ok)
        self.assertEqual(detail, "")
        self.assertEqual(daemon.seen, ["http://x\n"])

    def test_echec_rapporte_par_le_daemon(self):
        daemon = FakeDaemon(self.relay_dir, answer="ko xdg-open code 3")
        self.addCleanup(daemon.close)

        ok, detail = urlrelay.request("http://x")

        self.assertFalse(ok)
        self.assertIn("code 3", detail)

    def test_sans_reponse_le_daemon_est_inactif(self):
        ok, detail = urlrelay.request("http://x", timeout=0.3)

        self.assertFalse(ok)
        self.assertIn("démon inactif", detail)

    def test_demande_retiree_dans_tous_les_cas(self):
        """Une réponse tardive ne doit pas ouvrir une page oubliée."""
        urlrelay.request("http://x", timeout=0.3)
        self.assertEqual(list(self.relay_dir.glob("*.url")), [])
        self.assertEqual(list(self.relay_dir.glob("*.done")), [])

    def test_nom_de_demande_ne_parait_qu_une_fois_le_contenu_complet(self):
        """Le démon ne doit jamais lire une demande à moitié écrite."""
        daemon = FakeDaemon(self.relay_dir)
        self.addCleanup(daemon.close)

        urlrelay.request("http://x")

        self.assertEqual(daemon.seen, ["http://x\n"])


class OpenInBrowserTest(unittest.TestCase):
    def test_succes(self):
        result = mock.Mock(returncode=0)
        with mock.patch.object(urlrelay.subprocess, "run", return_value=result):
            self.assertEqual(urlrelay.open_in_browser("http://x"), (True, ""))

    def test_echec(self):
        result = mock.Mock(returncode=3)
        with mock.patch.object(urlrelay.subprocess, "run", return_value=result):
            ok, cause = urlrelay.open_in_browser("http://x")
        self.assertFalse(ok)
        self.assertIn("code 3", cause)

    def test_xdg_open_absent(self):
        """Pas de xdg-open (exécution dans l'image, environnement sans navigateur)."""
        with mock.patch.object(
            urlrelay.subprocess, "run", side_effect=FileNotFoundError("xdg-open")
        ):
            ok, cause = urlrelay.open_in_browser("http://x")
        self.assertFalse(ok)
        self.assertIn("absent", cause)

    def test_toujours_vivant_apres_delai_suppose_succes(self):
        """Certains xdg-open restent bloqués sur le navigateur lancé."""
        with mock.patch.object(
            urlrelay.subprocess,
            "run",
            side_effect=urlrelay.subprocess.TimeoutExpired(["xdg-open"], 5),
        ):
            self.assertEqual(urlrelay.open_in_browser("http://x"), (True, ""))


class OpenUrlTest(unittest.TestCase):
    def test_ouverture_locale(self):
        with mock.patch.object(urlrelay, "open_in_browser", return_value=(True, "")):
            with mock.patch.object(urlrelay, "request") as relay:
                ok, detail = urlrelay.open_url("http://x")
        self.assertTrue(ok)
        self.assertEqual(detail, "navigateur local")
        relay.assert_not_called()

    def test_repli_sur_le_relais(self):
        """xdg-open absent (image d'outillage) : le démon hôte ouvre la page."""
        with mock.patch.object(
            urlrelay, "open_in_browser", return_value=(False, "xdg-open absent")
        ):
            with mock.patch.object(urlrelay, "request", return_value=(True, "")):
                ok, detail = urlrelay.open_url("http://x")
        self.assertTrue(ok)
        self.assertEqual(detail, "relais hôte")

    def test_double_echec_cumule_les_causes(self):
        with mock.patch.object(
            urlrelay, "open_in_browser", return_value=(False, "cause locale")
        ):
            with mock.patch.object(
                urlrelay, "request", return_value=(False, "cause relais")
            ):
                ok, detail = urlrelay.open_url("http://x")
        self.assertFalse(ok)
        self.assertIn("cause locale", detail)
        self.assertIn("cause relais", detail)


if __name__ == "__main__":
    unittest.main()
