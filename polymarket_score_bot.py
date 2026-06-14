#!/usr/bin/env python3
"""Find the most probable exact score for a Polymarket sports event."""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen


GAMMA_API = "https://gamma-api.polymarket.com"
USER_AGENT = "polymarket-exact-score-bot/1.0"
WORLD_CUP_SERIES_ID = "11433"


class BotError(RuntimeError):
    pass


@dataclass(frozen=True)
class ScoreMarket:
    score: str
    yes_price: float
    volume: float
    best_bid: float | None
    best_ask: float | None
    last_trade_price: float | None

    @property
    def probability_percent(self) -> float:
        return self.yes_price * 100


def api_get(path: str, params: dict[str, str] | None = None) -> Any:
    query = ""
    if params:
        query = "?" + "&".join(
            f"{quote(str(key))}={quote(str(value))}" for key, value in params.items()
        )
    request = Request(
        f"{GAMMA_API}{path}{query}",
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as exc:
        raise BotError(f"Polymarket respondio HTTP {exc.code}.") from exc
    except URLError as exc:
        raise BotError(f"No se pudo conectar con Polymarket: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise BotError("Polymarket devolvio una respuesta invalida.") from exc


def extract_slug(value: str) -> str:
    value = value.strip()
    if not value:
        raise BotError("Debes indicar una URL o slug de Polymarket.")

    if "://" not in value:
        return value.strip("/")

    parsed = urlparse(value)
    parts = [part for part in parsed.path.split("/") if part]
    if "event" in parts:
        index = parts.index("event")
        if index + 1 < len(parts):
            return parts[index + 1]
    if "sports" in parts and parts:
        return parts[-1]

    slug = parse_qs(parsed.query).get("slug", [None])[0]
    if slug:
        return slug
    raise BotError("No pude extraer el slug desde esa URL.")


def first_event(slug: str) -> dict[str, Any]:
    events = api_get("/events", {"slug": slug})
    if not events:
        raise BotError(f"No encontre un evento con el slug '{slug}'.")
    return events[0]


def find_exact_score_event(source: str) -> dict[str, Any]:
    slug = extract_slug(source)
    event = first_event(slug)

    if is_exact_score_event(event):
        return event

    game_id = event.get("gameId")
    if game_id:
        related = api_get("/events", {"game_id": str(game_id), "limit": "100"})
        matches = [item for item in related if is_exact_score_event(item)]
        if matches:
            return matches[0]

    candidate_slug = f"{slug.removesuffix('-exact-score')}-exact-score"
    try:
        candidate = first_event(candidate_slug)
    except BotError:
        candidate = None
    if candidate and is_exact_score_event(candidate):
        return candidate

    raise BotError("Este partido no tiene un mercado de resultado exacto disponible.")


def find_exact_score_events_by_date(day: date) -> list[dict[str, Any]]:
    events = api_get(
        "/events",
        {
            "series_id": WORLD_CUP_SERIES_ID,
            "event_date": f"{day.isoformat()}T00:00:00Z",
            "active": "true",
            "closed": "false",
            "limit": "100",
        },
    )
    exact_score_events = [event for event in events if is_exact_score_event(event)]
    return sorted(
        exact_score_events,
        key=lambda event: (str(event.get("startTime", "")), str(event.get("title", ""))),
    )


def is_exact_score_event(event: dict[str, Any]) -> bool:
    title = str(event.get("title", "")).lower()
    slug = str(event.get("slug", "")).lower()
    return "exact score" in title or slug.endswith("-exact-score")


def parse_json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        parsed = json.loads(value)
        if isinstance(parsed, list):
            return parsed
    raise BotError("Formato inesperado en los resultados del mercado.")


def parse_score_markets(event: dict[str, Any]) -> list[ScoreMarket]:
    results: list[ScoreMarket] = []
    for market in event.get("markets", []):
        if market.get("closed") or not market.get("active", True):
            continue

        outcomes = parse_json_list(market.get("outcomes", '["Yes", "No"]'))
        prices = parse_json_list(market.get("outcomePrices", "[]"))
        try:
            yes_index = [str(item).lower() for item in outcomes].index("yes")
            midpoint_price = float(prices[yes_index])
        except (ValueError, IndexError, TypeError) as exc:
            raise BotError("No pude identificar el precio Yes de un marcador.") from exc

        best_ask = optional_float(market.get("bestAsk"))
        # Polymarket's Yes button shows the current buy price (best ask).
        # Fall back to the midpoint when the order book has no ask available.
        yes_price = best_ask if best_ask is not None else midpoint_price
        score = market.get("groupItemTitle") or market.get("question") or market["slug"]
        results.append(
            ScoreMarket(
                score=str(score),
                yes_price=yes_price,
                volume=float(market.get("volumeNum") or market.get("volume") or 0),
                best_bid=optional_float(market.get("bestBid")),
                best_ask=best_ask,
                last_trade_price=optional_float(market.get("lastTradePrice")),
            )
        )

    if not results:
        raise BotError("No encontre marcadores activos en el mercado.")
    return sorted(results, key=lambda item: (item.yes_price, item.volume), reverse=True)


def optional_float(value: Any) -> float | None:
    return None if value is None or value == "" else float(value)


def is_specific_score(market: ScoreMarket) -> bool:
    normalized = market.score.strip().lower()
    return not normalized.endswith("any other score")


def most_probable_specific_score(markets: list[ScoreMarket]) -> ScoreMarket:
    for market in markets:
        if is_specific_score(market):
            return market
    raise BotError("El mercado no contiene marcadores numericos.")


def format_volume(value: float) -> str:
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.1f}K"
    return f"${value:.0f}"


def print_report(event: dict[str, Any], markets: list[ScoreMarket], top: int) -> None:
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    winner = most_probable_specific_score(markets)
    print(f"\n{event.get('title', 'Resultado exacto')}")
    print(f"Actualizado: {now}")
    print(
        f"Mas probable: {winner.score} | "
        f"Yes {winner.probability_percent:.1f}% | "
        f"Volumen {format_volume(winner.volume)}"
    )
    print("\nRanking:")
    specific_markets = [market for market in markets if is_specific_score(market)]
    for index, market in enumerate(specific_markets[:top], start=1):
        print(
            f"{index:>2}. {market.score:<35} "
            f"Yes {market.probability_percent:>5.1f}%  "
            f"Vol. {format_volume(market.volume):>8}"
        )
    if markets[0] is not winner:
        aggregate = markets[0]
        print(
            f"\nNota: '{aggregate.score}' tiene Yes "
            f"{aggregate.probability_percent:.1f}%, pero no es un marcador concreto."
        )


def run_once(source: str, top: int, as_json: bool) -> None:
    event = find_exact_score_event(source)
    markets = parse_score_markets(event)
    if as_json:
        winner = most_probable_specific_score(markets)
        payload = {
            "event": event.get("title"),
            "slug": event.get("slug"),
            "updated_at": datetime.now().astimezone().isoformat(),
            "most_probable": asdict(winner),
            "ranking": [
                asdict(item)
                for item in markets
                if is_specific_score(item)
            ][:top],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print_report(event, markets, top)


def build_daily_results(day: date) -> list[dict[str, Any]]:
    events = find_exact_score_events_by_date(day)
    results = []
    for event in events:
        markets = parse_score_markets(event)
        results.append(
            {
                "event": event,
                "most_probable": most_probable_specific_score(markets),
                "ranking": markets,
                "aggregate_leader": (
                    markets[0] if not is_specific_score(markets[0]) else None
                ),
            }
        )
    return results


def print_daily_report(day: date, results: list[dict[str, Any]], top: int) -> None:
    print(f"\nResultados mas probables del {day.isoformat()}")
    print(f"Actualizado: {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}")
    if not results:
        print("No hay partidos con mercado de resultado exacto para esta fecha.")
        return

    for index, result in enumerate(results, start=1):
        event = result["event"]
        winner = result["most_probable"]
        title = str(event.get("title", "Partido")).replace(" - Exact Score", "")
        print(
            f"{index:>2}. {title}: {winner.score} | "
            f"Yes {winner.probability_percent:.1f}% | "
            f"Vol. {format_volume(winner.volume)}"
        )
        if top > 1:
            alternatives = [
                market
                for market in result["ranking"]
                if is_specific_score(market) and market is not winner
            ][: top - 1]
            for market in alternatives:
                print(f"    - {market.score}: Yes {market.probability_percent:.1f}%")
        aggregate = result["aggregate_leader"]
        if aggregate:
            print(
                f"    Nota: {aggregate.score} lidera con "
                f"{aggregate.probability_percent:.1f}%."
            )


def run_daily(day: date, top: int, as_json: bool) -> None:
    results = build_daily_results(day)
    if as_json:
        payload = {
            "date": day.isoformat(),
            "updated_at": datetime.now().astimezone().isoformat(),
            "matches": [
                {
                    "event": result["event"].get("title"),
                    "slug": result["event"].get("slug"),
                    "most_probable": asdict(result["most_probable"]),
                    "ranking": [
                        asdict(item)
                        for item in result["ranking"]
                        if is_specific_score(item)
                    ][:top],
                    "aggregate_leader": (
                        asdict(result["aggregate_leader"])
                        if result["aggregate_leader"]
                        else None
                    ),
                }
                for result in results
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print_daily_report(day, results, top)


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Usa el formato AAAA-MM-DD.") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Muestra el resultado exacto mas probable segun el precio Yes."
    )
    parser.add_argument("event", nargs="?", help="URL o slug del partido en Polymarket")
    date_group = parser.add_mutually_exclusive_group()
    date_group.add_argument(
        "--today",
        action="store_true",
        help="Muestra todos los partidos de hoy",
    )
    date_group.add_argument(
        "--date",
        type=parse_date,
        metavar="AAAA-MM-DD",
        help="Muestra todos los partidos de una fecha",
    )
    parser.add_argument("--top", type=int, default=5, help="Cantidad de resultados a mostrar")
    parser.add_argument(
        "--watch",
        type=int,
        metavar="SEGUNDOS",
        help="Actualiza continuamente usando este intervalo",
    )
    parser.add_argument("--json", action="store_true", help="Entrega la salida como JSON")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if not args.event and not args.today and args.date is None:
        print("Error: indica un partido, --today o --date.", file=sys.stderr)
        return 2
    if args.event and (args.today or args.date is not None):
        print("Error: usa un partido o un modo por fecha, no ambos.", file=sys.stderr)
        return 2
    if args.top < 1:
        print("Error: --top debe ser mayor que cero.", file=sys.stderr)
        return 2
    if args.watch is not None and args.watch < 5:
        print("Error: --watch debe ser de al menos 5 segundos.", file=sys.stderr)
        return 2

    try:
        while True:
            if args.today or args.date is not None:
                selected_date = args.date or datetime.now().astimezone().date()
                run_daily(selected_date, args.top, args.json)
            else:
                run_once(args.event, args.top, args.json)
            if args.watch is None:
                break
            time.sleep(args.watch)
    except KeyboardInterrupt:
        return 0
    except BotError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
