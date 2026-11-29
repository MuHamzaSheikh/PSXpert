"""
Execution script to train and evaluate the Hybrid Prediction Architecture on PSX data.
Runs:
- 5d horizon
- 20d horizon
Generates artifacts and JSON summaries.
"""

import logging
import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ml.hybrid.pipeline import HybridPipelineRunner

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

logger = logging.getLogger("train_hybrid_pipeline")

def main():
    logger.info("Initializing Hybrid Pipeline Runner...")
    runner = HybridPipelineRunner(
        lookback_window=30,
        random_seed=42
    )

    # 1. Run 5-day horizon
    logger.info("==================================================")
    logger.info("STARTING EXPERIMENT: 5-DAY HORIZON")
    logger.info("==================================================")
    results_5d = runner.run_training_and_comparison(horizon="5d")
    logger.info("Completed 5-day horizon evaluation successfully.")

    # 2. Run 20-day horizon
    logger.info("==================================================")
    logger.info("STARTING EXPERIMENT: 20-DAY HORIZON")
    logger.info("==================================================")
    results_20d = runner.run_training_and_comparison(horizon="20d")
    logger.info("Completed 20-day horizon evaluation successfully.")

    logger.info("All hybrid training and evaluation runs finished.")

if __name__ == "__main__":
    main()
