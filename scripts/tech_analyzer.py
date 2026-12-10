#!/usr/bin/env python3
"""
VN Equity Technical Analyzer
----------------------------
Fetches verified historical OHLCV market data for Vietnamese equities (HOSE, HNX, UPCoM)
using `vnstock` (with automatic fallback to `yfinance` via `.VN` suffix), computes core
technical indicators (EMA20, EMA50, RSI14, MACD, Volume MA20), and exports:
  1. assets/{TICKER}_summary.json — Grounded `FACT` payload for the VN Equity Analyst Skill.
  2. assets/{TICKER}_chart.png    — Dark/navy-themed multi-panel technical chart.

Usage:
    python scripts/tech_analyzer.py --ticker FPT --days 180
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Tuple

import matplotlib

matplotlib.use("Agg")  # Headless backend for reliable CLI/CI rendering

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.gridspec import GridSpec
from matplotlib.patches import Rectangle


# ---------------------------------------------------------------------------
# Data Fetching (vnstock primary, yfinance fallback)
# ---------------------------------------------------------------------------


def _normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize raw OHLCV dataframe into sorted columns: date, open, high, low, close, volume."""
    if df is None or df.empty:
        raise ValueError("Received empty OHLCV dataframe.")

    data = df.copy()
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = [col[0] for col in data.columns]

    data.columns = [str(c).strip().lower() for c in data.columns]

    if "time" in data.columns and "date" not in data.columns:
        data = data.rename(columns={"time": "date"})
    elif "date" not in data.columns:
        data = data.reset_index()
        first_col = str(data.columns[0]).strip().lower()
        data = data.rename(columns={data.columns[0]: "date"})
        if first_col not in ("date", "time", "index", "datetime"):
            raise ValueError(f"Could not locate date column in columns: {list(data.columns)}")

    required = ["date", "open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in data.columns]
    if missing:
        raise ValueError(f"Missing required OHLCV columns: {missing}")

    data = data[required].copy()
    data["date"] = pd.to_datetime(data["date"], errors="coerce").dt.tz_localize(None)
    for col in ["open", "high", "low", "close", "volume"]:
        data[col] = pd.to_numeric(data[col], errors="coerce")

    data = (
        data.dropna(subset=["date", "open", "high", "low", "close"])
        .assign(volume=lambda d: d["volume"].fillna(0.0))
        .sort_values("date")
        .drop_duplicates(subset=["date"], keep="last")
        .reset_index(drop=True)
    )

    if len(data) < 30:
        raise ValueError(f"Insufficient historical rows ({len(data)}). Need at least 30 sessions.")
    return data


def _fetch_via_vnstock(ticker: str, start_date: str, end_date: str) -> Tuple[pd.DataFrame, str]:
    """Fetch daily OHLCV via vnstock (tries VCI then TCBS)."""
    from vnstock import Vnstock  # type: ignore

    errors = []
    for src in ("VCI", "TCBS"):
        try:
            stock = Vnstock().stock(symbol=ticker, source=src)
            raw = stock.quote.history(start=start_date, end=end_date, interval="1D")
            df = _normalize_ohlcv(raw)
            return df, f"vnstock:{src}"
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{src}: {exc}")
    raise RuntimeError("vnstock failed (" + "; ".join(errors) + ")")


def _fetch_via_yfinance(ticker: str, start_date: str, end_date: str) -> Tuple[pd.DataFrame, str]:
    """Fallback fetch via yfinance using the `.VN` exchange suffix."""
    import yfinance as yf  # type: ignore

    yf_symbol = ticker if ticker.endswith(".VN") else f"{ticker}.VN"
    raw = yf.download(
        yf_symbol,
        start=start_date,
        end=end_date,
        interval="1d",
        auto_adjust=False,
        progress=False,
    )
    df = _normalize_ohlcv(raw)
    return df, f"yfinance:{yf_symbol}"


def fetch_ohlcv(ticker: str, days: int, source: str = "auto") -> Tuple[pd.DataFrame, str]:
    """
    Fetch historical daily OHLCV with an extra warmup buffer so EMA50/MACD/RSI14
    are fully converged over the displayed `days` window.
    """
    end_dt = datetime.now()
    # Extra 150 calendar days (~100 trading sessions) for indicator warmup
    start_dt = end_dt - timedelta(days=days + 150)
    start_str = start_dt.strftime("%Y-%m-%d")
    end_str = end_dt.strftime("%Y-%m-%d")

    if source == "yfinance":
        return _fetch_via_yfinance(ticker, start_str, end_str)

    if source == "vnstock":
        return _fetch_via_vnstock(ticker, start_str, end_str)

    # Auto mode: vnstock first, then yfinance fallback
    try:
        return _fetch_via_vnstock(ticker, start_str, end_str)
    except Exception as vn_err:  # noqa: BLE001
        print(f"[WARN] vnstock unavailable ({vn_err}). Falling back to yfinance...", file=sys.stderr)
        try:
            return _fetch_via_yfinance(ticker, start_str, end_str)
        except Exception as yf_err:  # noqa: BLE001
            raise RuntimeError(
                f"Failed to fetch OHLCV for {ticker} from both vnstock and yfinance.\n"
                f"  - vnstock error: {vn_err}\n"
                f"  - yfinance error: {yf_err}"
            ) from yf_err


# ---------------------------------------------------------------------------
# Indicator Computation
# ---------------------------------------------------------------------------


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Compute EMA20, EMA50, RSI(14), MACD(12,26,9), and Volume MA20."""
    out = df.copy()

    out["ema20"] = out["close"].ewm(span=20, adjust=False).mean()
    out["ema50"] = out["close"].ewm(span=50, adjust=False).mean()

    # Wilder's RSI(14)
    delta = out["close"].diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    out["rsi14"] = 100.0 - (100.0 / (1.0 + rs))
    out["rsi14"] = out["rsi14"].fillna(100.0).where(avg_loss != 0.0, 100.0)
    out.loc[out.index[:13], "rsi14"] = np.nan

    # MACD (12, 26, 9)
    ema12 = out["close"].ewm(span=12, adjust=False).mean()
    ema26 = out["close"].ewm(span=26, adjust=False).mean()
    out["macd"] = ema12 - ema26
    out["macd_signal"] = out["macd"].ewm(span=9, adjust=False).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]

    # Volume MA20
    out["vol_ma20"] = out["volume"].rolling(window=20, min_periods=1).mean()
    out["vol_ratio"] = out["volume"] / out["vol_ma20"].replace(0.0, np.nan)

    return out


def _detect_price_unit(df: pd.DataFrame, data_source: str) -> str:
    """Infer whether price series is denominated in thousand VND or full VND."""
    median_close = float(df["close"].median())
    if data_source.startswith("vnstock") and median_close < 1000.0:
        return "thousand_VND"
    return "VND"


def _safe_round(value: float, digits: int = 2) -> float | None:
    if value is None or pd.isna(value) or np.isinf(value):
        return None
    return round(float(value), digits)


# ---------------------------------------------------------------------------
# Summary JSON Builder
# ---------------------------------------------------------------------------


def build_summary(
    ticker: str,
    window_df: pd.DataFrame,
    data_source: str,
    days: int,
    price_unit: str,
) -> dict:
    """Build a structured, grounded FACT JSON payload for the VN Equity Analyst Skill."""
    latest = window_df.iloc[-1]
    prev = window_df.iloc[-2] if len(window_df) >= 2 else latest

    close = float(latest["close"])
    prev_close = float(prev["close"])
    daily_change_pct = ((close - prev_close) / prev_close * 100.0) if prev_close else 0.0

    ema20 = float(latest["ema20"])
    ema50 = float(latest["ema50"])
    rsi14 = float(latest["rsi14"]) if pd.notna(latest["rsi14"]) else None
    macd = float(latest["macd"])
    macd_signal = float(latest["macd_signal"])
    macd_hist = float(latest["macd_hist"])
    vol_ma20 = float(latest["vol_ma20"])
    vol_ratio = float(latest["vol_ratio"]) if pd.notna(latest["vol_ratio"]) else None

    if close > ema20 > ema50:
        ema_alignment = "bullish_aligned (Close > EMA20 > EMA50)"
    elif close < ema20 < ema50:
        ema_alignment = "bearish_aligned (Close < EMA20 < EMA50)"
    else:
        ema_alignment = "mixed_or_transitional"

    if rsi14 is None:
        rsi_zone = "insufficient_data"
    elif rsi14 >= 70:
        rsi_zone = "overbought (>=70)"
    elif rsi14 <= 30:
        rsi_zone = "oversold (<=30)"
    elif rsi14 >= 50:
        rsi_zone = "bullish_momentum (50-70)"
    else:
        rsi_zone = "bearish_momentum (30-50)"

    macd_state = "bullish (MACD > Signal)" if macd > macd_signal else "bearish (MACD <= Signal)"

    return {
        "epistemic_tag": "FACT",
        "ticker": ticker,
        "data_source": data_source,
        "price_unit": price_unit,
        "as_of_date": latest["date"].strftime("%Y-%m-%d"),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window": {
            "requested_calendar_days": days,
            "start_date": window_df.iloc[0]["date"].strftime("%Y-%m-%d"),
            "end_date": latest["date"].strftime("%Y-%m-%d"),
            "trading_sessions": int(len(window_df)),
            "period_high": _safe_round(window_df["high"].max(), 2),
            "period_low": _safe_round(window_df["low"].min(), 2),
        },
        "latest_ohlcv": {
            "open": _safe_round(latest["open"], 2),
            "high": _safe_round(latest["high"], 2),
            "low": _safe_round(latest["low"], 2),
            "close": _safe_round(close, 2),
            "daily_change_pct": _safe_round(daily_change_pct, 2),
            "volume": int(round(float(latest["volume"]))),
        },
        "indicators": {
            "ema20": _safe_round(ema20, 2),
            "ema50": _safe_round(ema50, 2),
            "rsi14": _safe_round(rsi14, 2) if rsi14 is not None else None,
            "macd": _safe_round(macd, 4),
            "macd_signal": _safe_round(macd_signal, 4),
            "macd_hist": _safe_round(macd_hist, 4),
            "volume_ma20": int(round(vol_ma20)),
            "volume_ratio_vs_ma20": _safe_round(vol_ratio, 2) if vol_ratio is not None else None,
        },
        "technical_signals": {
            "price_vs_ema20_pct": _safe_round((close - ema20) / ema20 * 100.0, 2) if ema20 else None,
            "price_vs_ema50_pct": _safe_round((close - ema50) / ema50 * 100.0, 2) if ema50 else None,
            "ema_alignment": ema_alignment,
            "rsi_zone": rsi_zone,
            "macd_state": macd_state,
        },
    }


# ---------------------------------------------------------------------------
# Dark/Navy Chart Rendering
# ---------------------------------------------------------------------------


def render_chart(
    ticker: str,
    window_df: pd.DataFrame,
    summary: dict,
    output_path: Path,
) -> None:
    """Render a dark/navy-themed 3-panel technical chart (Price+EMAs, Volume+MA20, RSI14)."""
    bg_fig = "#0A1120"
    bg_ax = "#101B30"
    grid_color = "#1E2E4D"
    spine_color = "#263A5E"
    text_primary = "#E6EDF7"
    text_muted = "#8FA3C0"

    up_color = "#22C55E"
    down_color = "#EF4444"
    ema20_color = "#38BDF8"
    ema50_color = "#F59E0B"
    vol_ma_color = "#F59E0B"
    rsi_color = "#A78BFA"

    df = window_df.reset_index(drop=True)
    x = np.arange(len(df))

    fig = plt.figure(figsize=(14, 8.8), dpi=160, facecolor=bg_fig)
    gs = GridSpec(3, 1, height_ratios=[3.3, 1.15, 1.25], hspace=0.10, figure=fig)

    ax_price = fig.add_subplot(gs[0])
    ax_vol = fig.add_subplot(gs[1], sharex=ax_price)
    ax_rsi = fig.add_subplot(gs[2], sharex=ax_price)

    for ax in (ax_price, ax_vol, ax_rsi):
        ax.set_facecolor(bg_ax)
        ax.grid(True, linestyle="--", linewidth=0.6, color=grid_color, alpha=0.8)
        ax.set_axisbelow(True)
        for spine in ax.spines.values():
            spine.set_color(spine_color)
            spine.set_linewidth(0.8)
        ax.tick_params(colors=text_muted, labelsize=9)

    # --- Panel 1: Candlesticks + EMA20 + EMA50 ---
    candle_width = 0.62
    for idx, row in df.iterrows():
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        color = up_color if c >= o else down_color
        # Wick
        ax_price.plot([idx, idx], [l, h], color=color, linewidth=0.95, zorder=2)
        # Body
        body_low = min(o, c)
        body_height = max(abs(c - o), (df["high"].max() - df["low"].min()) * 0.0025)
        rect = Rectangle(
            (idx - candle_width / 2, body_low),
            candle_width,
            body_height,
            facecolor=color,
            edgecolor=color,
            linewidth=0.6,
            zorder=3,
        )
        ax_price.add_patch(rect)

    ax_price.plot(x, df["ema20"], color=ema20_color, linewidth=1.5, label="EMA 20", zorder=4)
    ax_price.plot(x, df["ema50"], color=ema50_color, linewidth=1.6, label="EMA 50", zorder=4)

    # Latest close horizontal reference & callout
    last_close = float(df.iloc[-1]["close"])
    ax_price.axhline(last_close, color="#64748B", linestyle=":", linewidth=0.9, alpha=0.75)
    ax_price.annotate(
        f" {last_close:,.2f}" if summary["price_unit"] == "thousand_VND" else f" {last_close:,.0f}",
        xy=(x[-1], last_close),
        xytext=(6, 0),
        textcoords="offset points",
        color=text_primary,
        fontsize=8.5,
        fontweight="bold",
        va="center",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#1E3A5F", edgecolor=ema20_color, lw=0.8),
    )

    unit_label = "Price (kVND)" if summary["price_unit"] == "thousand_VND" else "Price (VND)"
    ax_price.set_ylabel(unit_label, color=text_primary, fontsize=10, fontweight="bold")
    ax_price.legend(
        loc="upper left",
        frameon=True,
        facecolor="#0D172A",
        edgecolor=spine_color,
        labelcolor=text_primary,
        fontsize=9,
    )
    plt.setp(ax_price.get_xticklabels(), visible=False)

    # --- Panel 2: Volume + Volume MA20 ---
    vol_colors = [up_color if c >= o else down_color for o, c in zip(df["open"], df["close"])]
    vol_scale = 1e6 if df["volume"].max() >= 1e6 else 1e3
    vol_unit = "M" if vol_scale == 1e6 else "K"

    ax_vol.bar(x, df["volume"] / vol_scale, width=0.68, color=vol_colors, alpha=0.72, zorder=2)
    ax_vol.plot(
        x,
        df["vol_ma20"] / vol_scale,
        color=vol_ma_color,
        linewidth=1.4,
        label="Vol MA20",
        zorder=3,
    )
    ax_vol.set_ylabel(f"Volume ({vol_unit})", color=text_primary, fontsize=9.5, fontweight="bold")
    ax_vol.legend(
        loc="upper left",
        frameon=True,
        facecolor="#0D172A",
        edgecolor=spine_color,
        labelcolor=text_primary,
        fontsize=8.5,
    )
    plt.setp(ax_vol.get_xticklabels(), visible=False)

    # --- Panel 3: RSI(14) ---
    ax_rsi.plot(x, df["rsi14"], color=rsi_color, linewidth=1.5, label="RSI (14)", zorder=3)
    ax_rsi.axhline(70, color="#EF4444", linestyle="--", linewidth=0.9, alpha=0.75)
    ax_rsi.axhline(50, color="#64748B", linestyle=":", linewidth=0.8, alpha=0.6)
    ax_rsi.axhline(30, color="#22C55E", linestyle="--", linewidth=0.9, alpha=0.75)
    ax_rsi.fill_between(x, 70, df["rsi14"], where=(df["rsi14"] >= 70), color="#EF4444", alpha=0.16)
    ax_rsi.fill_between(x, 30, df["rsi14"], where=(df["rsi14"] <= 30), color="#22C55E", alpha=0.16)
    ax_rsi.set_ylim(10, 90)
    ax_rsi.set_yticks([30, 50, 70])
    ax_rsi.set_ylabel("RSI (14)", color=text_primary, fontsize=9.5, fontweight="bold")
    ax_rsi.legend(
        loc="upper left",
        frameon=True,
        facecolor="#0D172A",
        edgecolor=spine_color,
        labelcolor=text_primary,
        fontsize=8.5,
    )

    last_rsi = summary["indicators"]["rsi14"]
    if last_rsi is not None:
        ax_rsi.annotate(
            f" {last_rsi:.1f}",
            xy=(x[-1], last_rsi),
            xytext=(6, 0),
            textcoords="offset points",
            color=text_primary,
            fontsize=8.5,
            fontweight="bold",
            va="center",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="#241B4B", edgecolor=rsi_color, lw=0.8),
        )

    # --- X-Axis Date Formatting ---
    n_ticks = min(8, len(df))
    tick_positions = np.linspace(0, len(df) - 1, n_ticks, dtype=int)
    tick_labels = [df.loc[i, "date"].strftime("%Y-%m-%d") for i in tick_positions]
    ax_rsi.set_xticks(tick_positions)
    ax_rsi.set_xticklabels(tick_labels, rotation=0, ha="center", color=text_muted, fontsize=8.8)
    ax_rsi.set_xlim(-1.5, len(df) + 3.5)

    # --- Header & Metrics Banner ---
    ind = summary["indicators"]
    ohlcv = summary["latest_ohlcv"]
    chg = ohlcv["daily_change_pct"]
    chg_sign = "+" if chg >= 0 else ""
    price_fmt = f"{ohlcv['close']:,.2f} kVND" if summary["price_unit"] == "thousand_VND" else f"{ohlcv['close']:,.0f} VND"

    fig.suptitle(
        f"{ticker}  •  Technical Analysis ({summary['window']['trading_sessions']} Sessions)",
        x=0.06,
        y=0.965,
        ha="left",
        color=text_primary,
        fontsize=15,
        fontweight="bold",
    )

    subtitle = (
        f"Close: {price_fmt} ({chg_sign}{chg:.2f}%)   |   "
        f"EMA20: {ind['ema20']}   |   EMA50: {ind['ema50']}   |   "
        f"RSI14: {ind['rsi14']}   |   MACD: {ind['macd']} (Sig {ind['macd_signal']})   |   "
        f"Vol/MA20: {ind['volume_ratio_vs_ma20']}x"
    )
    fig.text(0.06, 0.928, subtitle, ha="left", color=text_muted, fontsize=9.2)

    footer = (
        f"Source: {summary['data_source']}  •  As of: {summary['as_of_date']}  •  "
        f"Tag: FACT  •  vn-equity-ai-analyst (Research & Educational Use Only)"
    )
    fig.text(0.06, 0.018, footer, ha="left", color="#64748B", fontsize=8.2)

    fig.subplots_adjust(left=0.065, right=0.945, top=0.90, bottom=0.065)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, facecolor=bg_fig, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch verified Vietnamese stock OHLCV data, compute indicators, and export FACT JSON + technical chart."
    )
    parser.add_argument("--ticker", required=True, help="Vietnamese stock ticker (e.g., FPT, BMP, DVP, SSI).")
    parser.add_argument("--days", type=int, default=180, help="Lookback window in calendar days (default: 180).")
    parser.add_argument("--output-dir", default="assets", help="Directory to save chart and summary JSON (default: assets).")
    parser.add_argument(
        "--source",
        choices=("auto", "vnstock", "yfinance"),
        default="auto",
        help="Market data provider (default: auto — vnstock with yfinance fallback).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    ticker = args.ticker.strip().upper().replace(".VN", "")
    days = max(30, args.days)
    output_dir = Path(args.output_dir)

    print(f"[INFO] Fetching OHLCV data for {ticker} (window={days}d, source={args.source})...")
    full_df, data_source = fetch_ohlcv(ticker=ticker, days=days, source=args.source)
    enriched_df = compute_indicators(full_df)

    cutoff_date = enriched_df["date"].max() - pd.Timedelta(days=days)
    window_df = enriched_df[enriched_df["date"] >= cutoff_date].copy()
    if len(window_df) < 20:
        window_df = enriched_df.tail(min(len(enriched_df), 60)).copy()

    price_unit = _detect_price_unit(window_df, data_source)
    summary = build_summary(
        ticker=ticker,
        window_df=window_df,
        data_source=data_source,
        days=days,
        price_unit=price_unit,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{ticker}_summary.json"
    chart_path = output_dir / f"{ticker}_chart.png"

    with json_path.open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)

    render_chart(ticker=ticker, window_df=window_df, summary=summary, output_path=chart_path)

    print(f"[OK] Saved verified FACT summary -> {json_path}")
    print(f"[OK] Saved technical chart       -> {chart_path}")
    print(
        f"[FACT] {ticker} | As of {summary['as_of_date']} | "
        f"Close={summary['latest_ohlcv']['close']} ({summary['price_unit']}) | "
        f"EMA20={summary['indicators']['ema20']} | EMA50={summary['indicators']['ema50']} | "
        f"RSI14={summary['indicators']['rsi14']} | Vol/MA20={summary['indicators']['volume_ratio_vs_ma20']}x"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
