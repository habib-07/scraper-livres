"""Client HTTP poli : respect de robots.txt, limitation de débit, reprises."""
from __future__ import annotations

import logging
import threading
import time
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger(__name__)

USER_AGENT = "scraper-livres/1.0 (projet portfolio ; usage pédagogique)"


class ClientPoli:
    def __init__(self, delai: float = 0.5, timeout: float = 15.0,
                 respecter_robots: bool = True):
        self.delai = delai
        self.timeout = timeout
        self.respecter_robots = respecter_robots
        self._robots: dict[str, robotparser.RobotFileParser] = {}
        self._verrou = threading.Lock()
        self._dernier_appel = 0.0

        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        reprises = Retry(total=4, backoff_factor=1.0,
                         status_forcelist=[429, 500, 502, 503, 504],
                         allowed_methods=["GET"])
        self.session.mount("http://", HTTPAdapter(max_retries=reprises))
        self.session.mount("https://", HTTPAdapter(max_retries=reprises))

    def autorise(self, url: str) -> bool:
        if not self.respecter_robots:
            return True
        racine = "{0.scheme}://{0.netloc}".format(urlparse(url))
        if racine not in self._robots:
            rp = robotparser.RobotFileParser(urljoin(racine, "/robots.txt"))
            try:
                rp.read()
            except Exception:  # robots.txt injoignable : on reste prudent mais on continue
                log.warning("robots.txt illisible pour %s", racine)
                rp.allow_all = True
            self._robots[racine] = rp
        return self._robots[racine].can_fetch(USER_AGENT, url)

    def _attendre(self):
        # Débit global limité, même avec plusieurs threads.
        with self._verrou:
            attente = self._dernier_appel + self.delai - time.monotonic()
            if attente > 0:
                time.sleep(attente)
            self._dernier_appel = time.monotonic()

    def get(self, url: str) -> str:
        if not self.autorise(url):
            raise PermissionError(f"Interdit par robots.txt : {url}")
        self._attendre()
        reponse = self.session.get(url, timeout=self.timeout)
        reponse.raise_for_status()
        reponse.encoding = "utf-8"
        return reponse.text
