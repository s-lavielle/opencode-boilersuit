"""Tests de tools/hostrelay.py (relais de commandes hôtes : client) et de
tools/hostrelayd.sh (démon).

Pourquoi : en mode container, seule une commande exécutée sur l'hôte
bénéficie de l'identité SSH de l'utilisateur ; le relais par démon
(file `opencode-home/host-relay/`, `tools/hostrelayd.sh`) relocalise
l'exécution sur l'hôte. Ces tests verrouillent le protocole par fichiers
(demande `<id>.req` atomique : version, jeton, délai, argv — réponse
`<id>.done` : statut puis sortie), le contrôle de jeton (la file
partagée n'est pas une autorisation) et le nettoyage systématique.

Ils protègent aussi l'incident de 2026-12 : des démons de relais issus de
plusieurs `$HOME` se partageaient la file avec des jetons divergents — le
plus rapide refusait « jeton » les demandes légitimes de l'autre (`git.push`
semblait toujours échouer alors que les pushes partaient), et deux démons
pouvaient exécuter la même commande. Garanties visées : un seul démon par
file (verrou kernel), une demande traitée une seule fois (réclamation
atomique), un refus de jeton qui dit comment se remettre en service.
"""

import os
import stat
import subprocess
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
DAEMON = Path(__file__).resolve().parents[1] / "hostrelayd.sh"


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

    def test_jeton_refuse_indique_le_depannage(self):
        """Refus de jeton : la source du jeton et la voie de déblocage sont nommées.

        Pourquoi : incident de 2026-12 — un refus « jeton » opaque (« commande
        échouée (jeton) : jeton refusé ») a fait diagnostiquer à une session un
        bug de déclaration de l'alias `boilersuit.git.push`, alors que le démon
        hôte tournait avec un autre jeton. Le message doit empêcher cette
        méprise — et ne jamais exposer le jeton lui-même.
        """
        daemon = FakeDaemon(self.relay_dir, answer="ko jeton\njeton refusé\n")
        self.addCleanup(daemon.close)

        ok, detail = hostrelay.request(["git", "push"])

        self.assertFalse(ok)
        self.assertIn("jeton de relais refusé", detail)
        self.assertIn("boilersuit start", detail)
        self.assertIn("HOSTRELAY_TOKEN", detail)  # la source, nommée
        self.assertNotIn(TOKEN, detail)           # jamais le jeton

    def test_fichiers_retires_dans_tous_les_cas(self):
        """Une réponse tardive ne laisse aucune demande oubliée dans la file."""
        daemon = FakeDaemon(self.relay_dir)
        self.addCleanup(daemon.close)

        hostrelay.request(["git", "push"])
        self.assertEqual(list(self.relay_dir.iterdir()), [])


