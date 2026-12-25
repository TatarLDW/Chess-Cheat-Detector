"""
Simplified Chess Cheating Detection System with Player Filtering
"""

import chess
import chess.pgn
import chess.engine
import numpy as np
from collections import defaultdict
from datetime import datetime
from typing import List, Dict, Tuple, Optional, Any
import json
import warnings
warnings.filterwarnings('ignore')


# Time-control thresholds by format (seconds)
TIME_THRESHOLDS = {
    'bullet': {'fast': 1.0, 'instant': 0.3},
    'blitz':  {'fast': 3.0, 'instant': 1.0},
    'rapid':  {'fast': 5.0, 'instant': 2.0},
    'unknown': {'fast': 3.0, 'instant': 1.0},
}


def classify_time_control(time_control: str) -> str:
    """Classify a PGN TimeControl string ('180+2') into bullet/blitz/rapid."""
    if not time_control:
        return 'unknown'
    try:
        base = time_control.split('+')[0]
        base = int(base)
    except (ValueError, IndexError):
        return 'unknown'
    if base < 180:
        return 'bullet'
    if base <= 600:
        return 'blitz'
    return 'rapid'


class SimpleCheatDetector:
    """Main cheating detection class with player filtering"""

    def __init__(self, engine_path: str = None):
        """
        Initialize detector

        Args:
            engine_path: Path to Stockfish engine (if None, uses basic analysis without engine)
        """
        self.engine = None
        if engine_path:
            try:
                self.engine = chess.engine.SimpleEngine.popen_uci(engine_path)
                print(f"Engine loaded from: {engine_path}")
            except Exception as e:
                print(f"Warning: Could not load engine: {e}")
                print("Will use basic analysis only")
                self.engine = None

    def __del__(self):
        """Clean up engine"""
        if self.engine:
            self.engine.quit()

    def analyze_pgn_file(self, pgn_file: str,
                         target_player: str = None,
                         side: str = None) -> Dict[str, Any]:
        """
        Analyze all games in a PGN file with player filtering

        Args:
            pgn_file: Path to PGN file
            target_player: Username/name of player to analyze (optional)
            side: Which side to analyze - 'white', 'black', or None for both (optional)

        Returns:
            Dictionary with analysis results
        """
        games = []
        with open(pgn_file) as f:
            while True:
                game = chess.pgn.read_game(f)
                if game is None:
                    break

                if target_player:
                    white = game.headers.get('White', '')
                    black = game.headers.get('Black', '')
                    if target_player.lower() not in [white.lower(), black.lower()]:
                        continue

                games.append(game)

        if not games:
            print(f"No games found matching criteria")
            return {'error': 'No matching games found'}

        print(f"Analyzing {len(games)} games...")

        results = []
        for i, game in enumerate(games):
            print(f"  Analyzing game {i+1}/{len(games)}...")
            analysis = self.analyze_game(game, target_player, side)
            results.append(analysis)

        return self.aggregate_results(results, pgn_file, target_player, side)

    def analyze_game(self, game: chess.pgn.Game,
                     target_player: str = None,
                     side: str = None) -> Dict[str, Any]:
        """
        Analyze a single game with player/side filtering
        """
        board = game.board()
        moves = list(game.mainline_moves())

        if len(moves) < 5:
            return {
                'error': 'Game too short',
                'moves': len(moves)
            }

        white_player = game.headers.get('White', 'Unknown')
        black_player = game.headers.get('Black', 'Unknown')
        time_control = game.headers.get('TimeControl', '')
        fmt = classify_time_control(time_control)

        analyze_white = False
        analyze_black = False

        if target_player:
            if target_player.lower() == white_player.lower():
                analyze_white = True
                analyzed_player = white_player
                analyzed_side = 'white'
            elif target_player.lower() == black_player.lower():
                analyze_black = True
                analyzed_player = black_player
                analyzed_side = 'black'
            else:
                return {'error': f'Target player {target_player} not in this game'}
        elif side:
            if side.lower() == 'white':
                analyze_white = True
                analyzed_player = white_player
                analyzed_side = 'white'
            elif side.lower() == 'black':
                analyze_black = True
                analyzed_player = black_player
                analyzed_side = 'black'
            else:
                analyze_white = True
                analyze_black = True
                analyzed_player = 'Both'
                analyzed_side = 'both'
        else:
            analyze_white = True
            analyze_black = True
            analyzed_player = 'Both'
            analyzed_side = 'both'

        move_analyses = []
        move_number = 1

        # Walk the game tree to keep node access for clock() and prev move
        node = game
        i = 0
        prev_move = None
        while node.variations:
            node = node.variations[0]
            move = node.move
            is_white_move = (i % 2 == 0)

            analyze_this_move = (is_white_move and analyze_white) or \
                                (not is_white_move and analyze_black)

            if analyze_this_move:
                clock_after = node.clock()
                # clock_before = previous node's clock (remaining time before this move)
                clock_before = self._prev_clock(node)
                move_analysis = self.analyze_move(
                    board, move, move_number, is_white_move,
                    clock_before, clock_after, prev_move, fmt
                )
                move_analyses.append(move_analysis)
                move_number += 1

            board.push(move)
            prev_move = move
            i += 1

        return self.calculate_game_metrics(game, move_analyses,
                                          analyzed_player, analyzed_side, fmt)

    def _prev_clock(self, node) -> Optional[float]:
        """Return clock (seconds remaining) of the parent node, if available."""
        parent = node.parent
        if parent is None:
            return None
        try:
            return parent.clock()
        except Exception:
            return None

    def analyze_move(self, board: chess.Board, move: chess.Move,
                     move_num: int, is_white: bool,
                     clock_before: Optional[float] = None,
                     clock_after: Optional[float] = None,
                     prev_move: Optional[chess.Move] = None,
                     fmt: str = 'unknown') -> Dict[str, Any]:
        """Analyze a single move (engine + time)."""
        analysis = {
            'move_number': move_num,
            'san': board.san(move),
            'fen': board.fen(),
            'side': 'white' if is_white else 'black'
        }

        # ---------- Time analysis ----------
        thresholds = TIME_THRESHOLDS.get(fmt, TIME_THRESHOLDS['unknown'])
        time_spent = None
        if clock_before is not None and clock_after is not None:
            time_spent = max(0.0, clock_before - clock_after)
            analysis['time_spent'] = time_spent
            analysis['is_fast_move'] = time_spent < thresholds['fast']
            analysis['is_instant_move'] = time_spent < thresholds['instant']
        else:
            analysis['time_spent'] = None
            analysis['is_fast_move'] = False
            analysis['is_instant_move'] = False

        # ---------- Forced-ness checks (no engine needed) ----------
        legal_count = board.legal_moves.count()
        analysis['only_one_legal'] = (legal_count == 1)

        # Forced recapture: previous move captured, this move recaptures on same square
        is_forced_recapture = False
        if prev_move is not None and board.is_capture(move):
            # was the previous move a capture landing on the square we now capture?
            if prev_move.to_square == move.to_square:
                is_forced_recapture = True
        analysis['is_forced_recapture'] = is_forced_recapture

        # ---------- Engine analysis ----------
        if self.engine:
            try:
                # multipv=2 to get best and second-best
                infos = self.engine.analyse(
                    board, chess.engine.Limit(time=0.1), multipv=2
                )
                if not isinstance(infos, list):
                    infos = [infos]

                best_info = infos[0]
                before_eval = best_info['score'].relative.score(mate_score=10000)
                best_move = best_info.get('pv', [None])[0]

                # second-best gap
                second_gap = None
                if len(infos) > 1:
                    second_eval = infos[1]['score'].relative.score(mate_score=10000)
                    if second_eval is not None and before_eval is not None:
                        second_gap = abs(before_eval - second_eval) / 100.0
                analysis['second_best_gap'] = second_gap

                # after move
                board_copy = board.copy()
                board_copy.push(move)
                after_analysis = self.engine.analyse(
                    board_copy, chess.engine.Limit(time=0.1)
                )
                after_eval = after_analysis['score'].relative.score(mate_score=10000)

                analysis['evaluation_before'] = before_eval / 100 if before_eval else 0
                analysis['evaluation_after'] = after_eval / 100 if after_eval else 0
                analysis['is_best_move'] = (best_move == move) if best_move else False

                # centipawn loss
                if best_move:
                    best_board = board.copy()
                    best_board.push(best_move)
                    best_eval = self.engine.analyse(
                        best_board, chess.engine.Limit(time=0.1)
                    )
                    best_score = best_eval['score'].relative.score(mate_score=10000)
                    if best_score is not None and after_eval is not None:
                        analysis['centipawn_loss'] = abs(best_score - after_eval) / 100
                    else:
                        analysis['centipawn_loss'] = 0
                else:
                    analysis['centipawn_loss'] = 0

                # accuracy
                cpl = analysis['centipawn_loss']
                if cpl < 0.5:
                    analysis['accuracy'] = 100
                elif cpl < 1:
                    analysis['accuracy'] = 95
                elif cpl < 2:
                    analysis['accuracy'] = 85
                elif cpl < 3:
                    analysis['accuracy'] = 70
                elif cpl < 5:
                    analysis['accuracy'] = 50
                else:
                    analysis['accuracy'] = max(0, 100 - cpl * 10)

                # ---------- Non-obvious fast move (the real signal) ----------
                # A move is "obviously forced" if only one legal move, forced recapture,
                # or second-best is far worse (>2.0 pawns) meaning only one sensible move.
                obviously_forced = (
                    analysis['only_one_legal']
                    or analysis['is_forced_recapture']
                    or (second_gap is not None and second_gap > 2.0)
                )
                analysis['obviously_forced'] = obviously_forced

                if time_spent is not None:
                    is_fast = analysis['is_fast_move']
                    kept_eval = analysis['is_best_move'] or cpl < 0.5
                    analysis['fast_on_critical'] = bool(
                        is_fast and kept_eval and not obviously_forced
                    )
                else:
                    analysis['fast_on_critical'] = False

            except Exception as e:
                analysis['error'] = str(e)

        return analysis

    def calculate_game_metrics(self, game: chess.pgn.Game,
                               move_analyses: List[Dict],
                               analyzed_player: str,
                               analyzed_side: str,
                               fmt: str = 'unknown') -> Dict[str, Any]:
        """Calculate comprehensive game metrics (incl. time)."""
        if not move_analyses:
            return {'error': 'No moves analyzed'}

        headers = game.headers
        result = headers.get('Result', '*')
        white_player = headers.get('White', 'Unknown')
        black_player = headers.get('Black', 'Unknown')

        accuracies = [m.get('accuracy', 0) for m in move_analyses if 'accuracy' in m]
        centipawn_losses = [m.get('centipawn_loss', 0) for m in move_analyses if 'centipawn_loss' in m]

        total_moves = len(move_analyses)
        opening_moves = move_analyses[:min(10, total_moves)]
        middlegame_moves = move_analyses[10:min(40, total_moves)] if total_moves > 10 else []
        endgame_moves = move_analyses[40:] if total_moves > 40 else []

        # ---------- Time metrics ----------
        times = [m['time_spent'] for m in move_analyses if m.get('time_spent') is not None]
        has_time = len(times) > 0
        fast_moves = [m for m in move_analyses if m.get('is_fast_move')]
        instant_moves = [m for m in move_analyses if m.get('is_instant_move')]
        fast_crit = [m for m in move_analyses if m.get('fast_on_critical')]

        if has_time:
            avg_time = float(np.mean(times))
            time_std = float(np.std(times))
            time_cv = (time_std / avg_time) if avg_time > 0 else 0.0
            fast_rate = len(fast_moves) / len(move_analyses)
            instant_rate = len(instant_moves) / len(move_analyses)
            fast_crit_rate = len(fast_crit) / len(move_analyses)
        else:
            avg_time = time_std = time_cv = 0.0
            fast_rate = instant_rate = fast_crit_rate = 0.0

        metrics = {
            'game_id': headers.get('Site', 'Unknown'),
            'date': headers.get('Date', 'Unknown'),
            'white': white_player,
            'black': black_player,
            'result': result,
            'time_control': headers.get('TimeControl', ''),
            'time_format': fmt,
            'analyzed_player': analyzed_player,
            'analyzed_side': analyzed_side,
            'total_moves_analyzed': len(move_analyses),
            'total_game_moves': total_moves,

            'overall_accuracy': np.mean(accuracies) if accuracies else 0,
            'opening_accuracy': np.mean([m['accuracy'] for m in opening_moves if 'accuracy' in m]) if opening_moves else 0,
            'middlegame_accuracy': np.mean([m['accuracy'] for m in middlegame_moves if 'accuracy' in m]) if middlegame_moves else 0,
            'endgame_accuracy': np.mean([m['accuracy'] for m in endgame_moves if 'accuracy' in m]) if endgame_moves else 0,

            'engine_match_rate': np.mean([1 if m.get('is_best_move', False) else 0 for m in move_analyses]) if move_analyses else 0,

            'avg_centipawn_loss': np.mean(centipawn_losses) if centipawn_losses else 0,
            'max_centipawn_loss': np.max(centipawn_losses) if centipawn_losses else 0,
            'blunder_count': len([c for c in centipawn_losses if c > 3]),
            'mistake_count': len([c for c in centipawn_losses if 1 < c <= 3]),
            'inaccuracy_count': len([c for c in centipawn_losses if 0.5 < c <= 1]),

            'accuracy_std': np.std(accuracies) if accuracies else 0,
            'centipawn_loss_std': np.std(centipawn_losses) if centipawn_losses else 0,

            # Time metrics
            'has_time_data': has_time,
            'avg_time_per_move': avg_time,
            'time_std': time_std,
            'time_cv': time_cv,
            'fast_move_rate': fast_rate,
            'instant_move_rate': instant_rate,
            'fast_on_critical_rate': fast_crit_rate,
            'fast_on_critical_count': len(fast_crit),

            'suspicion_score': 0
        }

        metrics['time_anomaly_score'] = self.calculate_time_anomaly_score(metrics)
        metrics['suspicion_score'] = self.calculate_suspicion_score(metrics)

        return metrics

    def calculate_time_anomaly_score(self, metrics: Dict) -> float:
        """
        Calculate time-anomaly score (0-1). Returns 0 if no time data.
        Signals: flat timing (low CV), high fast/instant rate, fast on critical moves.
        """
        if not metrics.get('has_time_data'):
            return 0.0

        score = 0.0

        # Flat timing (low coefficient of variation) -> suspicious
        cv = metrics.get('time_cv', 0)
        if cv < 0.2:
            score += 0.35
        elif cv < 0.4:
            score += 0.20
        elif cv < 0.6:
            score += 0.10

        # Fast move rate
        fast_rate = metrics.get('fast_move_rate', 0)
        if fast_rate > 0.8:
            score += 0.25
        elif fast_rate > 0.6:
            score += 0.15
        elif fast_rate > 0.4:
            score += 0.08

        # Instant move rate
        instant_rate = metrics.get('instant_move_rate', 0)
        if instant_rate > 0.5:
            score += 0.20
        elif instant_rate > 0.3:
            score += 0.10

        # Fast on critical (non-obvious) moves — strongest signal
        fast_crit = metrics.get('fast_on_critical_rate', 0)
        if fast_crit > 0.3:
            score += 0.35
        elif fast_crit > 0.15:
            score += 0.20
        elif fast_crit > 0.05:
            score += 0.10

        return min(1.0, score)

    def calculate_suspicion_score(self, metrics: Dict) -> float:
        """
        Calculate suspicion score (0-1). If no time data, normalize over
        the non-time weights so missing clocks don't distort the score.
        """
        weights = {
            'accuracy': 0.20,
            'engine_match': 0.25,
            'blunders': 0.17,
            'consistency': 0.13,
            'phase_performance': 0.10,
            'time_anomaly': 0.15,
        }

        components = {}

        # accuracy
        acc = metrics['overall_accuracy']
        if acc > 95:
            components['accuracy'] = 1.0
        elif acc > 90:
            components['accuracy'] = 0.7
        elif acc > 85:
            components['accuracy'] = 0.4
        elif acc > 80:
            components['accuracy'] = 0.2
        else:
            components['accuracy'] = 0.0

        # engine match
        em = metrics['engine_match_rate']
        if em > 0.8:
            components['engine_match'] = 1.0
        elif em > 0.7:
            components['engine_match'] = 0.7
        elif em > 0.6:
            components['engine_match'] = 0.4
        elif em > 0.5:
            components['engine_match'] = 0.2
        else:
            components['engine_match'] = 0.0

        # blunders
        bc = metrics['blunder_count']
        if bc == 0:
            components['blunders'] = 1.0
        elif bc == 1:
            components['blunders'] = 0.5
        elif bc <= 2:
            components['blunders'] = 0.2
        else:
            components['blunders'] = 0.0

        # consistency
        astd = metrics['accuracy_std']
        if astd < 5:
            components['consistency'] = 1.0
        elif astd < 10:
            components['consistency'] = 0.5
        elif astd < 15:
            components['consistency'] = 0.2
        else:
            components['consistency'] = 0.0

        # phase performance
        if (metrics['opening_accuracy'] > 85 and
            metrics['middlegame_accuracy'] > 85 and
            metrics['endgame_accuracy'] > 85):
            components['phase_performance'] = 1.0
        elif (metrics['opening_accuracy'] > 80 and
              metrics['middlegame_accuracy'] > 80):
            components['phase_performance'] = 0.5
        else:
            components['phase_performance'] = 0.0

        # time anomaly (only if time data present)
        has_time = metrics.get('has_time_data', False)
        if has_time:
            components['time_anomaly'] = metrics.get('time_anomaly_score', 0.0)

        # weighted sum over available components
        used_weight = sum(weights[k] for k in components)
        if used_weight <= 0:
            return 0.0
        weighted = sum(components[k] * weights[k] for k in components)
        return min(1.0, weighted / used_weight)

    def aggregate_results(self, results: List[Dict], filename: str,
                         target_player: str = None, side: str = None) -> Dict[str, Any]:
        """Aggregate results from multiple games."""
        valid_games = [r for r in results if 'error' not in r]

        if not valid_games:
            return {
                'error': 'No valid games found',
                'total_games': len(results)
            }

        suspicion_scores = [g['suspicion_score'] for g in valid_games]
        accuracies = [g['overall_accuracy'] for g in valid_games]
        engine_match_rates = [g['engine_match_rate'] for g in valid_games]

        # Time aggregates
        time_games = [g for g in valid_games if g.get('has_time_data')]
        has_any_time = len(time_games) > 0
        if has_any_time:
            avg_time = float(np.mean([g['avg_time_per_move'] for g in time_games]))
            avg_cv = float(np.mean([g['time_cv'] for g in time_games]))
            avg_fast_rate = float(np.mean([g['fast_move_rate'] for g in time_games]))
            avg_instant_rate = float(np.mean([g['instant_move_rate'] for g in time_games]))
            avg_fast_crit = float(np.mean([g['fast_on_critical_rate'] for g in time_games]))
            avg_time_anomaly = float(np.mean([g['time_anomaly_score'] for g in time_games]))
        else:
            avg_time = avg_cv = avg_fast_rate = avg_instant_rate = 0.0
            avg_fast_crit = avg_time_anomaly = 0.0

        # Build time reasons
        time_reasons = []
        if has_any_time:
            if avg_cv < 0.3:
                time_reasons.append(
                    f"very consistent think time (CV {avg_cv:.2f}) across moves"
                )
            if avg_fast_rate > 0.6:
                time_reasons.append(
                    f"{avg_fast_rate*100:.0f}% of moves played faster than the format threshold"
                )
            if avg_instant_rate > 0.3:
                time_reasons.append(
                    f"{avg_instant_rate*100:.0f}% of moves near-instant"
                )
            if avg_fast_crit > 0.1:
                time_reasons.append(
                    f"fast on {avg_fast_crit*100:.0f}% of non-obvious critical moves"
                )
        time_suspicious = bool(has_any_time and avg_time_anomaly > 0.4)

        flagged_games = []
        for i, game in enumerate(valid_games):
            if game['suspicion_score'] > 0.7:
                flagged_games.append({
                    'game_index': i,
                    'white': game['white'],
                    'black': game['black'],
                    'result': game['result'],
                    'suspicion_score': game['suspicion_score'],
                    'accuracy': game['overall_accuracy'],
                    'engine_match_rate': game['engine_match_rate']
                })

        filter_desc = ""
        if target_player:
            filter_desc = f" (analyzing only {target_player})"
        elif side:
            filter_desc = f" (analyzing only {side} side)"

        return {
            'file_analyzed': filename,
            'filter': filter_desc,
            'target_player': target_player,
            'side_analyzed': side,
            'total_games_in_file': len(results),
            'games_analyzed': len(valid_games),
            'timestamp': datetime.now().isoformat(),

            'average_suspicion_score': np.mean(suspicion_scores),
            'max_suspicion_score': np.max(suspicion_scores),
            'average_accuracy': np.mean(accuracies),
            'average_engine_match': np.mean(engine_match_rates),

            # Time summary
            'has_time_data': has_any_time,
            'average_time_per_move': avg_time,
            'average_time_cv': avg_cv,
            'average_fast_move_rate': avg_fast_rate,
            'average_instant_move_rate': avg_instant_rate,
            'average_fast_on_critical_rate': avg_fast_crit,
            'average_time_anomaly_score': avg_time_anomaly,
            'time_usage_suspicious': time_suspicious,
            'time_usage_reasons': time_reasons,

            'risk_level': self.calculate_risk_level(np.mean(suspicion_scores)),
            'flagged_games': flagged_games,
            'flag_count': len(flagged_games),
            'game_analyses': valid_games
        }

    def calculate_risk_level(self, avg_suspicion: float) -> str:
        """Calculate overall risk level"""
        if avg_suspicion > 0.8:
            return "VERY HIGH"
        elif avg_suspicion > 0.6:
            return "HIGH"
        elif avg_suspicion > 0.4:
            return "MEDIUM"
        elif avg_suspicion > 0.2:
            return "LOW"
        else:
            return "VERY LOW"

    def generate_report(self, analysis: Dict, output_file: str = None) -> str:
        """Generate readable report from analysis."""
        report = []
        report.append("=" * 80)
        report.append("CHESS CHEATING DETECTION REPORT")
        report.append("=" * 80)
        report.append(f"File: {analysis['file_analyzed']}")
        report.append(f"Filter: {analysis['filter']}")
        report.append(f"Date: {analysis['timestamp']}")
        report.append(f"Games in File: {analysis['total_games_in_file']}")
        report.append(f"Games Analyzed: {analysis['games_analyzed']}")
        report.append("")

        report.append("-" * 80)
        report.append("OVERALL ASSESSMENT")
        report.append("-" * 80)
        report.append(f"Risk Level: {analysis['risk_level']}")
        report.append(f"Average Suspicion Score: {analysis['average_suspicion_score']:.2%}")
        report.append(f"Average Accuracy: {analysis['average_accuracy']:.1f}%")
        report.append(f"Average Engine Match Rate: {analysis['average_engine_match']:.1%}")
        report.append("")

        # Time usage section
        report.append("-" * 80)
        report.append("TIME USAGE ANALYSIS")
        report.append("-" * 80)
        if analysis.get('has_time_data'):
            report.append(f"Average time per move: {analysis['average_time_per_move']:.2f}s")
            report.append(f"Time consistency (CV): {analysis['average_time_cv']:.2f}")
            report.append(f"Fast-move rate: {analysis['average_fast_move_rate']:.1%}")
            report.append(f"Instant-move rate: {analysis['average_instant_move_rate']:.1%}")
            report.append(f"Fast on non-obvious critical moves: {analysis['average_fast_on_critical_rate']:.1%}")
            report.append(f"Time anomaly score: {analysis['average_time_anomaly_score']:.2f}")
            if analysis.get('time_usage_suspicious'):
                report.append("Verdict: SUSPICIOUS time usage")
                for reason in analysis.get('time_usage_reasons', []):
                    report.append(f"  - {reason}")
            else:
                report.append("Verdict: Time usage looks normal")
        else:
            report.append("No clock data (%clk) found in PGN — time analysis skipped.")
        report.append("")

        if analysis['flag_count'] > 0:
            report.append("-" * 80)
            report.append(f"SUSPICIOUS GAMES ({analysis['flag_count']})")
            report.append("-" * 80)
            for i, game in enumerate(analysis['flagged_games'][:10], 1):
                report.append(f"\n{i}. Game {game['game_index'] + 1}")
                report.append(f"   Players: {game['white']} vs {game['black']}")
                report.append(f"   Result: {game['result']}")
                report.append(f"   Suspicion Score: {game['suspicion_score']:.2%}")
                report.append(f"   Accuracy: {game['accuracy']:.1f}%")
                report.append(f"   Engine Match Rate: {game['engine_match_rate']:.1%}")
            if len(analysis['flagged_games']) > 10:
                report.append(f"\n... and {len(analysis['flagged_games']) - 10} more suspicious games")

        if analysis['flagged_games']:
            most_suspicious = max(analysis['game_analyses'],
                                 key=lambda x: x['suspicion_score'])
            report.append("")
            report.append("-" * 80)
            report.append("MOST SUSPICIOUS GAME DETAILS")
            report.append("-" * 80)
            report.append(f"Game: {most_suspicious['white']} vs {most_suspicious['black']}")
            report.append(f"Result: {most_suspicious['result']}")
            report.append(f"Analyzed Player: {most_suspicious['analyzed_player']} ({most_suspicious['analyzed_side']})")
            report.append(f"Moves Analyzed: {most_suspicious['total_moves_analyzed']}")
            report.append(f"Time format: {most_suspicious.get('time_format', 'unknown')}")
            report.append(f"\nAccuracy Metrics:")
            report.append(f"  Overall: {most_suspicious['overall_accuracy']:.1f}%")
            report.append(f"  Opening: {most_suspicious['opening_accuracy']:.1f}%")
            report.append(f"  Middlegame: {most_suspicious['middlegame_accuracy']:.1f}%")
            report.append(f"  Endgame: {most_suspicious['endgame_accuracy']:.1f}%")
            report.append(f"\nEngine Correlation:")
            report.append(f"  Best Move Match Rate: {most_suspicious['engine_match_rate']:.1%}")
            report.append(f"\nError Analysis:")
            report.append(f"  Average Centipawn Loss: {most_suspicious['avg_centipawn_loss']:.2f}")
            report.append(f"  Blunders: {most_suspicious['blunder_count']}")
            report.append(f"  Mistakes: {most_suspicious['mistake_count']}")
            report.append(f"  Inaccuracies: {most_suspicious['inaccuracy_count']}")
            if most_suspicious.get('has_time_data'):
                report.append(f"\nTime Analysis:")
                report.append(f"  Avg time/move: {most_suspicious['avg_time_per_move']:.2f}s")
                report.append(f"  Time CV: {most_suspicious['time_cv']:.2f}")
                report.append(f"  Fast-move rate: {most_suspicious['fast_move_rate']:.1%}")
                report.append(f"  Fast on critical: {most_suspicious['fast_on_critical_rate']:.1%}")
                report.append(f"  Time anomaly score: {most_suspicious['time_anomaly_score']:.2f}")

        report.append("")
        report.append("=" * 80)
        report.append("END OF REPORT")
        report.append("=" * 80)

        report_text = "\n".join(report)
        if output_file:
            with open(output_file, 'w') as f:
                f.write(report_text)
            print(f"\nReport saved to: {output_file}")
        return report_text

    def export_json(self, analysis: Dict, output_file: str):
        """Export analysis as JSON"""
        with open(output_file, 'w') as f:
            json.dump(analysis, f, indent=2, default=str)
        print(f"JSON exported to: {output_file}")

    def visualize(self, analysis: Dict, output_file: str = None):
        """Create visualizations of the analysis (9-in-1, incl. time charts)."""
        try:
            import matplotlib.pyplot as plt
            import seaborn as sns

            sns.set_style("whitegrid")
            fig, axes = plt.subplots(3, 3, figsize=(18, 14))

            games = analysis['game_analyses']
            scores = [g['suspicion_score'] for g in games]
            accuracies = [g['overall_accuracy'] for g in games]
            match_rates = [g['engine_match_rate'] for g in games]

            # 1. Suspicion timeline
            game_nums = list(range(1, len(scores) + 1))
            axes[0, 0].plot(game_nums, scores, 'b-o', linewidth=2, markersize=6)
            axes[0, 0].axhline(y=0.7, color='red', linestyle='--', label='High Suspicion')
            axes[0, 0].axhline(y=0.4, color='orange', linestyle='--', label='Medium Suspicion')
            axes[0, 0].set_xlabel('Game Number')
            axes[0, 0].set_ylabel('Suspicion Score')
            axes[0, 0].set_title('Suspicion Score by Game')
            axes[0, 0].legend(fontsize=8)
            axes[0, 0].grid(True, alpha=0.3)
            axes[0, 0].set_ylim(0, 1)

            # 2. Accuracy distribution
            axes[0, 1].hist(accuracies, bins=20, edgecolor='black', alpha=0.7, color='green')
            axes[0, 1].axvline(np.mean(accuracies), color='red', linestyle='--',
                               label=f'Mean: {np.mean(accuracies):.1f}%')
            axes[0, 1].set_xlabel('Accuracy (%)')
            axes[0, 1].set_ylabel('Number of Games')
            axes[0, 1].set_title('Accuracy Distribution')
            axes[0, 1].legend(fontsize=8)
            axes[0, 1].grid(True, alpha=0.3)

            # 3. Accuracy vs engine match
            sc = axes[0, 2].scatter(accuracies, [m * 100 for m in match_rates],
                                    alpha=0.6, s=80, c=scores, cmap='RdYlGn_r',
                                    vmin=0, vmax=1)
            axes[0, 2].set_xlabel('Accuracy (%)')
            axes[0, 2].set_ylabel('Engine Match Rate (%)')
            axes[0, 2].set_title('Accuracy vs Engine Match Rate')
            axes[0, 2].grid(True, alpha=0.3)
            plt.colorbar(sc, ax=axes[0, 2], label='Suspicion Score')

            # 4. Error analysis
            blunders = [g['blunder_count'] for g in games]
            mistakes = [g['mistake_count'] for g in games]
            inaccuracies = [g['inaccuracy_count'] for g in games]
            x = np.arange(len(games))
            w = 0.25
            axes[1, 0].bar(x - w, blunders, w, label='Blunders', alpha=0.7, color='red')
            axes[1, 0].bar(x, mistakes, w, label='Mistakes', alpha=0.7, color='orange')
            axes[1, 0].bar(x + w, inaccuracies, w, label='Inaccuracies', alpha=0.7, color='yellow')
            axes[1, 0].set_xlabel('Game Number')
            axes[1, 0].set_ylabel('Count')
            axes[1, 0].set_title('Error Analysis by Game')
            axes[1, 0].legend(fontsize=8)
            axes[1, 0].grid(True, alpha=0.3, axis='y')

            # 5. Phase performance
            phases = ['Opening', 'Middlegame', 'Endgame']
            phase_data = np.array([[g.get('opening_accuracy', 0),
                                    g.get('middlegame_accuracy', 0),
                                    g.get('endgame_accuracy', 0)] for g in games])
            bp = axes[1, 1].boxplot(phase_data, labels=phases, patch_artist=True)
            for patch, color in zip(bp['boxes'], ['lightblue', 'lightgreen', 'lightcoral']):
                patch.set_facecolor(color)
                patch.set_alpha(0.7)
            axes[1, 1].set_ylabel('Accuracy (%)')
            axes[1, 1].set_title('Performance by Game Phase')
            axes[1, 1].axhline(y=85, color='red', linestyle='--', label='Suspicious Threshold')
            axes[1, 1].legend(fontsize=8)
            axes[1, 1].grid(True, alpha=0.3, axis='y')

            # 6. Risk distribution
            risk_counts = {
                'Very High\n(>80%)': len([g for g in games if g['suspicion_score'] > 0.8]),
                'High\n(60-80%)': len([g for g in games if 0.6 < g['suspicion_score'] <= 0.8]),
                'Medium\n(40-60%)': len([g for g in games if 0.4 < g['suspicion_score'] <= 0.6]),
                'Low\n(≤40%)': len([g for g in games if g['suspicion_score'] <= 0.4]),
            }
            wedges, texts, autotexts = axes[1, 2].pie(
                risk_counts.values(), labels=risk_counts.keys(),
                autopct='%1.1f%%', colors=['darkred', 'red', 'orange', 'green'],
                startangle=90
            )
            for at in autotexts:
                at.set_color('white')
                at.set_fontweight('bold')
            axes[1, 2].set_title('Risk Level Distribution')

            # 7. Moving average
            window = min(5, len(scores))
            if len(scores) >= window:
                moving_avg = np.convolve(scores, np.ones(window) / window, mode='valid')
                axes[2, 0].plot(range(window - 1, len(scores)), moving_avg, 'b-', linewidth=3,
                                label=f'{window}-game moving avg')
                axes[2, 0].plot(scores, 'gray', alpha=0.5, linewidth=1, label='Individual games')
                axes[2, 0].axhline(y=0.7, color='red', linestyle='--')
                axes[2, 0].axhline(y=0.4, color='orange', linestyle='--')
                axes[2, 0].set_xlabel('Game Number')
                axes[2, 0].set_ylabel('Suspicion Score')
                axes[2, 0].set_title('Suspicion Trend (Moving Average)')
                axes[2, 0].legend(fontsize=8)
                axes[2, 0].grid(True, alpha=0.3)
                axes[2, 0].set_ylim(0, 1)

            # 8. NEW: Time per move vs accuracy
            time_games = [g for g in games if g.get('has_time_data')]
            if time_games:
                t_avg = [g['avg_time_per_move'] for g in time_games]
                t_acc = [g['overall_accuracy'] for g in time_games]
                t_scores = [g['suspicion_score'] for g in time_games]
                sc2 = axes[2, 1].scatter(t_avg, t_acc, alpha=0.6, s=80,
                                         c=t_scores, cmap='RdYlGn_r', vmin=0, vmax=1)
                axes[2, 1].set_xlabel('Avg Time per Move (s)')
                axes[2, 1].set_ylabel('Accuracy (%)')
                axes[2, 1].set_title('Time per Move vs Accuracy')
                axes[2, 1].grid(True, alpha=0.3)
                plt.colorbar(sc2, ax=axes[2, 1], label='Suspicion Score')
            else:
                axes[2, 1].text(0.5, 0.5, 'No time data', ha='center', va='center',
                                transform=axes[2, 1].transAxes)
                axes[2, 1].set_title('Time per Move vs Accuracy')

            # 9. NEW: Time distribution + fast-move rate
            if time_games:
                all_times = []
                for g in time_games:
                    all_times.append(g['avg_time_per_move'])
                axes[2, 2].hist(all_times, bins=15, edgecolor='black', alpha=0.7, color='teal')
                axes[2, 2].set_xlabel('Avg Time per Move (s)')
                axes[2, 2].set_ylabel('Number of Games')
                axes[2, 2].set_title('Time Distribution (Avg per Move)')
                axes[2, 2].grid(True, alpha=0.3)
            else:
                axes[2, 2].text(0.5, 0.5, 'No time data', ha='center', va='center',
                                transform=axes[2, 2].transAxes)
                axes[2, 2].set_title('Time Distribution')

            plt.tight_layout()
            if output_file:
                plt.savefig(output_file, dpi=150, bbox_inches='tight')
                print(f"Visualization saved to: {output_file}")
            else:
                plt.show()

        except ImportError:
            print("Matplotlib or seaborn not available. Install with: pip install matplotlib seaborn")
        except Exception as e:
            print(f"Error creating visualization: {e}")
