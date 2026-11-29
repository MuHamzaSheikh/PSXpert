import json

for h in ['5d', '10d', '20d']:
    print(f"=== HORIZON {h} ===")
    with open(f"artifacts/hybrid/evaluation_summary_{h}.json") as f:
        data = json.load(f)
    print("Symbols count:", len(data.get("symbols_evaluated", [])))
    print("\n-- 10 MODELS COMPARISON --")
    print(f"{'Model':<35} | {'Acc (%)':<8} | {'Bal Acc':<8} | {'Macro F1':<8} | {'Brier':<8} | {'ECE':<8} | {'Net Ret (%)':<12} | {'Win Rate':<8}")
    print("-" * 110)
    for name, m in data["model_comparison"].items():
        print(f"{name:<35} | {m.get('accuracy_pct',0):<8.2f} | {m.get('balanced_accuracy_pct',0):<8.2f} | {m.get('macro_f1_pct',0):<8.2f} | {m.get('brier_score',0):<8.4f} | {m.get('ece',0):<8.4f} | {m.get('mean_trade_net_return_pct',0):<12.3f} | {m.get('directional_win_rate_pct',0):<8.2f}")
    
    print("\n-- ABLATION STUDY --")
    print(f"{'Configuration':<38} | {'Acc (%)':<8} | {'Bal Acc':<8} | {'Macro F1':<8} | {'Brier':<8} | {'Net Ret (%)':<12} | {'Win Rate':<8}")
    print("-" * 110)
    for name, m in data["ablation_study"].items():
        print(f"{name:<38} | {m.get('accuracy_pct',0):<8.2f} | {m.get('balanced_accuracy_pct',0):<8.2f} | {m.get('macro_f1_pct',0):<8.2f} | {m.get('brier_score',0):<8.4f} | {m.get('mean_trade_net_return_pct',0):<12.3f} | {m.get('directional_win_rate_pct',0):<8.2f}")
    
    print("\n-- CONVICTION TIERS --")
    print(f"{'Tier':<28} | {'Min Conf':<8} | {'Coverage (%)':<12} | {'Win Rate (%)':<12} | {'Net Ret (%)':<12} | {'Selective Acc (%)':<16} | {'Samples':<8}")
    print("-" * 110)
    for name, t in data["conviction_tiers"].items():
        print(f"{name:<28} | {t.get('min_confidence',0):<8.2f} | {t.get('trade_coverage_pct',0):<12.2f} | {t.get('empirical_win_rate_pct',0):<12.2f} | {t.get('empirical_mean_net_return_pct',0):<12.2f} | {t.get('selective_accuracy_pct',0):<16.2f} | {t.get('sample_size',0):<8}")
    print("\n" + "=" * 50 + "\n")
