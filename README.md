# 💰 Finance Guru

**AI-powered financial analyst for your bank transactions.**

Finance Guru is a self-hosted Docker container that automatically analyzes and categorizes your bank CSV files, and gives you intelligent saving recommendations — powered by GPT-4o mini via OpenRouter.

![License](https://img.shields.io/badge/license-MIT-green)
![Docker](https://img.shields.io/badge/docker-ready-blue)

## ✨ Features

- 📊 **Automatic Categorization** — Detects groceries, subscriptions, transport, etc.
- 🏦 **Multi-Bank Support** — Sparkasse, DKB, Revolut, ING, Commerzbank...
- 🔍 **Anomaly Detection** — Finds duplicate subscriptions and unusual expenses
- 💡 **AI Recommendations** — Concrete saving tips based on your data
- 🔒 **Privacy Mode** — IBANs and account numbers are removed before API transmission
- 📈 **Beautiful Web UI** — Dashboard with charts, uploads, and report views
- 🐳 **Docker-Ready** — Start with a single command

## 🚀 Quick Start

### 1. Clone repository

```bash
git clone https://github.com/YOUR_USERNAME/finance-guru.git
cd finance-guru
```

### 2. Configure API Key

```bash
cp .env.example .env
# Edit .env and enter OPENROUTER_API_KEY
```

Get an API key at [openrouter.ai/keys](https://openrouter.ai/keys)

### 3. Start

```bash
docker-compose up -d
```

The Web UI is then accessible at **http://localhost:8080**.

## 📁 Directory Structure

```
finance-guru/
├── app/
│   ├── main.py          # FastAPI Server
│   ├── analyzer.py      # AI Analysis (OpenRouter)
│   ├── parser.py        # CSV Parser (Multi-Bank)
│   ├── privacy.py       # Privacy Filter
│   ├── report.py        # Report Management
│   ├── config.py        # Configuration
│   └── static/          # Web Frontend
│       ├── index.html
│       ├── style.css
│       └── app.js
├── data/
│   ├── input/           # Place CSV files here
│   └── output/          # Generated reports
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## 🔧 Configuration

| Variable | Default | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | — | Your OpenRouter API Key (Required) |
| `OPENROUTER_MODEL` | `openai/gpt-4o-mini` | AI Model |
| `PRIVACY_MODE` | `true` | Remove IBANs/Account numbers |

## 📋 Workflow

1. **Upload CSV** — Via the Web UI or directly into `data/input/`
2. **Start Scan** — Click the button in the Web UI
3. **View Report** — Dashboard shows categories, charts, and recommendations

## 🔒 Privacy

In Privacy Mode (Default: active), the following are removed before API transmission:
- IBANs (DE, AT, CH, etc.)
- BIC/SWIFT codes
- Account numbers and bank codes

The AI only receives the payment reference and amount.

## 📄 License

MIT License — see [LICENSE](LICENSE)
