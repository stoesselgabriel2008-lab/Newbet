"""Tests hors ligne : aucun appel réseau, aucune clé nécessaire.

    python -m unittest discover -s tests -v
"""

import io
import json
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fnbot import analyze, api, collect, design, history, report, store  # noqa: E402


def day(offset: int) -> str:
    """Date UTC à J+offset (0 = aujourd'hui)."""
    return (datetime.now(timezone.utc) + timedelta(days=offset)).strftime("%Y-%m-%d")


class ParseMetrics(unittest.TestCase):
    def test_merges_by_day_and_drops_empty_days(self):
        payload = {
            "uniquePlayers": [{"value": None, "timestamp": "2026-12-10T00:00:00.000Z"}, {"value": 120, "timestamp": "2026-12-11T00:00:00.000Z"}],
            "minutesPlayed": [{"value": None, "timestamp": "2026-12-10T00:00:00.000Z"}, {"value": 3000, "timestamp": "2026-12-11T00:00:00.000Z"}],
            "retention": [{"d1": None, "d7": None, "timestamp": "2026-12-10T00:00:00.000Z"}, {"d1": 0.3, "d7": None, "timestamp": "2026-12-11T00:00:00.000Z"}],
        }
        rows = api.parse_daily_metrics(payload)
        self.assertEqual(rows, [{"day": "2026-12-11", "unique_players": 120, "minutes_played": 3000, "d1": 0.3, "d7": None}])

    def test_empty_payload(self):
        self.assertEqual(api.parse_daily_metrics(None), [])
        self.assertEqual(api.parse_daily_metrics({}), [])


class Titles(unittest.TestCase):
    def test_fancy_fonts_and_stopwords(self):
        self.assertEqual(analyze.tokenize("𝗦𝗧𝗘𝗔𝗟 the 🧠 Brainrot!"), ["steal", "the", "brainrot"])
        terms = analyze.terms_of("STEAL THE BRAINROT")
        self.assertIn("steal", terms)
        self.assertIn("brainrot", terms)
        self.assertNotIn("the", terms)

    def test_versus_and_apostrophes(self):
        self.assertIn("red vs blue", analyze.terms_of("🔴 RED VS BLUE 🔵 (NEW)"))
        self.assertIn("don't", analyze.terms_of("DON’T SLIP [HORROR]"))
        self.assertNotIn("new", analyze.terms_of("🔴 RED VS BLUE 🔵 (NEW)"))

    def test_tag_pairs(self):
        self.assertEqual(analyze.tag_pairs_of(["tycoon", "simulator", "tycoon"]), ["simulator + tycoon"])


class RateLimit(unittest.TestCase):
    def test_slows_once_per_wave_then_recovers(self):
        rl = api.RateLimiter(20)
        for _ in range(10):  # une rafale de 429 simultanés
            rl.on_throttle()
        self.assertAlmostEqual(rl.rate, 14.0)
        for _ in range(300):
            rl.on_success()
        self.assertAlmostEqual(rl.rate, 15.0)
        self.assertLessEqual(rl.rate, rl.max_rate)

    def test_client_retries_429_then_succeeds(self):
        calls = []

        def fake_urlopen(req, timeout=None):
            calls.append(req.full_url)
            if len(calls) == 1:
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(b""))
            return io.BytesIO(b'{"ok": true}')

        client = api.EpicClient(rate=1000)
        with mock.patch("urllib.request.urlopen", fake_urlopen), mock.patch("time.sleep"):
            self.assertEqual(client.get("/islands/x"), {"ok": True})
        self.assertEqual(len(calls), 2)
        self.assertEqual(client.limiter.throttled, 1)

    def test_client_returns_none_on_404_and_raises_on_400(self):
        def not_found(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b""))

        def bad_request(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(b'{"errorMessage":"nope"}'))

        client = api.EpicClient(rate=1000)
        with mock.patch("urllib.request.urlopen", not_found):
            self.assertIsNone(client.get("/islands/x"))
        with mock.patch("urllib.request.urlopen", bad_request), self.assertRaises(api.ApiError):
            client.get("/islands/x")


