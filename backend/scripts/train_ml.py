import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engines.risk.ml_pipeline import train_and_persist_model


def main() -> None:
    metrics = train_and_persist_model()
    print("Trained WinterShift Experimental Random Forest Model:")
    for k, v in metrics.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
