#!/usr/bin/env python3
"""Python "oracle" for parity testing against the Go port.

It runs the installed holidays-py package (the version pinned in
python/requirements.txt, installed into python/.venv by `make python-env`)
behind the same line-delimited JSON contract as ruby/oracle.rb, so the Go
harness drives both oracles identically. See the RUN CONTRACT in
ruby/oracle.rb for the full request and response shapes. In short:

  - one JSON request per stdin line, one JSON response per stdout line, in
    order, flushed after each line; blank lines are ignored
  - a response is {"ok": true, "id", "func", "result"} or
    {"ok": false, "id", "func", "error": "<class>: <message>"}, and one bad
    request never stops the process
  - holiday lists are [{"date": "YYYY-MM-DD", "name": ...}], sorted by date
    then name

Unlike the Ruby oracle, nothing is loaded from definitions/ at startup.
holidays-py compiles its definitions in, exactly like go-holidays does, so the
data under test is whatever the pinned release ships. Keeping it the same
definitions version as go-holidays is a pinning rule (see README.md), not
something this oracle can enforce.

available_regions is holidays_py.available_regions(), derived the same way as
Go's AvailableRegions(): the union of the regions on every loaded rule.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from typing import Any

import holidays_py


def parse_date(value: str) -> dt.date:
    return dt.datetime.strptime(value, "%Y-%m-%d").date()


def regions_arg(req: dict[str, Any]) -> list[str]:
    raw = req.get("regions")
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    return [r for r in raw if r is not None]


def flags(req: dict[str, Any]) -> dict[str, bool]:
    return {"informal": bool(req.get("informal")), "observed": bool(req.get("observed"))}


def normalize(hs: list[holidays_py.Holiday]) -> list[dict[str, str]]:
    pairs = [{"date": h.date.isoformat(), "name": h.name} for h in hs]
    pairs.sort(key=lambda p: (p["date"], p["name"]))
    return pairs


def error_text(err: BaseException) -> str:
    return f"{type(err).__name__}: {err}"


def year_holidays_range(req: dict[str, Any]) -> list[dict[str, Any]]:
    """One cell per (year, flag combo), each computed as its own year_holidays call.

    A cell whose lookup raises gets ok=false and its error, without failing
    the rest of the batch.
    """
    region = req["region"]
    combos = req.get("flag_combos") or [{"informal": False, "observed": False}]
    out = []
    for combo in combos:
        informal, observed = bool(combo.get("informal")), bool(combo.get("observed"))
        for year in range(int(req["from_year"]), int(req["to_year"]) + 1):
            cell: dict[str, Any] = {"year": year, "informal": informal, "observed": observed}
            try:
                hs = holidays_py.year_holidays_from(
                    dt.date(year, 1, 1), region, informal=informal, observed=observed
                )
                cell.update(ok=True, error=None, holidays=normalize(hs))
            except Exception as err:  # noqa: BLE001  (reported per cell, like the Ruby oracle)
                cell.update(ok=False, error=error_text(err), holidays=[])
            out.append(cell)
    return out


def dispatch(req: dict[str, Any]) -> Any:
    func = req["func"]
    if func == "on":
        return normalize(holidays_py.on(parse_date(req["date"]), regions_arg(req), **flags(req)))
    if func == "between":
        start, end = parse_date(req["start"]), parse_date(req["end"])
        return normalize(holidays_py.between(start, end, regions_arg(req), **flags(req)))
    if func == "cache_between":
        start, end = parse_date(req["start"]), parse_date(req["end"])
        holidays_py.cache_between(start, end, regions_arg(req), **flags(req))
        return normalize(holidays_py.between(start, end, regions_arg(req), **flags(req)))
    if func == "next_holidays":
        start = parse_date(req["from"]) if req.get("from") else dt.date.today()
        hs = holidays_py.next_holidays(start, int(req["count"]), regions_arg(req), **flags(req))
        return normalize(hs)
    if func == "year_holidays":
        start = parse_date(req["from"]) if req.get("from") else dt.date.today()
        return normalize(holidays_py.year_holidays_from(start, regions_arg(req), **flags(req)))
    if func == "year_holidays_range":
        return year_holidays_range(req)
    if func == "any_holidays_during_work_week?":
        date = parse_date(req["date"])
        return holidays_py.any_holidays_during_work_week(date, regions_arg(req), **flags(req))
    if func == "available_regions":
        return holidays_py.available_regions()
    if func == "load_custom":
        files = req["files"] if isinstance(req["files"], list) else [req["files"]]
        holidays_py.load_custom(*files)
        return {"loaded": len(files)}
    raise ValueError(f"unknown func: {func!r}")


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req: Any = None
        try:
            req = json.loads(line)
            resp = {"ok": True, "id": req.get("id"), "func": req.get("func"),
                    "result": dispatch(req)}
        except Exception as err:  # noqa: BLE001  (one bad request never stops the oracle)
            is_obj = isinstance(req, dict)
            resp = {"ok": False, "id": req.get("id") if is_obj else None,
                    "func": req.get("func") if is_obj else None, "error": error_text(err)}
        sys.stdout.write(json.dumps(resp, ensure_ascii=False, separators=(",", ":")) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
