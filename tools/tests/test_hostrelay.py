"""Tests de tools/hostrelay.py (relais de commandes hôtes : client).

Pourquoi : en mode container, seule une commande exécutée sur l'hôte
bénéficie de l'identité SSH de l'utilisateur ; le relais par démon
(file `opencode-home/host-relay/`, `tools/hostrelayd.sh`) relocalise
l'exécution sur l'hôte. Ces tests verrouillent le protocole par fichiers
(demande `<id>.req` atomique : version, jeton, délai, argv — réponse
`<id>.done` : statut puis sortie), le contrôle de jeton (la file
partagée n'est pas une autorisation) et le nettoyage systématique.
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

import hostrelay  # noqa: E402

TOKEN = "jeton-de-test-0123456789abcdef"


class FakeDaemon:
    """Démon factice : répond aux demandes de la file comme hostrelayd.sh."""

    def __init__(self, relay_dir: Path, answer: str = "ok\nsortie\n", delay: float = 0.0):
        self.relay_dir = relay_dir
        self.answer = answer
        self.delay = delay
        self.seen: list[str] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        while not self._stop.is_set():
            for req in self.relay_dir.glob("*.req"):
                done = req.with_suffix(".done")
                if done.exists():
                    continue
                if self.delay:
                    time.sleep(self.delay)
                self.seen.append(req.read_text(encoding="utf-8"))
                tmp = done.with_suffix(".tmp")
                tmp.write_text(self.answer, encoding="utf-8")
                tmp.replace(done)
            time.sleep(0.02)

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)


class RequestTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.relay_dir = Path(self._tmp.name)
        patcher = mock.patch.object(hostrelay, "RELAY_DIR", self.relay_dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        margin = mock.patch.object(hostrelay, "WAIT_MARGIN", 0.5)
        margin.start()
        self.addCleanup(margin.stop)
        env = mock.patch.dict(os.environ, {"HOSTRELAY_TOKEN": TOKEN})
        env.start()
        self.addCleanup(env.stop)

    def test_requete_reussie(self):
        """Ok : la sortie du démon remonte, l'argv est transmis ligne à ligne."""
        daemon = FakeDaemon(self.relay_dir)
        self.addCleanup(daemon.close)

        ok, detail = hostrelay.request(["git", "-C", "/p", "push", "origin", "v1/1-fix"])

        self.assertTrue(ok)
        self.assertEqual(detail, "sortie")
        self.assertEqual(daemon.seen, [
            f"v1\n{TOKEN}\n120\ngit\n-C\n/p\npush\norigin\nv1/1-fix\n",
        ])

    def test_echec_rapporte_par_le_daemon(self):
        """Ko : code de sortie et sortie de la commande remontent à l'appelant."""
        daemon = FakeDaemon(self.relay_dir, answer="ko 128\nfatal: acces refuse\n")
        self.addCleanup(daemon.close)

        ok, detail = hostrelay.request(["git", "push"])

        self.assertFalse(ok)
        self.assertIn("128", detail)
        self.assertIn("fatal: acces refuse", detail)

    def test_jeton_manquant_refuse_avant_ecriture(self):
        """Sans jeton, aucune demande n'écrit dans la file partagée."""
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("HOSTRELAY_TOKEN", None)
        token_file = mock.patch.object(
            hostrelay, "TOKEN_FILE", self.relay_dir / "absent.token"
        )
        token_file.start()
        self.addCleanup(token_file.stop)

        ok, detail = hostrelay.request(["git", "push"])

        self.assertFalse(ok)
        self.assertIn("jeton", detail)
        self.assertEqual(list(self.relay_dir.glob("*.req")), [])

    def test_arguments_inexploitables_refuses(self):
        """Retour à la ligne ou argument vide : refus — le protocole est ligne à ligne."""
        daemon = FakeDaemon(self.relay_dir)
        self.addCleanup(daemon.close)

        for argv in (["git", "push\nautre"], ["git", ""], []):
            ok, detail = hostrelay.request(argv)
            self.assertFalse(ok, argv)
            self.assertIn("inexploitable", detail)

        self.assertEqual(daemon.seen, [])

    def test_sans_reponse_le_daemon_est_inactif(self):
        ok, detail = hostrelay.request(["git", "push"], timeout=1)

        self.assertFalse(ok)
        self.assertIn("démon inactif", detail)

    def test_fichiers_retires_dans_tous_les_cas(self):
        """Une réponse tardive ne laisse aucune demande oubliée dans la file."""
        daemon = FakeDaemon(self.relay_dir)
        self.addCleanup(daemon.close)

        hostrelay.request(["git", "push"])
        self.assertEqual(list(self.relay_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
