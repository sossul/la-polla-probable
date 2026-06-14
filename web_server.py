#!/usr/bin/env python3
"""Small local web server for the Polymarket exact-score viewer."""

from __future__ import annotations

import json
import os
from dataclasses import asdict
from datetime import date, datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from polymarket_score_bot import (
    BotError,
    build_daily_results,
    is_specific_score,
)


ROOT = Path(__file__).resolve().parent / "web"


def parse_day(value: str | None) -> date:
    if not value:
        return datetime.now().astimezone().date()
    return date.fromisoformat(value)


def event_title(event: dict) -> str:
    return str(event.get("title", "Partido")).removesuffix(" - Exact Score")


def score_numbers(score: str) -> tuple[int | None, int | None]:
    import re

    match = re.search(r"(\d+)\s*-\s*(\d+)", score)
    if not match:
        return None, None
    return int(match.group(1)), int(match.group(2))


def teams_from_event(event: dict) -> tuple[str, str]:
    title = event_title(event)
    if " vs. " in title:
        return tuple(title.split(" vs. ", 1))
    if " vs " in title:
        return tuple(title.split(" vs ", 1))
    return title, ""


def daily_payload(day: date) -> dict:
    matches = []
    for result in build_daily_results(day):
        event = result["event"]
        winner = result["most_probable"]
        home, away = teams_from_event(event)
        team_data = {
            str(team.get("name")): team for team in event.get("teams", [])
        }
        home_score, away_score = score_numbers(winner.score)
        alternatives = [
            market
            for market in result["ranking"]
            if is_specific_score(market) and market is not winner
        ][:2]
        matches.append(
            {
                "title": event_title(event),
                "home": home,
                "away": away,
                "home_logo": team_data.get(home, {}).get("logo"),
                "away_logo": team_data.get(away, {}).get("logo"),
                "home_score": home_score,
                "away_score": away_score,
                "probability": winner.probability_percent,
                "volume": winner.volume,
                "slug": event.get("slug"),
                "start_time": event.get("startTime"),
                "alternatives": [
                    {
                        **asdict(market),
                        "probability": market.probability_percent,
                    }
                    for market in alternatives
                ],
                "aggregate_leader": (
                    {
                        **asdict(result["aggregate_leader"]),
                        "probability": result[
                            "aggregate_leader"
                        ].probability_percent,
                    }
                    if result["aggregate_leader"]
                    else None
                ),
            }
        )
    return {
        "date": day.isoformat(),
        "updated_at": datetime.now().astimezone().isoformat(),
        "matches": matches,
    }


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self.serve_health()
            return
        if parsed.path == "/api/matches":
            self.serve_matches(parse_qs(parsed.query))
            return
        super().do_GET()

    def serve_health(self) -> None:
        body = b'{"status":"ok"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def serve_matches(self, query: dict[str, list[str]]) -> None:
        try:
            day = parse_day(query.get("date", [None])[0])
            payload = daily_payload(day)
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
        except (BotError, ValueError) as exc:
            body = json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8")
            self.send_response(400)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        print(f"[web] {format % args}")


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), Handler)
    local_host = "127.0.0.1" if host == "0.0.0.0" else host
    print(f"Web disponible en http://{local_host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
