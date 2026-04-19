#!/usr/bin/env python3
"""
Reads a JSON array of ticker objects from stdin, sorts by return_4w_pct descending,
and writes the top-10 array to stdout.  Keeps original pick_top10.py CLI contract.
"""

import json
import sys
from typing import Any, Dict, List

MIN_RETURN = -1.0  # no upper filter; decision_engine handles quality screening


def pick_top10(tickers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    valid = [t for t in tickers if isinstance(t.get("return_4w_pct"), (int, float))]
    valid.sort(key=lambda x: x["return_4w_pct"], reverse=True)
    return valid[:10]


def main() -> None:
    data = json.load(sys.stdin)
    print(json.dumps(pick_top10(data), indent=2))


if __name__ == "__main__":
    main()
