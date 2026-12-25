# Chess Cheating Detection System

[![Python Version](https://img.shields.io/badge/python-3.7%2B-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Wiki](https://img.shields.io/badge/docs-wiki-blue)](https://github.com/TatarLDW/chess-cheat-detector/wiki)

> Detect engine assistance in chess games with Stockfish analysis and comprehensive visualizations

# 👋 Hi, I'm Tatar

## 🔧 Chess Cheating Detection System Developer

I built a powerful chess cheating detection system that helps players identify engine assistance.

## ✨ Features

- 🔍 **Deep move analysis** - Accuracy, centipawn loss, engine correlation
- ⏱️ **Time-usage analysis** - Detects unnatural think-time patterns (bullet/blitz/rapid aware)
- 👤 **Player filtering** - Analyze specific players or sides
- 📊 **Comprehensive metrics** - 9-in-1 visualizations, error classification
- 📈 **Statistical analysis** - Pattern detection, trend analysis
- 📄 **Multiple outputs** - Text reports, JSON, PNG, PDF

## ⚙️ Configure Stockfish (required before running)

This program relies on the **Stockfish** engine for analysis. Before running any Python command:

1. **Download Stockfish** from [stockfishchess.org](https://stockfishchess.org/download/) for your OS.
2. **Place the engine file** in the project, e.g.:
```
chess-cheating-detector/
└── stockfish/
    └── stockfish.exe
```
3. **Tell the program where it is** — two ways:

**Option 1: command line (recommended)**
```bash
python analyze_games_enhanced.py games.pgn --engine "C:\path\to\stockfish.exe"
```

**Option 2: edit config.py**
```bash
STOCKFISH_PATH = r"C:\path\to\stockfish.exe"
```
4. **Verify** — you should see ```Engine loaded successfully!```  when it works.

### 🚀 Quick Start

```bash
# Clone the repository
git clone https://github.com/TatarLDW/chess-cheat-detector.git
cd chess-cheat-detector

# Install dependencies
pip install -r requirements.txt

# Analyze a player
python deep_analysis_report.py games.pgn --player "Username"

# Generate visualization
python detailed_viz.py --player "Username"
```

### 📫 Contact Me
- **Email**: tatarchess@gmail.com
- **Discord**: tatarcm
- **Instagram**: @tatarldw

### 💬 Need Help?
If you suspect cheating in your chess games and are inexperienced in python:
1. Send me their Chess.com/Lichess username
2. I'll run the analysis for you
3. I'll send back a detailed report
