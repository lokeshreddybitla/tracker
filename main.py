#!/usr/bin/env python3
"""
main.py — Launch the AI Expense Tracker
Usage:  python main.py
"""
import subprocess
import sys
import os
from pathlib import Path

ROOT = Path(__file__).parent

def main():
    # Ensure directories exist
    for d in ["data", "uploads", "exports"]:
        (ROOT / d).mkdir(exist_ok=True)

    print("=" * 50)
    print("   💰 AI Expense Tracker — Powered by Gemini")
    print("=" * 50)
    print()
    print("🚀 Starting Streamlit server…")
    print("   Open http://localhost:8501 in your browser")
    print()
    print("   Press Ctrl+C to stop.")
    print()

    app_path = str(ROOT / "app.py")
    cmd = [
        sys.executable, "-m", "streamlit", "run", app_path,
        "--server.maxUploadSize=50",
        "--server.headless=false",
        "--theme.base=dark",
        "--theme.primaryColor=#45aaf2",
        "--theme.backgroundColor=#0f1117",
        "--theme.secondaryBackgroundColor=#1a1d27",
    ]
    subprocess.run(cmd)

if __name__ == "__main__":
    main()
