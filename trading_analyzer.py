"""
Trading Data Analyzer - Project 3
Notion DB에서 거래 데이터를 읽어 분석하고, 주간 리포트를 Notion 페이지로 자동 생성
"""

from notion_client import Client
from dotenv import load_dotenv
import os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
from datetime import datetime, timedelta
import base64
import io
import tempfile
import requests
import schedule
import time

load_dotenv()

notion = Client(auth=os.getenv("NOTION_TOKEN"))
TRADES_DB_ID = os.getenv("NOTION_TRADES_DB_ID")
SUMMARY_DB_ID = os.getenv("NOTION_SUMMARY_DB_ID")
REPORT_PAGE_ID = os.getenv("NOTION_REPORT_PAGE_ID")  # 리포트를 생성할 부모 페이지 ID
IMGBB_API_KEY = os.getenv("IMGBB_API_KEY")  # 차트 이미지 업로드용 (선택사항)

# ─────────────────────────────────────────────
# 1. 데이터 수집
# ─────────────────────────────────────────────

def fetch_all_trades():
    """TRADES_DB에서 모든 거래 데이터 가져오기"""
    results = []
    has_more = True
    next_cursor = None

    while has_more:
        kwargs = {"database_id": TRADES_DB_ID, "page_size": 100}
        if next_cursor:
            kwargs["start_cursor"] = next_cursor

        response = notion.databases.query(**kwargs)
        results.extend(response["results"])
        has_more = response.get("has_more", False)
        next_cursor = response.get("next_cursor")

    trades = []
    for page in results:
        props = page["properties"]
        try:
            trade = {
                "symbol":        _get_title(props, "종목"),
                "trade_time":    _get_date(props, "거래 시간"),
                "side":          _get_select(props, "방향"),
                "leverage":      _get_number(props, "레버리지"),
                "entry_ratio":   _get_number(props, "진입 비율"),
                "wallet_balance":_get_number(props, "진입 시 총 자산"),
                "entry_price":   _get_number(props, "진입가"),
                "exit_price":    _get_number(props, "청산가"),
                "qty":           _get_number(props, "수량"),
                "pnl":           _get_number(props, "PnL (USDT)"),
                "win_loss":      _get_select(props, "승패"),
            }
            trades.append(trade)
        except Exception as e:
            print(f"[WARN] 거래 파싱 오류: {e}")
            continue

    df = pd.DataFrame(trades)
    if not df.empty:
        df["trade_time"] = pd.to_datetime(df["trade_time"])
        df = df.sort_values("trade_time").reset_index(drop=True)
    return df


def fetch_all_summaries():
    """SUMMARY_DB에서 모든 일간 요약 데이터 가져오기"""
    results = []
    has_more = True
    next_cursor = None

    while has_more:
        kwargs = {
            "database_id": SUMMARY_DB_ID,
            "page_size": 100,
            "sorts": [{"property": "날짜", "direction": "ascending"}]
        }
        if next_cursor:
            kwargs["start_cursor"] = next_cursor

        response = notion.databases.query(**kwargs)
        results.extend(response["results"])
        has_more = response.get("has_more", False)
        next_cursor = response.get("next_cursor")

    summaries = []
    for page in results:
        props = page["properties"]
        try:
            summary = {
                "date":         _get_title(props, "날짜"),
                "total_trades": _get_number(props, "총 거래 횟수"),
                "win_rate":     _get_number(props, "승률"),
                "daily_pnl":    _get_number(props, "일 손익 (USDT)"),
                "total_pnl":    _get_number(props, "누적 손익 (USDT)"),
                "max_profit":   _get_number(props, "최대 수익 거래"),
                "max_loss":     _get_number(props, "최대 손실 거래"),
            }
            summaries.append(summary)
        except Exception as e:
            print(f"[WARN] 요약 파싱 오류: {e}")
            continue

    df = pd.DataFrame(summaries)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)
    return df


