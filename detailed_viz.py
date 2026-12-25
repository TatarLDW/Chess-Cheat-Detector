#!/usr/bin/env python
"""
Detailed visualizations - Generate comprehensive charts from analysis
(9-in-1, includes time-usage charts)
"""

import sys
import argparse
import json
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from pathlib import Path


def create_detailed_viz(json_file, player_name):
    """Create detailed visualizations from analysis JSON"""

    if not Path(json_file).exists():
        print(f"Error: {json_file} not found")
        print(f"Please run deep analysis first:")
        print(f"python deep_analysis_report.py games.pgn --player {player_name}")
        return False

    with open(json_file, 'r') as f:
        data = json.load(f)

    games = data['game_analyses']

    if not games:
        print("No game data found in JSON file")
        return False

    print(f"Creating visualizations for {len(games)} games...")

    fig = plt.figure(figsize=(18, 14))

    scores = [g['suspicion_score'] for g in games]
    accuracies = [g['overall_accuracy'] for g in games]
    match_rates = [g['engine_match_rate'] * 100 for g in games]
    game_nums = list(range(1, len(scores) + 1))

    # 1. Suspicion timeline
    ax1 = plt.subplot(3, 3, 1)
    ax1.plot(game_nums, scores, 'b-o', linewidth=2, markersize=6)
    ax1.axhline(y=0.7, color='red', linestyle='--', label='High Suspicion')
    ax1.axhline(y=0.4, color='orange', linestyle='--', label='Medium Suspicion')
    ax1.set_xlabel('Game Number')
    ax1.set_ylabel('Suspicion Score')
    ax1.set_title('Suspicion Score by Game')
    ax1.legend(fontsize=8)
    ax1.grid(True, alpha=0.3)
    ax1.set_ylim(0, 1)

    # 2. Accuracy distribution
    ax2 = plt.subplot(3, 3, 2)
    ax2.hist(accuracies, bins=20, edgecolor='black', alpha=0.7, color='green')
    ax2.axvline(np.mean(accuracies), color='red', linestyle='--',
                label=f'Mean: {np.mean(accuracies):.1f}%')
    ax2.set_xlabel('Accuracy (%)')
    ax2.set_ylabel('Number of Games')
    ax2.set_title('Accuracy Distribution')
    ax2.legend(fontsize=8)
    ax2.grid(True, alpha=0.3)

    # 3. Accuracy vs engine match
    ax3 = plt.subplot(3, 3, 3)
    sc = ax3.scatter(accuracies, match_rates, alpha=0.6, s=80, c=scores,
                     cmap='RdYlGn_r', vmin=0, vmax=1)
    ax3.set_xlabel('Accuracy (%)')
    ax3.set_ylabel('Engine Match Rate (%)')
    ax3.set_title('Accuracy vs Engine Match Rate')
    ax3.grid(True, alpha=0.3)
    plt.colorbar(sc, ax=ax3, label='Suspicion Score')

    # 4. Error analysis
    ax4 = plt.subplot(3, 3, 4)
    blunders = [g['blunder_count'] for g in games]
    mistakes = [g['mistake_count'] for g in games]
    inaccuracies = [g['inaccuracy_count'] for g in games]
    x = np.arange(len(games))
    w = 0.25
    ax4.bar(x - w, blunders, w, label='Blunders', alpha=0.7, color='red')
    ax4.bar(x, mistakes, w, label='Mistakes', alpha=0.7, color='orange')
    ax4.bar(x + w, inaccuracies, w, label='Inaccuracies', alpha=0.7, color='yellow')
    ax4.set_xlabel('Game Number')
    ax4.set_ylabel('Count')
    ax4.set_title('Error Analysis by Game')
    ax4.legend(fontsize=8)
    ax4.grid(True, alpha=0.3, axis='y')

    # 5. Phase performance
    ax5 = plt.subplot(3, 3, 5)
    phases = ['Opening', 'Middlegame', 'Endgame']
    phase_data = np.array([[g.get('opening_accuracy', 0),
                            g.get('middlegame_accuracy', 0),
                            g.get('endgame_accuracy', 0)] for g in games])
    bp = ax5.boxplot(phase_data, tick_labels=phases, patch_artist=True)
    for patch, color in zip(bp['boxes'], ['lightblue', 'lightgreen', 'lightcoral']):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)
    ax5.set_ylabel('Accuracy (%)')
    ax5.set_title('Performance by Game Phase')
    ax5.axhline(y=85, color='red', linestyle='--', label='Suspicious Threshold')
    ax5.legend(fontsize=8)
    ax5.grid(True, alpha=0.3, axis='y')

    # 6. Risk distribution
    ax6 = plt.subplot(3, 3, 6)
    risk_counts = {
        'Very High\n(>80%)': len([g for g in games if g['suspicion_score'] > 0.8]),
        'High\n(60-80%)': len([g for g in games if 0.6 < g['suspicion_score'] <= 0.8]),
        'Medium\n(40-60%)': len([g for g in games if 0.4 < g['suspicion_score'] <= 0.6]),
        'Low\n(≤40%)': len([g for g in games if g['suspicion_score'] <= 0.4]),
    }
    wedges, texts, autotexts = ax6.pie(
        risk_counts.values(), labels=risk_counts.keys(),
        autopct='%1.1f%%', colors=['darkred', 'red', 'orange', 'green'],
        startangle=90
    )
    for at in autotexts:
        at.set_color('white')
        at.set_fontweight('bold')
    ax6.set_title('Risk Level Distribution')

    # 7. Moving average
    ax7 = plt.subplot(3, 3, 7)
    window = min(5, len(scores))
    if len(scores) >= window:
        moving_avg = np.convolve(scores, np.ones(window) / window, mode='valid')
        ax7.plot(range(window - 1, len(scores)), moving_avg, 'b-', linewidth=3,
                 label=f'{window}-game moving avg')
        ax7.plot(scores, 'gray', alpha=0.5, linewidth=1, label='Individual games')
        ax7.axhline(y=0.7, color='red', linestyle='--')
        ax7.axhline(y=0.4, color='orange', linestyle='--')
        ax7.set_xlabel('Game Number')
        ax7.set_ylabel('Suspicion Score')
        ax7.set_title('Suspicion Trend (Moving Average)')
        ax7.legend(fontsize=8)
        ax7.grid(True, alpha=0.3)
        ax7.set_ylim(0, 1)

    # 8. Time per move vs accuracy
    ax8 = plt.subplot(3, 3, 8)
    time_games = [g for g in games if g.get('has_time_data')]
    if time_games:
        t_avg = [g['avg_time_per_move'] for g in time_games]
        t_acc = [g['overall_accuracy'] for g in time_games]
        t_scores = [g['suspicion_score'] for g in time_games]
        sc2 = ax8.scatter(t_avg, t_acc, alpha=0.6, s=80, c=t_scores,
                          cmap='RdYlGn_r', vmin=0, vmax=1)
        ax8.set_xlabel('Avg Time per Move (s)')
        ax8.set_ylabel('Accuracy (%)')
        ax8.set_title('Time per Move vs Accuracy')
        ax8.grid(True, alpha=0.3)
        plt.colorbar(sc2, ax=ax8, label='Suspicion Score')
    else:
        ax8.text(0.5, 0.5, 'No time data', ha='center', va='center',
                 transform=ax8.transAxes)
        ax8.set_title('Time per Move vs Accuracy')

    # 9. Time distribution
    ax9 = plt.subplot(3, 3, 9)
    if time_games:
        t_avg = [g['avg_time_per_move'] for g in time_games]
        ax9.hist(t_avg, bins=15, edgecolor='black', alpha=0.7, color='teal')
        ax9.set_xlabel('Avg Time per Move (s)')
        ax9.set_ylabel('Number of Games')
        ax9.set_title('Time Distribution (Avg per Move)')
        ax9.grid(True, alpha=0.3)
    else:
        ax9.text(0.5, 0.5, 'No time data', ha='center', va='center',
                 transform=ax9.transAxes)
        ax9.set_title('Time Distribution')

    plt.suptitle(f'Cheating Detection Analysis - {player_name}',
                 fontsize=16, fontweight='bold', y=1.02)
    plt.tight_layout()

    output_file = f"{player_name}_detailed_analysis.png"
    plt.savefig(output_file, dpi=150, bbox_inches='tight')
    print(f"✅ Visualization saved to: {output_file}")

    pdf_file = f"{player_name}_detailed_analysis.pdf"
    plt.savefig(pdf_file, format='pdf', bbox_inches='tight')
    print(f"✅ PDF version saved to: {pdf_file}")

    plt.close()
    return True


def main():
    parser = argparse.ArgumentParser(description='Generate visualization from chess analysis')
    parser.add_argument('--player', '-p', required=True, help='Player username')
    parser.add_argument('--json', '-j', help='JSON file path (optional, defaults to {player}_deep_analysis.json)')

    args = parser.parse_args()
    json_file = args.json if args.json else f"{args.player}_deep_analysis.json"

    print("=" * 60)
    print("CHESS ANALYSIS VISUALIZATION GENERATOR")
    print("=" * 60)
    print(f"Player: {args.player}")
    print(f"JSON file: {json_file}")
    print()

    if not Path(json_file).exists():
        print(f"❌ Error: {json_file} not found")
        print(f"\nPlease run deep analysis first:")
        print(f"python deep_analysis_report.py games.pgn --player {args.player}")
        sys.exit(1)

    success = create_detailed_viz(json_file, args.player)

    if success:
        print(f"\n✅ Visualization complete!")
        print(f"📊 PNG file: {args.player}_detailed_analysis.png")
        print(f"📄 PDF file: {args.player}_detailed_analysis.pdf")


if __name__ == "__main__":
    main()
