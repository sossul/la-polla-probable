import unittest
from datetime import date
from unittest.mock import patch

from polymarket_score_bot import (
    extract_slug,
    find_exact_score_events_by_date,
    most_probable_specific_score,
    parse_score_markets,
)


class ExtractSlugTests(unittest.TestCase):
    def test_sports_url(self):
        value = "https://polymarket.com/es/sports/world-cup/fifwc-aus-tur-2026-06-14"
        self.assertEqual(extract_slug(value), "fifwc-aus-tur-2026-06-14")

    def test_event_url(self):
        value = "https://polymarket.com/event/sample-event"
        self.assertEqual(extract_slug(value), "sample-event")

    def test_plain_slug(self):
        self.assertEqual(extract_slug("sample-event"), "sample-event")


class MarketParsingTests(unittest.TestCase):
    def test_orders_by_yes_price_not_volume(self):
        event = {
            "markets": [
                {
                    "groupItemTitle": "Australia 1 - 2 Turkiye",
                    "outcomes": '["Yes", "No"]',
                    "outcomePrices": '["0.10", "0.90"]',
                    "volumeNum": 145000,
                    "active": True,
                    "closed": False,
                },
                {
                    "groupItemTitle": "Australia 0 - 1 Turkiye",
                    "outcomes": '["Yes", "No"]',
                    "outcomePrices": '["0.20", "0.80"]',
                    "volumeNum": 72900,
                    "active": True,
                    "closed": False,
                },
            ]
        }
        markets = parse_score_markets(event)
        self.assertEqual(markets[0].score, "Australia 0 - 1 Turkiye")
        self.assertEqual(markets[0].probability_percent, 20)

    def test_excludes_any_other_score_from_specific_prediction(self):
        event = {
            "markets": [
                {
                    "groupItemTitle": "Any Other Score",
                    "outcomePrices": '["0.60", "0.40"]',
                    "volumeNum": 5000,
                },
                {
                    "groupItemTitle": "Germany 3 - 0 Curacao",
                    "outcomePrices": '["0.15", "0.85"]',
                    "volumeNum": 1000,
                },
            ]
        }
        markets = parse_score_markets(event)
        winner = most_probable_specific_score(markets)
        self.assertEqual(winner.score, "Germany 3 - 0 Curacao")

    def test_excludes_prefixed_any_other_score(self):
        event = {
            "markets": [
                {
                    "groupItemTitle": "Exact Score: Any Other Score",
                    "outcomePrices": '["0.24", "0.76"]',
                    "bestAsk": 0.24,
                },
                {
                    "groupItemTitle": "Saudi Arabia 0 - 2 Uruguay",
                    "outcomePrices": '["0.17", "0.83"]',
                    "bestAsk": 0.17,
                },
            ]
        }
        winner = most_probable_specific_score(parse_score_markets(event))
        self.assertEqual(winner.score, "Saudi Arabia 0 - 2 Uruguay")

    def test_uses_best_ask_like_the_polymarket_yes_button(self):
        event = {
            "markets": [
                {
                    "groupItemTitle": "Germany 3 - 0 Curacao",
                    "outcomePrices": '["0.145", "0.855"]',
                    "bestAsk": 0.15,
                    "volumeNum": 1000,
                }
            ]
        }
        market = parse_score_markets(event)[0]
        self.assertEqual(market.probability_percent, 15)


class DailyEventsTests(unittest.TestCase):
    @patch("polymarket_score_bot.api_get")
    def test_filters_and_orders_exact_score_events(self, api_get):
        api_get.return_value = [
            {
                "title": "Later - Exact Score",
                "slug": "later-exact-score",
                "startTime": "2026-06-14T20:00:00Z",
            },
            {
                "title": "Main Match",
                "slug": "main-match",
                "startTime": "2026-06-14T10:00:00Z",
            },
            {
                "title": "Earlier - Exact Score",
                "slug": "earlier-exact-score",
                "startTime": "2026-06-14T12:00:00Z",
            },
        ]
        events = find_exact_score_events_by_date(date(2026, 6, 14))
        self.assertEqual(
            [event["slug"] for event in events],
            ["earlier-exact-score", "later-exact-score"],
        )
        api_get.assert_called_once()


if __name__ == "__main__":
    unittest.main()
