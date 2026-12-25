#!/usr/bin/env python
"""
Quick summary of analysis results
"""

import sys
import argparse
import json
from pathlib import Path

def quick_summary(player_name, json_file=None):
    """Print quick summary of analysis"""

    if not json_file:
        json_file = f"{player_name}_deep_analysis.json"

    if not Path(json_file).exists():
        print(f"Error: {json_file} not found")
        print(f"Run deep analysis first: python deep_analysis_report.py games.pgn --player {player_name}")
        return

    with open(json_file, 'r') as f:
        data = json.load(f)

    print("\n" + "="*60)
    print(f"QUICK SUMMARY - {player_name}")
    print("="*60)

    print(f"\nRisk Level: {data['risk_level']}")
    print(f"Games Analyzed: {data['games_analyzed']}")
    print(f"Suspicious Games: {data['flag_count']}")
    print(f"Average Accuracy: {data['average_accuracy']:.1f}%")
    print(f"Average Engine Match: {data['average_engine_match']:.1%}")

    # ---- Time usage verdict ----
    print(f"\n{'-'*40}")
    print("TIME USAGE ANALYSIS")
    print(f"{'-'*40}")
    if data.get('has_time_data'):
        print(f"Avg time/move: {data['average_time_per_move']:.2f}s")
        print(f"Time CV: {data['average_time_cv']:.2f}")
        print(f"Fast-move rate: {data['average_fast_move_rate']:.1%}")
        print(f"Instant-move rate: {data['average_instant_move_rate']:.1%}")
        print(f"Fast on critical: {data['average_fast_on_critical_rate']:.1%}")
        if data.get('time_usage_suspicious'):
            print("Verdict: SUSPICIOUS time usage")
            for reason in data.get('time_usage_reasons', []):
                print(f"  - {reason}")
        else:
            print("Verdict: Time usage looks normal")
    else:
        print("No clock data (%clk) found — time analysis skipped.")

    if data['flag_count'] > 0:
        print(f"\n⚠️  Suspicious games found! Check the deep report for details.")
        print("\nTop suspicious games:")
        sorted_games = sorted(data['game_analyses'],
                              key=lambda x: x['suspicion_score'],
                              reverse=True)
        for i, game in enumerate(sorted_games[:3], 1):
            print(f"  {i}. {game['white']} vs {game['black']}")
            print(f"     Suspicion: {game['suspicion_score']:.1%}, Accuracy: {game['overall_accuracy']:.1f}%")
    else:
        print("\n✅ No suspicious games detected")

    print("\n" + "="*60)

def main():
    parser = argparse.ArgumentParser(description='Quick summary of chess analysis')
    parser.add_argument('--player', '-p', required=True, help='Player username')
    parser.add_argument('--json', '-j', help='JSON file path (optional)')

    args = parser.parse_args()
    quick_summary(args.player, args.json)

if __name__ == "__main__":
    main()