def make_market_db(path: Path):
    """Marché synthétique : 40 îles installées, 1 île en hausse, 1 île lancée cette semaine, 1 mode Epic."""
    db = store.connect(path)
    today = day(0)
    catalog = []
    # rang 0 = la plus récente
    catalog.append({"code": "9000-0000-0001", "title": "GROW A CRYSTAL GARDEN", "creatorCode": "newbie", "tags": ["tycoon", "simulator"], "earnsPayout": True})
    for k in range(40):
        catalog.append({
            "code": f"1000-0000-{k:04d}", "title": f"MEGA TYCOON {k}" if k % 2 == 0 else f"ZONE WARS ARENA {k}",
            "creatorCode": f"c{k}", "tags": ["tycoon", "simulator"] if k % 2 == 0 else ["zonewars", "pvp"], "earnsPayout": True,
        })
    catalog.append({"code": "1000-0000-7777", "title": "PARKOUR ROCKET", "creatorCode": "riser", "tags": ["parkour", "deathrun"], "earnsPayout": True})
    catalog.append({"code": "set_br_playlists", "title": "Battle Royale", "creatorCode": "epic", "tags": [], "earnsPayout": False})
    catalog.append({"code": "1000-0000-9999", "title": "DEAD MAP", "creatorCode": "ghost", "tags": ["tycoon"], "earnsPayout": True})
    store.upsert_islands(db, catalog, today)
    store.set_meta(db, "catalog_synced", today)

    def rows(players_by_offset: dict[int, float], minutes_per_player: float = 20.0, d1: float = 0.2):
        return [
            {"day": day(off), "unique_players": p, "plays": p * 1.2, "minutes_played": p * minutes_per_player,
             "avg_minutes": minutes_per_player, "peak_ccu": p / 10, "favorites": p / 50, "recommendations": p / 100, "d1": d1, "d7": d1 / 2}
            for off, p in players_by_offset.items()
        ]

    week = range(-7, 1)  # 7 jours complets + aujourd'hui (partiel)
    for k in range(40):
        base = 50000 / (k + 1)
        store.save_metrics(db, f"1000-0000-{k:04d}", rows({o: base for o in week}), today)
    # en hausse : x4 entre le début et la fin de la semaine
    store.save_metrics(db, "1000-0000-7777", rows({o: 1500 * (1 + (o + 7) * 0.5) for o in week}), today)
    # lancée il y a 3 jours
    store.save_metrics(db, "9000-0000-0001", rows({-3: 4000, -2: 9000, -1: 15000, 0: 100}, minutes_per_player=35, d1=0.3), today)
    store.save_metrics(db, "set_br_playlists", rows({o: 2_000_000 for o in week}), today)
    store.save_metrics(db, "1000-0000-9999", [], today)
    db.commit()
    return db


class MarketAnalysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = make_market_db(Path(cls.tmp.name) / "t.sqlite")
        cls.market = analyze.build_market(cls.db, days=7, min_players=200, recent_n=5)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls.tmp.cleanup()

    def test_window_excludes_partial_today(self):
        self.assertEqual(len(self.market.window), 7)
        self.assertEqual(self.market.window[-1], day(-1))
        self.assertNotIn(day(0), self.market.window)

    def test_ranking_and_epic_excluded(self):
        top = self.market.islands[0]
        self.assertEqual(top.code, "1000-0000-0000")
        self.assertEqual(top.rank, 1)
        self.assertAlmostEqual(top.players, 50000)
        self.assertAlmostEqual(top.minutes, 1_000_000)
        self.assertNotIn("set_br_playlists", [i.code for i in self.market.islands])
        self.assertEqual([i.code for i in self.market.epic], ["set_br_playlists"])
        self.assertNotIn("1000-0000-9999", [i.code for i in self.market.islands])

    def test_newcomer_detected_and_uses_last_complete_day(self):
        new = self.market.newcomers
        self.assertEqual([i.code for i in new], ["9000-0000-0001"])
        self.assertEqual(new[0].last_players, 15000)  # pas les 100 du jour partiel
        self.assertEqual(new[0].first_day, day(-3))
        self.assertIsNone(new[0].growth)

    def test_riser_has_highest_growth(self):
        risers = self.market.risers
        self.assertEqual(risers[0].code, "1000-0000-7777")
        self.assertGreater(risers[0].growth, 1.5)
        flat = next(i for i in self.market.islands if i.code == "1000-0000-0005")
        self.assertLess(flat.growth, 1.0)  # stable en joueurs => perd un peu de part de marché

    def test_tag_stats(self):
        tags = {g.name: g for g in self.market.tags}
        tycoon = tags["tycoon"]
        self.assertEqual(tycoon.n_active, 21)  # 20 installées + la nouvelle
        self.assertEqual(tycoon.supply, 22)  # + l'île morte
        self.assertEqual(tycoon.n_new, 1)
        self.assertGreater(tycoon.new_share, 0)
        self.assertGreater(tycoon.depth10, 0)
        self.assertTrue(0 <= tycoon.score <= 100)
        self.assertIn("simulator + tycoon", {g.name for g in self.market.tag_pairs})

    def test_benchmarks(self):
        b = self.market.benchmarks
        self.assertEqual(b["top10"]["n"], 10)
        self.assertGreater(b["part_top10"], b["top10"]["seuil_minutes_jour"] / self.market.total_minutes)
        self.assertLessEqual(b["part_top100"], 1.0)

    def test_report_renders(self):
        with tempfile.TemporaryDirectory() as out:
            paths = report.write_report(self.market, Path(out), top=20)
            md = paths[1].read_text(encoding="utf-8")
            data = json.loads(paths[2].read_text(encoding="utf-8"))
        for heading in ("## 1. Le marché en bref", "## 3. Lancements réussis", "## 5. Genres", "## 6. Mécaniques"):
            self.assertIn(heading, md)
        self.assertIn("GROW A CRYSTAL GARDEN", md)
        self.assertEqual(data["top"][0]["code"], "1000-0000-0000")
        self.assertEqual(data["lancements_reussis"][0]["code"], "9000-0000-0001")

    def test_select_codes_resumes(self):
        self.assertEqual(collect.select_codes(self.db, "full"), [])  # tout a été relevé aujourd'hui
        self.db.execute("UPDATE islands SET last_scanned=? WHERE code='1000-0000-0003'", (day(-1),))
        self.assertEqual(collect.select_codes(self.db, "full"), ["1000-0000-0003"])
        self.assertIn("1000-0000-0003", collect.select_codes(self.db, "active"))
        self.db.rollback()

    def test_idea_check(self):
        out = analyze.check_ideas(self.db, ["tycoon", "Crystal Garden", "licorne"], min_players=200, recent_n=5)
        lines = {line.split("  ")[0].strip(): line for line in out.splitlines()[3:]}
        self.assertRegex(lines["tycoon"], r"tycoon\s+20\s+2\s")  # 20 titres au catalogue, dont 2 parmi les 5 plus récents
        self.assertIn("50.0k MEGA TYCOON 0", lines["tycoon"])
        self.assertRegex(lines["crystal garden"], r"crystal garden\s+1\s+1\s")
        self.assertRegex(lines["licorne"], r"licorne\s+0\s+0\s")
        self.assertIn("—", lines["licorne"])

    def test_opportunities_and_prompt(self):
        groups = design.pick_opportunities(self.market, count=2)
        self.assertTrue(groups)
        prompt = design.build_prompt(self.market, groups[0])
        self.assertIn("<donnees>", prompt)
        self.assertIn(groups[0].name, prompt)
        self.assertIn("Code Verse", prompt)
        forced = design.pick_opportunities(self.market, genre="tycoon")
        self.assertEqual(forced[0].name, "tycoon")
        self.assertEqual(design.pick_opportunities(self.market, genre="inexistant"), [])