# ─────────────────────────────────────────────
# 2. Notion 프로퍼티 파싱 헬퍼
# ─────────────────────────────────────────────

def _get_title(props, key):
    try:
        return props[key]["title"][0]["text"]["content"]
    except:
        return ""

def _get_date(props, key):
    try:
        return props[key]["date"]["start"]
    except:
        return None

def _get_select(props, key):
    try:
        return props[key]["select"]["name"]
    except:
        return ""

def _get_number(props, key):
    try:
        return props[key]["number"] or 0
    except:
        return 0


# ─────────────────────────────────────────────
# 3. 분석 엔진
# ─────────────────────────────────────────────

def analyze(df_trades, df_summary):
    """핵심 지표 계산"""
    result = {}

    if df_trades.empty:
        return result

    # ── 기본 통계 ──
    result["total_trades"]    = len(df_trades)
    result["win_count"]       = len(df_trades[df_trades["pnl"] > 0])
    result["loss_count"]      = len(df_trades[df_trades["pnl"] <= 0])
    result["win_rate"]        = round(result["win_count"] / result["total_trades"] * 100, 2)
    result["total_pnl"]       = round(df_trades["pnl"].sum(), 4)
    result["avg_pnl"]         = round(df_trades["pnl"].mean(), 4)
    result["max_profit"]      = round(df_trades["pnl"].max(), 4)
    result["max_loss"]        = round(df_trades["pnl"].min(), 4)

    # ── Profit Factor ──
    gross_profit = df_trades[df_trades["pnl"] > 0]["pnl"].sum()
    gross_loss   = abs(df_trades[df_trades["pnl"] < 0]["pnl"].sum())
    result["profit_factor"]   = round(gross_profit / gross_loss, 3) if gross_loss > 0 else float("inf")

    # ── MDD (Maximum Drawdown) ──
    cumulative = df_trades["pnl"].cumsum()
    rolling_max = cumulative.cummax()
    drawdown = cumulative - rolling_max
    result["mdd"]             = round(drawdown.min(), 4)

    # ── 샤프 비율 (일간 수익 기준) ──
    if not df_summary.empty and len(df_summary) > 1:
        daily_returns = df_summary["daily_pnl"]
        sharpe = daily_returns.mean() / daily_returns.std() * np.sqrt(52) if daily_returns.std() > 0 else 0
        result["sharpe_ratio"] = round(sharpe, 3)
    else:
        result["sharpe_ratio"] = 0

    # ── 종목별 성과 ──
    symbol_stats = df_trades.groupby("symbol").agg(
        trades=("pnl", "count"),
        total_pnl=("pnl", "sum"),
        win_rate=("pnl", lambda x: round((x > 0).mean() * 100, 1))
    ).sort_values("total_pnl", ascending=False)
    result["symbol_stats"]    = symbol_stats

    # ── 방향별 성과 ──
    side_stats = df_trades.groupby("side").agg(
        trades=("pnl", "count"),
        total_pnl=("pnl", "sum"),
        win_rate=("pnl", lambda x: round((x > 0).mean() * 100, 1))
    )
    result["side_stats"]      = side_stats

    # ── 레버리지별 평균 PnL ──
    lev_stats = df_trades.groupby("leverage")["pnl"].mean().round(4)
    result["leverage_stats"]  = lev_stats

    # ── 최근 7일 거래 ──
    from datetime import timezone
    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)
    df_week = df_trades[df_trades["trade_time"] >= week_ago]
    result["week_trades"]     = len(df_week)
    result["week_pnl"]        = round(df_week["pnl"].sum(), 4)
    result["week_win_rate"]   = round((df_week["pnl"] > 0).mean() * 100, 2) if not df_week.empty else 0

    return result


# ─────────────────────────────────────────────
# 4. 차트 생성
# ─────────────────────────────────────────────

