#!/bin/bash
echo "================================================"
echo "   AI Expense Tracker - Setup and Launch"
echo "================================================"
echo

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "ERROR: python3 not found. Please install Python 3.9+"
    exit 1
fi

echo "Installing dependencies..."
pip3 install -r requirements.txt

echo
echo "Launching AI Expense Tracker..."
python3 main.py