class HistoryRoundTrip(unittest.TestCase):
    def test_export_then_restore_on_a_fresh_machine(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            db = make_market_db(tmp / "a.sqlite")
            before = analyze.build_market(db, min_players=200, recent_n=5)
            files = history.export(db, tmp / "history", min_players=20)
            self.assertEqual(len(files), 7)  # 7 jours complets, pas le jour partiel
            self.assertEqual(history.export(db, tmp / "history")[-1].name, f"{day(-1)}.csv.gz")  # ré-export : seuls les 2 derniers
            catalog = [dict(code=r["code"], title=r["title"], creatorCode=r["creator"], tags=json.loads(r["tags"]), earnsPayout=True)
                       for r in db.execute("SELECT * FROM islands ORDER BY catalog_pos")]
            db.close()

            # machine neuve : le catalogue a gagné une île publiée depuis l'export
            fresh = store.connect(tmp / "b.sqlite")
            newer = [{"code": "9999-0000-0001", "title": "BRAND NEW", "creatorCode": "x", "tags": [], "earnsPayout": True}]
            store.upsert_islands(fresh, newer + catalog, day(0))
            store.set_meta(fresh, "catalog_synced", day(0))
            stats = history.restore(fresh, tmp / "history")
            self.assertEqual(stats["files"], 7)
            self.assertEqual(stats["known"], len(catalog))
            after = analyze.build_market(fresh, min_players=200, recent_n=6)
            self.assertEqual([i.code for i in after.islands], [i.code for i in before.islands])
            self.assertAlmostEqual(after.total_minutes, before.total_minutes)
            # seule la nouvelle île reste à relever en mode complet
            self.assertEqual(collect.select_codes(fresh, "full"), ["9999-0000-0001"])
            fresh.close()


SSE = "".join(
    f"event: {e['type']}\ndata: {json.dumps(e)}\n\n"
    for e in (
        {"type": "message_start", "message": {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
                                              "content": [], "stop_reason": None, "stop_sequence": None,
                                              "usage": {"input_tokens": 10, "output_tokens": 1}}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "# Dossier "}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "de test"}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 5}},
        {"type": "message_stop"},
    )
)


class GenerateWithMockedApi(unittest.TestCase):
    """Vérifie la requête envoyée à l'API Claude sans rien dépenser (transport simulé)."""

    def test_request_shape_and_result(self):
        try:
            import anthropic
            import httpx2
        except ImportError:
            self.skipTest("SDK anthropic non installé")
        seen = {}

        def handler(request):
            seen["url"] = str(request.url)
            seen["beta"] = request.headers.get("anthropic-beta", "")
            seen["body"] = json.loads(request.content)
            return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=SSE.encode())

        client = anthropic.Anthropic(api_key="test", http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))
        text = design.generate("bonjour", echo=False, client=client)
        self.assertEqual(text, "# Dossier de test")
        body = seen["body"]
        self.assertEqual(body["model"], "claude-opus-5-5")
        self.assertEqual(body["thinking"], {"type": "adaptive"})
        self.assertEqual(body["output_config"], {"effort": "high"})
        self.assertEqual(body["fallbacks"], "default")
        self.assertTrue(body["stream"])
        self.assertIn("server-side-fallback-2026-07-01", seen["beta"])
        self.assertEqual(body["messages"], [{"role": "user", "content": "bonjour"}])


if __name__ == "__main__":
    unittest.main()
