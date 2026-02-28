<<<<<<< HEAD
# trading-analyzer
=======
# 📊 Trading Analyzer — Project 3

자동매매 시스템의 거래 데이터를 Notion에서 읽어와 자동으로 분석하고, 주간 리포트를 Notion 페이지로 생성하는 자동화 도구입니다.

> 🔗 **연관 프로젝트**
> - [Project 1 - Auto Trading](https://github.com/Patrick-sm-Jin) : 자동매매 실행
> - [Project 2 - Trading Logger](https://github.com/Patrick-sm-Jin/trading-logger) : 거래 내역 Notion 자동 기록
> - **Project 3 - Trading Analyzer** (현재) : 데이터 분석 + 리포트 자동 생성

---

## 🚀 주요 기능

- **자동 데이터 수집** — Notion API로 거래 기록 및 일간 요약 데이터 자동 수집
- **핵심 지표 계산** — 승률, 총 손익, MDD, Profit Factor, 샤프 비율 등
- **차트 자동 생성** — 누적 손익 곡선, 일별 손익, 종목별 PnL, 승패 비율
- **Notion 리포트 자동 생성** — 분석 결과를 Notion 페이지로 자동 작성
- **전략 개선 제안** — 데이터 기반 매매 전략 피드백 자동 생성
- **주간 스케줄러** — 매주 월요일 09:00 자동 실행

---

## 📁 프로젝트 구조

```
trading-analyzer/
├── trading_analyzer.py   # 메인 분석 코드
├── .env                  # 환경변수 (직접 생성 필요)
├── .env.example          # 환경변수 템플릿
├── requirements.txt      # 필요 패키지
└── README.md
```

---

## ⚙️ 설치 및 실행

### 1. 패키지 설치

```bash
pip3 install -r requirements.txt
```

### 2. 환경변수 설정

`.env.example`을 참고해서 `.env` 파일을 생성하세요.

```bash
touch .env
```

```env
NOTION_TOKEN=secret_xxxxxxxxxxxxxxxxxxxx
NOTION_TRADES_DB_ID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
NOTION_SUMMARY_DB_ID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
NOTION_REPORT_PAGE_ID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
IMGBB_API_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

| 변수 | 설명 |
|------|------|
| `NOTION_TOKEN` | Notion Integration 토큰 |
| `NOTION_TRADES_DB_ID` | 거래 상세 기록 DB ID |
| `NOTION_SUMMARY_DB_ID` | 일간 요약 DB ID |
| `NOTION_REPORT_PAGE_ID` | 리포트가 생성될 부모 페이지 ID |
| `IMGBB_API_KEY` | 차트 이미지 업로드용 (선택, [imgbb.com](https://imgbb.com)) |

### 3. 실행

```bash
# 즉시 실행 (테스트)
python3 trading_analyzer.py --now

# 스케줄러 모드 (매주 월요일 09:00 자동 실행)
python3 trading_analyzer.py
```

---

## 📊 분석 지표

| 지표 | 설명 |
|------|------|
| 승률 | 전체 거래 중 수익 거래 비율 |
| 총 손익 | 누적 PnL (USDT) |
| MDD | 최대 낙폭 (Maximum Drawdown) |
| Profit Factor | 총 수익 / 총 손실 비율 |
| 샤프 비율 | 변동성 대비 수익률 (연간화) |

---

## 📈 리포트 예시

매주 월요일 Notion에 아래 내용이 자동 생성됩니다.

- 전체 성과 요약 (핵심 지표)
- 최근 7일 성과
- 누적 손익 곡선 차트
- 일별 손익 바 차트
- 종목별 성과 분석
- 매수/매도 방향별 성과
- 승패 비율 도넛 차트
- 데이터 기반 전략 개선 제안

---

## 🔧 Notion 설정

1. [Notion Integrations](https://www.notion.so/my-integrations)에서 Integration 생성
2. 거래 DB, 요약 DB, 리포트 페이지에 Integration 연결
3. 각 DB/페이지 URL에서 ID 복사 후 `.env`에 입력

---

## 📦 사용 기술

![Python](https://img.shields.io/badge/Python-3.8+-3776AB?style=flat&logo=python&logoColor=white)
![Notion](https://img.shields.io/badge/Notion-API-000000?style=flat&logo=notion&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=flat&logo=pandas&logoColor=white)
![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C?style=flat)

- `notion-client` — Notion API 연동
- `pandas` — 데이터 분석
- `matplotlib` — 차트 생성
- `schedule` — 주간 자동 실행
- `imgbb` — 차트 이미지 호스팅
>>>>>>> 6c49323 (docs: add README)
