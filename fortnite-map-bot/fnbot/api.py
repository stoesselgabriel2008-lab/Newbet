"""Client de l'API publique « Fortnite Ecosystem » d'Epic Games.

Source officielle et gratuite, sans clé : https://api.fortnite.com/ecosystem/v1
  - /islands                       catalogue paginé (1000 max par page)
  - /islands/{code}                fiche d'une île
  - /islands/{code}/metrics/day    7 derniers jours de métriques
  - /genres                        les 13 genres officiels
  - /genres/{slug}/rankings        classement de toutes les îles d'un genre (instantané horaire)
Spécification complète : https://api.fortnite.com/ecosystem/v1/docs/openapi.yaml

Le client se limite lui-même (≈20 requêtes/s par défaut) et ralentit tout seul
dès que l'API répond 429, pour rester un bon citoyen de l'API.
"""

from __future__ import annotations

import json
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Iterator

BASE = "https://api.fortnite.com/ecosystem/v1"
USER_AGENT = "fnbot/0.1 (island trend analysis)"

METRIC_KEYS = {
    # clé API -> colonne en base
    "uniquePlayers": "unique_players",
    "plays": "plays",
    "minutesPlayed": "minutes_played",
    "averageMinutesPerPlayer": "avg_minutes",
    "peakCCU": "peak_ccu",
    "favorites": "favorites",
    "recommendations": "recommendations",
}


class ApiError(RuntimeError):
    pass


class RateLimiter:
    """Espace les requêtes ; ralentit sur 429, ré-accélère doucement (AIMD)."""

    def __init__(self, rate: float, min_rate: float = 2.0):
        self.rate = float(rate)
        self.max_rate = float(rate)
        self.min_rate = min_rate
        self._lock = threading.Lock()
        self._next = time.monotonic()
        self._ok_streak = 0
        self._last_cut = 0.0
        self.throttled = 0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next)
            self._next = slot + 1.0 / self.rate
        delay = slot - now
        if delay > 0:
            time.sleep(delay)

    def on_success(self) -> None:
        with self._lock:
            self._ok_streak += 1
            if self._ok_streak >= 300 and self.rate < self.max_rate:
                self.rate = min(self.max_rate, self.rate + 1.0)
                self._ok_streak = 0

    def on_throttle(self) -> None:
        with self._lock:
            self.throttled += 1
            self._ok_streak = 0
            now = time.monotonic()
            if now - self._last_cut > 2.0:  # une seule baisse par vague de 429
                self.rate = max(self.min_rate, self.rate * 0.7)
                self._last_cut = now
                self._next = max(self._next, now + 1.5)


class EpicClient:
    def __init__(self, rate: float = 20.0, timeout: float = 30.0, retries: int = 7):
        self.limiter = RateLimiter(rate)
        self.timeout = timeout
        self.retries = retries

    def get(self, path: str, params: dict | None = None) -> dict | None:
        """GET JSON. Renvoie None sur 404. Réessaie sur 429 / 5xx / erreurs réseau."""
        url = path if path.startswith("http") else BASE + path
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        last_err: Exception | None = None
        for attempt in range(self.retries):
            self.limiter.wait()
            req = urllib.request.Request(
                url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.load(resp)
                self.limiter.on_success()
                return data
            except urllib.error.HTTPError as err:
                if err.code == 404:
                    return None
                if err.code == 429:
                    self.limiter.on_throttle()
                elif err.code < 500:
                    body = err.read().decode("utf-8", "replace")[:300]
                    raise ApiError(f"HTTP {err.code} sur {url}: {body}") from err
                last_err = err
            except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError, OSError) as err:
                last_err = err
            time.sleep(min(30.0, 0.5 * 2**attempt) + random.random() * 0.5)
        raise ApiError(f"Échec après {self.retries} essais sur {url}: {last_err!r}")

    def iter_catalog(self, page_size: int = 1000) -> Iterator[list[dict]]:
        """Parcourt tout le catalogue, page par page."""
        path: str | None = f"/islands?size={page_size}"
        while path:
            # links.next est relatif à la racine de l'hôte (« /ecosystem/v1/... »)
            url = path if path.startswith("/islands") else "https://api.fortnite.com" + path
            page = self.get(url)
            if not page:
                return
            rows = page.get("data") or []
            if not rows:
                return
            yield rows
            path = (page.get("links") or {}).get("next")

    def genres(self) -> list[dict]:
        """Les genres officiels d'Epic : [{slug, displayName}, …]."""
        return (self.get("/genres") or {}).get("data") or []

    def genre_ranking(self, slug: str, at: str | None = None, limit: int | None = None) -> tuple[dict, list[tuple[int, str]]]:
        """Classement officiel d'un genre : (métadonnées, [(rang, code), …]) du 1er au `limit`-ième.

        `at` (ISO 8601, à l'heure près, 7 jours max) lit un instantané passé ;
        par défaut, le plus récent. Les métadonnées donnent `total` et `snapshot`.
        """
        params: dict = {"size": 1000}
        if at:
            params["at"] = at
        url: str | None = f"/genres/{slug}/rankings"
        rows: list[tuple[int, str]] = []
        meta: dict = {}
        while url:
            page = self.get(url, params)
            params = None  # le lien « next » porte déjà tous les paramètres
            if not page:
                break
            meta = meta or (page.get("meta") or {})
            data = page.get("data") or []
            rows += [(item["rank"], item["islandCode"]) for item in data]
            nxt = (page.get("links") or {}).get("next")
            url = "https://api.fortnite.com" + nxt if nxt and data else None
            if limit and len(rows) >= limit:
                rows = rows[:limit]
                break
        return meta, rows

    def island(self, code: str) -> dict | None:
        return self.get(f"/islands/{code}")

    def island_metrics(self, code: str, history_days: int = 7) -> dict | None:
        """Métriques quotidiennes sur la plus grande fenêtre permise (7 jours + jour en cours).

        Sans `from`, l'API ne renvoie que 2 jours. Le dernier point est le jour
        en cours, donc partiel : l'analyse l'ignore.
        """
        now = datetime.now(timezone.utc)
        for back in (history_days, history_days - 1):  # 2e essai si on passe minuit UTC
            start = (now - timedelta(days=back)).strftime("%Y-%m-%dT00:00:00.000Z")
            try:
                return self.get(f"/islands/{code}/metrics/day", {"from": start})
            except ApiError as err:
                if "from timestamp" not in str(err):
                    raise
        return self.get(f"/islands/{code}/metrics/day")


def parse_daily_metrics(payload: dict | None) -> list[dict]:
    """Aplati la réponse /metrics/day en une ligne par jour.

    Ne garde que les jours où au moins une valeur est renseignée (Epic renvoie
    null quand la donnée n'est pas encore calculée ou que l'île est trop petite).
    """
    if not payload:
        return []
    days: dict[str, dict] = {}
    for api_key, col in METRIC_KEYS.items():
        for point in payload.get(api_key) or []:
            if point.get("value") is None:
                continue
            day = point["timestamp"][:10]
            days.setdefault(day, {"day": day})[col] = point["value"]
    for point in payload.get("retention") or []:
        if point.get("d1") is None and point.get("d7") is None:
            continue
        day = point["timestamp"][:10]
        row = days.setdefault(day, {"day": day})
        row["d1"] = point.get("d1")
        row["d7"] = point.get("d7")
    return [days[d] for d in sorted(days)]