def create_charts(df_trades, df_summary):
    """분석 차트 생성 → base64 또는 파일 경로 반환"""
    charts = {}
    plt.rcParams["figure.facecolor"] = "#1e1e2e"
    plt.rcParams["axes.facecolor"]   = "#1e1e2e"
    plt.rcParams["axes.edgecolor"]   = "#444466"
    plt.rcParams["text.color"]       = "#cdd6f4"
    plt.rcParams["axes.labelcolor"]  = "#cdd6f4"
    plt.rcParams["xtick.color"]      = "#cdd6f4"
    plt.rcParams["ytick.color"]      = "#cdd6f4"
    plt.rcParams["grid.color"]       = "#313244"
    plt.rcParams["font.family"]      = "DejaVu Sans"

    # ── 1. 누적 손익 곡선 ──
    if not df_trades.empty:
        fig, ax = plt.subplots(figsize=(10, 4))
        cumulative = df_trades["pnl"].cumsum()
        ax.plot(cumulative.values, color="#89b4fa", linewidth=2)
        ax.fill_between(range(len(cumulative)), cumulative.values, alpha=0.2, color="#89b4fa")
        ax.axhline(0, color="#f38ba8", linestyle="--", linewidth=0.8)
        ax.set_title("Cumulative PnL (USDT)", fontsize=13, pad=12)
        ax.set_xlabel("Trade #")
        ax.set_ylabel("PnL (USDT)")
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        charts["cumulative_pnl"] = _fig_to_path(fig, "cumulative_pnl")
        plt.close(fig)

    # ── 2. 일별 손익 바 차트 ──
    if not df_summary.empty:
        fig, ax = plt.subplots(figsize=(10, 4))
        colors = ["#a6e3a1" if v >= 0 else "#f38ba8" for v in df_summary["daily_pnl"]]
        ax.bar(range(len(df_summary)), df_summary["daily_pnl"], color=colors, width=0.7)
        ax.axhline(0, color="#cdd6f4", linewidth=0.5)
        ax.set_title("Daily PnL (USDT)", fontsize=13, pad=12)
        ax.set_xlabel("Day")
        ax.set_ylabel("PnL (USDT)")
        ax.grid(True, alpha=0.3, axis="y")

        # x축 날짜 레이블 (10개 간격으로)
        step = max(1, len(df_summary) // 10)
        ax.set_xticks(range(0, len(df_summary), step))
        ax.set_xticklabels(
            [str(df_summary["date"].iloc[i])[:10] for i in range(0, len(df_summary), step)],
            rotation=30, ha="right", fontsize=8
        )
        plt.tight_layout()
        charts["daily_pnl"] = _fig_to_path(fig, "daily_pnl")
        plt.close(fig)

    # ── 3. 종목별 총 PnL ──
    if not df_trades.empty:
        symbol_pnl = df_trades.groupby("symbol")["pnl"].sum().sort_values()
        if len(symbol_pnl) > 0:
            fig, ax = plt.subplots(figsize=(8, max(3, len(symbol_pnl) * 0.5)))
            colors = ["#a6e3a1" if v >= 0 else "#f38ba8" for v in symbol_pnl.values]
            ax.barh(symbol_pnl.index, symbol_pnl.values, color=colors)
            ax.axvline(0, color="#cdd6f4", linewidth=0.5)
            ax.set_title("PnL by Symbol (USDT)", fontsize=13, pad=12)
            ax.set_xlabel("Total PnL (USDT)")
            ax.grid(True, alpha=0.3, axis="x")
            plt.tight_layout()
            charts["symbol_pnl"] = _fig_to_path(fig, "symbol_pnl")
            plt.close(fig)

    # ── 4. 승/패 비율 도넛 ──
    if not df_trades.empty:
        wins   = (df_trades["pnl"] > 0).sum()
        losses = (df_trades["pnl"] <= 0).sum()
        fig, ax = plt.subplots(figsize=(5, 5))
        wedges, texts, autotexts = ax.pie(
            [wins, losses],
            labels=["Win", "Loss"],
            colors=["#a6e3a1", "#f38ba8"],
            autopct="%1.1f%%",
            startangle=90,
            wedgeprops={"width": 0.5}
        )
        for t in autotexts:
            t.set_color("#1e1e2e")
            t.set_fontsize(12)
        ax.set_title("Win / Loss Ratio", fontsize=13, pad=12)
        plt.tight_layout()
        charts["win_loss_ratio"] = _fig_to_path(fig, "win_loss_ratio")
        plt.close(fig)

    return charts


def _fig_to_path(fig, name):
    """차트 fig를 임시 파일로 저장하고 경로 반환"""
    path = f"/tmp/chart_{name}.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    return path


# ─────────────────────────────────────────────
# 5. 이미지 업로드 (imgbb 무료 API 사용)
# ─────────────────────────────────────────────

def upload_image_to_imgbb(img_path):
    """이미지를 imgbb에 업로드하고 URL 반환"""
    if not IMGBB_API_KEY:
        print("[WARN] IMGBB_API_KEY 없음. 차트 이미지 업로드 생략.")
        return None
    try:
        with open(img_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("utf-8")
        response = requests.post(
            "https://api.imgbb.com/1/upload",
            data={"key": IMGBB_API_KEY, "image": encoded}
        )
        return response.json()["data"]["url"]
    except Exception as e:
        print(f"[WARN] 이미지 업로드 실패: {e}")
        return None


# ─────────────────────────────────────────────
# 6. Notion 리포트 페이지 생성
# ─────────────────────────────────────────────

def create_notion_report(stats, charts, df_trades, df_summary):
    """Notion에 주간 분석 리포트 페이지 생성"""
    now = datetime.now()
    report_title = f"📊 주간 분석 리포트 — {now.strftime('%Y-%m-%d')}"

    # ── 차트 이미지 업로드 ──
    chart_urls = {}
    for key, path in charts.items():
        url = upload_image_to_imgbb(path)
        if url:
            chart_urls[key] = url

    # ── 블록 구성 ──
    blocks = []

    # 헤더
    blocks.append(_heading2("📈 전체 성과 요약"))
    blocks.append(_divider())

    # 핵심 지표 콜아웃
    summary_lines = [
        f"총 거래 횟수: {stats.get('total_trades', 0)}회",
        f"승률: {stats.get('win_rate', 0)}%  (승 {stats.get('win_count',0)} / 패 {stats.get('loss_count',0)})",
        f"총 손익: {stats.get('total_pnl', 0):+.4f} USDT",
        f"평균 손익: {stats.get('avg_pnl', 0):+.4f} USDT",
        f"최대 수익 거래: {stats.get('max_profit', 0):+.4f} USDT",
        f"최대 손실 거래: {stats.get('max_loss', 0):+.4f} USDT",
        f"Profit Factor: {stats.get('profit_factor', 0)}",
        f"MDD: {stats.get('mdd', 0):.4f} USDT",
        f"샤프 비율 (연간화): {stats.get('sharpe_ratio', 0)}",
    ]
    blocks.append(_callout("\n".join(summary_lines), "📋"))

    # 최근 7일
    blocks.append(_heading2("🗓 최근 7일 성과"))
    week_lines = [
        f"거래 횟수: {stats.get('week_trades', 0)}회",
        f"수익/손실: {stats.get('week_pnl', 0):+.4f} USDT",
        f"승률: {stats.get('week_win_rate', 0)}%",
    ]
    blocks.append(_callout("\n".join(week_lines), "📅"))

    # 누적 PnL 차트
    if "cumulative_pnl" in chart_urls:
        blocks.append(_heading2("📉 누적 손익 곡선"))
        blocks.append(_image_block(chart_urls["cumulative_pnl"]))

    # 일별 PnL 차트
    if "daily_pnl" in chart_urls:
        blocks.append(_heading2("📆 일별 손익"))
        blocks.append(_image_block(chart_urls["daily_pnl"]))

    # 종목별 성과
    blocks.append(_heading2("🏷 종목별 성과"))
    if not df_trades.empty:
        symbol_stats = df_trades.groupby("symbol").agg(
            trades=("pnl", "count"),
            total_pnl=("pnl", "sum"),
            win_rate=("pnl", lambda x: round((x > 0).mean() * 100, 1))
        ).sort_values("total_pnl", ascending=False)

        rows = []
        for sym, row in symbol_stats.iterrows():
            emoji = "🟢" if row["total_pnl"] >= 0 else "🔴"
            rows.append(f"{emoji} {sym}: {row['total_pnl']:+.4f} USDT | {row['trades']}회 | 승률 {row['win_rate']}%")
        blocks.append(_bulleted_list(rows))

    if "symbol_pnl" in chart_urls:
        blocks.append(_image_block(chart_urls["symbol_pnl"]))

    # 방향별 성과
    blocks.append(_heading2("↔️ 매수 / 매도 성과"))
    if not df_trades.empty:
        side_stats = df_trades.groupby("side").agg(
            trades=("pnl", "count"),
            total_pnl=("pnl", "sum"),
            win_rate=("pnl", lambda x: round((x > 0).mean() * 100, 1))
        )
        rows = []
        for side, row in side_stats.iterrows():
            emoji = "📈" if side in ["Long", "BUY", "long", "buy"] else "📉"
            rows.append(f"{emoji} {side}: {row['total_pnl']:+.4f} USDT | {row['trades']}회 | 승률 {row['win_rate']}%")
        blocks.append(_bulleted_list(rows))

    # 승패 도넛
    if "win_loss_ratio" in chart_urls:
        blocks.append(_heading2("🎯 승패 비율"))
        blocks.append(_image_block(chart_urls["win_loss_ratio"]))

    # 전략 개선 제안
    blocks.append(_heading2("💡 전략 개선 포인트"))
    suggestions = _generate_suggestions(stats, df_trades)
    blocks.append(_bulleted_list(suggestions))

    # 생성 시각
    blocks.append(_divider())
    blocks.append(_paragraph(f"🤖 자동 생성: {now.strftime('%Y-%m-%d %H:%M:%S')}"))

    # ── Notion 페이지 생성 ──
    parent = {"page_id": REPORT_PAGE_ID} if REPORT_PAGE_ID else {"type": "workspace", "workspace": True}

    page = notion.pages.create(
        parent=parent,
        properties={
            "title": [{"text": {"content": report_title}}]
        },
        children=blocks[:100]  # Notion API 최대 100 블록
    )

    # 100개 초과 블록 추가
    if len(blocks) > 100:
        notion.blocks.children.append(
            block_id=page["id"],
            children=blocks[100:]
        )

    print(f"✅ 리포트 생성 완료: {page['url']}")
    return page["url"]


# ─────────────────────────────────────────────
# 7. 전략 개선 제안 자동 생성
# ─────────────────────────────────────────────

def _generate_suggestions(stats, df_trades):
    suggestions = []

    win_rate = stats.get("win_rate", 0)
    profit_factor = stats.get("profit_factor", 0)
    mdd = stats.get("mdd", 0)
    sharpe = stats.get("sharpe_ratio", 0)

    if win_rate < 50:
        suggestions.append(f"승률이 {win_rate}%로 낮습니다. 진입 조건을 강화하거나 필터를 추가하는 것을 고려하세요.")
    elif win_rate > 65:
        suggestions.append(f"승률이 {win_rate}%로 양호합니다. 현재 진입 전략을 유지하세요.")

    if profit_factor < 1.5:
        suggestions.append(f"Profit Factor가 {profit_factor}로 낮습니다. 손절 기준을 조정하거나 수익 목표를 높이세요.")
    elif profit_factor >= 2:
        suggestions.append(f"Profit Factor {profit_factor}로 우수합니다. 포지션 크기를 점진적으로 늘리는 것을 고려하세요.")

    if mdd < -100:
        suggestions.append(f"MDD가 {mdd:.2f} USDT입니다. 리스크 관리(손절 강화, 진입 비율 축소)가 필요합니다.")

    if sharpe < 1:
        suggestions.append(f"샤프 비율이 {sharpe}로 낮습니다. 변동성 대비 수익률 개선이 필요합니다.")

    # 종목별 분석
    if not df_trades.empty:
        worst_symbol = df_trades.groupby("symbol")["pnl"].sum().idxmin()
        worst_pnl = df_trades.groupby("symbol")["pnl"].sum().min()
        if worst_pnl < 0:
            suggestions.append(f"'{worst_symbol}' 종목에서 {worst_pnl:.4f} USDT 손실 중입니다. 해당 종목 전략을 재검토하세요.")

        best_symbol = df_trades.groupby("symbol")["pnl"].sum().idxmax()
        best_pnl = df_trades.groupby("symbol")["pnl"].sum().max()
        if best_pnl > 0:
            suggestions.append(f"'{best_symbol}' 종목이 가장 좋은 성과({best_pnl:.4f} USDT)를 보입니다. 비중 확대를 고려하세요.")

    if not suggestions:
        suggestions.append("현재 특별한 개선 포인트가 없습니다. 전략을 유지하며 모니터링하세요.")

    return suggestions


# ─────────────────────────────────────────────
# 8. Notion 블록 헬퍼
# ─────────────────────────────────────────────

def _heading2(text):
    return {"object": "block", "type": "heading_2",
            "heading_2": {"rich_text": [{"type": "text", "text": {"content": text}}]}}

def _paragraph(text):
    return {"object": "block", "type": "paragraph",
            "paragraph": {"rich_text": [{"type": "text", "text": {"content": text}}]}}

def _callout(text, emoji="📌"):
    return {"object": "block", "type": "callout",
            "callout": {"rich_text": [{"type": "text", "text": {"content": text}}],
                        "icon": {"type": "emoji", "emoji": emoji}}}

def _divider():
    return {"object": "block", "type": "divider", "divider": {}}

def _bulleted_list(items):
    return {
        "object": "block", "type": "bulleted_list_item",
        "bulleted_list_item": {
            "rich_text": [{"type": "text", "text": {"content": "\n".join(items)}}]
        }
    }

def _image_block(url):
    return {"object": "block", "type": "image",
            "image": {"type": "external", "external": {"url": url}}}


# ─────────────────────────────────────────────
# 9. 메인 실행 함수
# ─────────────────────────────────────────────

def run_analysis():
    print(f"\n{'='*50}")
    print(f"🚀 자동 분석 시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*50}")

    print("📥 Notion에서 거래 데이터 수집 중...")
    df_trades = fetch_all_trades()
    df_summary = fetch_all_summaries()

    if df_trades.empty:
        print("⚠️  거래 데이터가 없습니다. 분석을 건너뜁니다.")
        return

    print(f"✅ 거래 {len(df_trades)}건, 요약 {len(df_summary)}건 로드 완료")

    print("🔢 지표 계산 중...")
    stats = analyze(df_trades, df_summary)

    print("📊 차트 생성 중...")
    charts = create_charts(df_trades, df_summary)

    print("📝 Notion 리포트 페이지 생성 중...")
    url = create_notion_report(stats, charts, df_trades, df_summary)

    print(f"\n🎉 완료! 리포트: {url}")
    return url


# ─────────────────────────────────────────────
# 10. 스케줄러 (매주 월요일 09:00 자동 실행)
# ─────────────────────────────────────────────

def start_scheduler():
    print("⏰ 스케줄러 시작 — 매주 월요일 09:00 자동 실행")
    schedule.every().monday.at("09:00").do(run_analysis)

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--now":
        # 즉시 실행: python trading_analyzer.py --now
        run_analysis()
    else:
        # 스케줄러 모드
        start_scheduler()
