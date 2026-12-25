#!/usr/bin/env python
"""
Enhanced CLI with player filtering
"""

import sys
import argparse
from pathlib import Path
from cheat_detector_enhanced import SimpleCheatDetector
from config import get_engine_path

def main():
    parser = argparse.ArgumentParser(description='Chess Cheating Detection System - Enhanced')
    parser.add_argument('pgn_file', help='PGN file to analyze')
    parser.add_argument('--engine', '-e', help='Path to Stockfish engine (optional, falls back to config.py)')
    parser.add_argument('--output', '-o', help='Output report file')
    parser.add_argument('--json', '-j', help='Export as JSON to specified file')
    parser.add_argument('--viz', '-v', help='Save visualization to file', action='store_true')
    parser.add_argument('--quiet', '-q', help='Suppress detailed output', action='store_true')

    parser.add_argument('--player', '-p', help='Analyze only this player\'s moves')
    parser.add_argument('--side', '-s', choices=['white', 'black'],
                       help='Analyze only a specific side (white or black)')

    args = parser.parse_args()

    if not Path(args.pgn_file).exists():
        print(f"Error: File not found: {args.pgn_file}")
        sys.exit(1)

    # Resolve engine path: CLI flag first, then config.py
    engine_path = args.engine or get_engine_path()
    if not engine_path:
        print("Error: No Stockfish engine path specified.")
        print("Pass --engine, or set STOCKFISH_PATH in config.py, e.g.:")
        print('  python analyze_games_enhanced.py games.pgn --engine "C:\\path\\to\\stockfish.exe"')
        sys.exit(1)

    print("Initializing enhanced detector...")
    detector = SimpleCheatDetector(engine_path=engine_path)

    print(f"\nAnalyzing: {args.pgn_file}")
    if args.player:
        print(f"Filtering: Only analyzing moves by {args.player}")
    elif args.side:
        print(f"Filtering: Only analyzing {args.side} side")
    else:
        print("Analyzing: Both sides")

    analysis = detector.analyze_pgn_file(args.pgn_file,
                                         target_player=args.player,
                                         side=args.side)

    if 'error' in analysis:
        print(f"Error: {analysis['error']}")
        sys.exit(1)

    report = detector.generate_report(analysis, args.output)

    if not args.quiet:
        print("\n" + report)

    if args.json:
        detector.export_json(analysis, args.json)

    if args.viz:
        viz_file = args.output.replace('.txt', '.png') if args.output else 'analysis.png'
        detector.visualize(analysis, viz_file)

    if not args.quiet:
        print(f"\n{'='*40}")
        print(f"SUMMARY")
        print(f"{'='*40}")
        print(f"Risk Level: {analysis['risk_level']}")
        print(f"Games Analyzed: {analysis['games_analyzed']}/{analysis['total_games_in_file']}")
        print(f"Flagged Games: {analysis['flag_count']}")
        if analysis['flag_count'] > 0:
            print("\n⚠️  Suspicious games detected! Check the report for details.")

        # ---- Time usage verdict ----
        print(f"\n{'-'*40}")
        print("TIME USAGE ANALYSIS")
        print(f"{'-'*40}")
        if analysis.get('has_time_data'):
            print(f"Avg time/move: {analysis['average_time_per_move']:.2f}s")
            print(f"Time CV: {analysis['average_time_cv']:.2f}")
            print(f"Fast-move rate: {analysis['average_fast_move_rate']:.1%}")
            print(f"Instant-move rate: {analysis['average_instant_move_rate']:.1%}")
            print(f"Fast on critical: {analysis['average_fast_on_critical_rate']:.1%}")
            if analysis.get('time_usage_suspicious'):
                print("Verdict: SUSPICIOUS time usage")
                for reason in analysis.get('time_usage_reasons', []):
                    print(f"  - {reason}")
            else:
                print("Verdict: Time usage looks normal")
        else:
            print("No clock data (%clk) found — time analysis skipped.")

if __name__ == "__main__":
    main()
