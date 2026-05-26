# 💰 AI Expense Tracker — v2.0

A full-featured, AI-powered personal expense tracker built with **Streamlit** and **Google Gemini**.

---

## 🚀 Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your Gemini API key
Copy `.env.example` to `.env` and add your key:
```
GEMINI_API_KEY=your_key_here
```
Get a free key at https://aistudio.google.com/app/apikey

### 3. Run the app
**Linux / Mac:**
```bash
bash run.sh
```
**Windows:**
```bat
run.bat
```
Or directly:
```bash
streamlit run app.py
```

---

## ✨ Features

### 📊 Dashboard
- Monthly KPIs: expenses, income, net savings, savings rate
- Income vs Expenses bar chart (full year)
- Category donut chart for current month
- Budget progress bars with over-budget alerts
- Recent transactions feed

### 🤖 Smart Bill Analyzer (NEW in v2.0)

The biggest upgrade — fully redesigned AI bill analysis flow.

#### Supported file types
- Images: JPG, JPEG, PNG, GIF, BMP, WEBP
- Documents: PDF, DOCX, DOC
- Text: TXT, CSV
- Archive: ZIP (containing any of the above)

#### What Gemini extracts
- Merchant name, bill date & number
- All line items (name, quantity, unit price, total)
- Subtotal, tax, discount, grand total
- Payment method, category, notes

#### Three ways to add expenses
| Option | What it does |
|--------|-------------|
| A — Single Expense | Adds one expense for the bill total |
| B — All Line Items | Adds every detected item as a separate expense |
| C — Pick Items | Checkboxes to select exactly which items to add |

#### Inline editing before saving
All extracted fields are editable: merchant name, total, subtotal, tax, discount, date, category, payment method, notes — and every individual line item via an editable table.

### Other pages
- ➕ Add / Edit Expense (with AI auto-categorize)
- 📋 All Expenses (filter, search, CSV/Excel export)
- 💵 Income tracking with source breakdown
- 🎯 Budget Manager with progress bars
- 📈 Analytics with AI financial insights

---

## 📁 Project Structure
```
expense_tracker/
├── app.py
├── config.py
├── requirements.txt
├── run.sh / run.bat
├── .env.example
├── database/db_manager.py
├── services/gemini_service.py
├── services/export_service.py
└── utils/file_handler.py
```
