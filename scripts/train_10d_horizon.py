import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ml.hybrid.pipeline import HybridPipelineRunner

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

def main():
    runner = HybridPipelineRunner(lookback_window=30, random_seed=42)
    print("Running 10-Day Horizon Training and Evaluation...")
    results_10d = runner.run_training_and_comparison(horizon="10d")
    print("10-Day Horizon Complete!")

if __name__ == "__main__":
    main()
