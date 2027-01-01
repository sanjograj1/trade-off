"""Command line: `trade-off demo`, or `trade-off live` to write your own requests with Claude."""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from .api import create_app
from .plan import Plan
from .requests import MODEL, ClaudeReader, SavedReader
from .service import TradeOff

WEB = Path(__file__).resolve().parents[2] / "web" / "dist"


def main() -> None:
    parser = argparse.ArgumentParser(prog="trade-off")
    parser.add_argument("mode", choices=["demo", "live"], help="demo plays saved replies, live calls Claude")
    parser.add_argument("--port", type=int, default=8420)
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    saved = SavedReader()
    service = TradeOff(Plan.load(), saved if args.mode == "demo" else ClaudeReader(model=args.model))
    uvicorn.run(create_app(service, saved.samples, live=args.mode == "live", web=WEB), host="127.0.0.1", port=args.port,
                log_level="warning")