class DaemonScriptTest(unittest.TestCase):
    """Le vrai démon (tools/hostrelayd.sh) : garde hôte, verrou, réclamation, jeton.

    Pourquoi : l'incident de 2026-12 venait de démons de relais concurrents
    sur une file partagée — refus « jeton » des demandes légitimes et double
    exécution des commandes. Ces tests démarrent le démon lui-même ; le client
    est joué à la main selon le protocole (demande `<id>.req`, réponse
    `<id>.done`, retrait des fichiers).
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.relay_dir = Path(self._tmp.name) / "host-relay"
        self.relay_dir.mkdir()
        self.token_file = Path(self._tmp.name) / "host-relay.token"
        self.log_file = Path(self._tmp.name) / "daemon.log"
        self.marker = Path(self._tmp.name) / "executions.log"
        self.daemons: list[subprocess.Popen] = []
        self.addCleanup(self._stop_daemons)

    def _stop_daemons(self):
        for process in self.daemons:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    stream.close()

    def _start_daemon(self, force: str = "host") -> subprocess.Popen:
        env = {**os.environ, "HOSTRELAY_FORCE": force}
        process = subprocess.Popen(
            ["bash", str(DAEMON),
             str(self.relay_dir), str(self.log_file), str(self.token_file)],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.daemons.append(process)
        return process

    def _wait_log(self, text: str, timeout: float = 5.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            content = self.log_file.read_text(encoding="utf-8") if self.log_file.exists() else ""
            if text in content:
                return
            time.sleep(0.05)
        self.fail(f"le journal du démon ne porte pas {text!r}")

    def _commande(self) -> list[str]:
        """Commande tracée : une ligne écrite dans le marqueur par exécution."""
        return [
            sys.executable, "-c",
            "import sys; open(sys.argv[1], 'a', encoding='utf-8').write('x\\n')",
            str(self.marker),
        ]

    def _post(self, name: str, token: str, argv: list[str], timeout: int = 30) -> None:
        body = "\n".join(["v1", token, str(timeout), *argv]) + "\n"
        (self.relay_dir / f"{name}.req").write_text(body, encoding="utf-8")

    def _daemon_token(self) -> str:
        """Le jeton détenu par le démon (créé au démarrage, jamais supposé)."""
        return self.token_file.read_text(encoding="utf-8").strip()

    def _read_reply(self, name: str, cleanup: bool = True, timeout: float = 8.0) -> str:
        """Réponse du démon, en jouant le client (retrait des fichiers après lecture)."""
        done = self.relay_dir / f"{name}.done"
        req = self.relay_dir / f"{name}.req"
        run = self.relay_dir / f"{name}.run"
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                if done.exists():
                    return done.read_text(encoding="utf-8")
                time.sleep(0.05)
            self.fail("le démon n'a pas répondu")
        finally:
            if cleanup:
                req.unlink(missing_ok=True)
                run.unlink(missing_ok=True)
                done.unlink(missing_ok=True)

    def test_refus_dans_un_conteneur(self):
        """Hors de l'hôte, le démon ne s'installe pas et ne crée aucun jeton.

        Pourquoi : un démon démarré depuis un conteneur détient un jeton qui
        n'est pas celui de l'hôte et refuse les demandes légitimes (incident
        de 2026-12) — mieux vaut ne pas le laisser briguer la file.
        """
        process = self._start_daemon(force="container")

        self.assertEqual(process.wait(timeout=5), 1)
        self.assertIn("conteneur", process.stderr.read())
        self.assertFalse(self.token_file.exists())

    def test_un_seul_demon_par_file(self):
        """Un second démon ne s'installe pas sur une file déjà servie (verrou kernel)."""
        first = self._start_daemon()
        self._wait_log("démon de relais démarré")

        second = self._start_daemon()
        self.assertEqual(second.wait(timeout=5), 0)
        self.assertIn("verrou", second.stderr.read())
        self.assertIsNone(first.poll())

        self._post("t1", self._daemon_token(), self._commande())
        self.assertEqual(self._read_reply("t1").splitlines()[0], "ok")

    def test_demande_traitee_une_seule_fois(self):
        """Une demande est exécutée une seule fois, sans fichier laissé derrière.

        Pourquoi : sans réclamation atomique, deux démons exécutaient le même
        `git push` et couraient vers la même réponse (incident de 2026-12).
        """
        self._start_daemon()
        self._wait_log("démon de relais démarré")

        self._post("t1", self._daemon_token(), self._commande())
        reply = self._read_reply("t1", cleanup=False)
        self.assertEqual(reply.splitlines()[0], "ok")

        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and list(self.relay_dir.glob("*.run")):
            time.sleep(0.05)
        # Le démon doit avoir rendu la demande (.req) et son traitement
        # (.run) ; la réponse (.done) est retirée par le client (voir
        # test_fichiers_retires_dans_tous_les_cas).
        reste = [p.name for p in self.relay_dir.iterdir()
                 if p.suffix in (".req", ".run")]
        self.assertEqual(reste, [])
        self.assertEqual(self.marker.read_text(encoding="utf-8").splitlines(), ["x"])

    def test_jeton_etranger_refuse_sans_execution(self):
        """Un jeton inconnu est refusé — aucune commande n'est exécutée."""
        self._start_daemon()
        self._wait_log("démon de relais démarré")

        self._post("t1", "autre-jeton-que-celui-du-daemon", self._commande())
        reply = self._read_reply("t1")

        self.assertEqual(reply.splitlines()[0], "ko jeton")
        self.assertFalse(self.marker.exists())

    def test_jeton_cree_par_le_demon(self):
        """Le démon crée son jeton au démarrage (0600) : une seule source de vérité."""
        self.assertFalse(self.token_file.exists())
        self._start_daemon()
        self._wait_log("démon de relais démarré")

        self.assertTrue(self.token_file.is_file())
        self.assertEqual(stat.S_IMODE(self.token_file.stat().st_mode), 0o600)
        token = self.token_file.read_text(encoding="utf-8").strip()
        self.assertTrue(token)

        self._post("t1", token, self._commande())
        self.assertEqual(self._read_reply("t1").splitlines()[0], "ok")


if __name__ == "__main__":
    unittest.main()
