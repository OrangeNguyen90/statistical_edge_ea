"""Read-only inspection of the active MT5 terminal and recent closed bars."""

from datetime import datetime, timezone

import MetaTrader5 as mt5


def main() -> int:
    if not mt5.initialize("C:/Program Files/MetaTrader 5/terminal64.exe", timeout=10000):
        print("MT5 initialization failed:", mt5.last_error())
        return 1
    try:
        terminal = mt5.terminal_info()
        account = mt5.account_info()
        print("connected:", terminal.connected if terminal else None)
        print("maxbars:", terminal.maxbars if terminal else None)
        print("server:", account.server if account else None)
        for symbol in ("EURUSD", "XAUUSD"):
            info = mt5.symbol_info(symbol)
            rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M5, 1, 3)
            last = (datetime.fromtimestamp(int(rates[-1]["time"]), timezone.utc).isoformat()
                    if rates is not None and len(rates) else None)
            print(symbol, "point:", info.point if info else None,
                  "digits:", info.digits if info else None,
                  "closed_bars:", len(rates) if rates is not None else None,
                  "last_open_utc:", last)
        for first, last in (("2026-10-01", "2026-11-01"),
                            ("2026-01-01", "2026-02-01"),
                            ("2025-11-01", "2025-12-01"),
                            ("2025-08-01", "2025-09-01"),
                            ("2025-01-01", "2025-02-01"),
                            ("2023-01-01", "2026-11-01")):
            result = mt5.copy_rates_range("EURUSD", mt5.TIMEFRAME_M5,
                                          datetime.fromisoformat(first).replace(tzinfo=timezone.utc),
                                          datetime.fromisoformat(last).replace(tzinfo=timezone.utc))
            print("range", first, last, "rows:", len(result) if result is not None else None,
                  "first:", datetime.fromtimestamp(int(result[0]["time"]), timezone.utc).isoformat()
                  if result is not None and len(result) else None,
                  "last:", datetime.fromtimestamp(int(result[-1]["time"]), timezone.utc).isoformat()
                  if result is not None and len(result) else None,
                  "error:", mt5.last_error())
        many = mt5.copy_rates_from_pos("EURUSD", mt5.TIMEFRAME_M5, 1, 99998)
        print("position fetch:", len(many) if many is not None else None,
              "first:", datetime.fromtimestamp(int(many[0]["time"]), timezone.utc).isoformat()
              if many is not None and len(many) else None)
        return 0
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
