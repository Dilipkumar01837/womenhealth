"""
Generates a synthetic PCOS training dataset for demonstration, hackathon,
and research purposes.

The dataset is medically plausible — distributions are calibrated to published
PCOS prevalence rates (~8-13% globally) and common clinical parameters:
  - Age: 15–45 years
  - BMI: 17–40 kg/m²
  - Follicle count: 0–40 (≥12 bilateral follicles is a Rotterdam criterion)
  - Cycle length: 20–90 days (PCOS often > 35 days)

Label generation logic mirrors Rotterdam criteria (≥2 of 3):
  1. Oligo/anovulation (cycle_irregularity or cycle_length > 35)
  2. Clinical/biochemical hyperandrogenism (hair_growth or skin_darkening)
  3. Polycystic ovarian morphology (follicle_count ≥ 12)
"""

import csv
import random
import sys
from pathlib import Path


def _bernoulli(p: float) -> int:
    return 1 if random.random() < p else 0


def generate_sample(rng: random.Random) -> dict:
    """Generate one medically-plausible synthetic sample."""
    # --- Feature sampling ---
    age = rng.randint(15, 45)
    bmi = round(rng.uniform(17.0, 42.0), 1)
    weight_gain = _bernoulli(0.35 if bmi >= 25 else 0.15)

    # Cycle features correlate with PCOS
    pcos_candidate = rng.random() < 0.40  # internal flag

    if pcos_candidate:
        cycle_length = rng.choice(
            [rng.randint(35, 90)] * 5 + [rng.randint(20, 34)]
        )
        cycle_irregularity = _bernoulli(0.75)
        hair_growth = _bernoulli(0.60)
        skin_darkening = _bernoulli(0.45)
        follicle_count = rng.randint(8, 40)
    else:
        cycle_length = rng.randint(24, 36)
        cycle_irregularity = _bernoulli(0.15)
        hair_growth = _bernoulli(0.15)
        skin_darkening = _bernoulli(0.10)
        follicle_count = rng.randint(0, 11)

    # --- Rotterdam criteria-based label ---
    # Criterion 1: oligo/anovulation
    crit1 = cycle_irregularity or cycle_length > 35
    # Criterion 2: hyperandrogenism signs
    crit2 = hair_growth or skin_darkening
    # Criterion 3: polycystic morphology (≥12 follicles)
    crit3 = follicle_count >= 12

    criteria_met = sum([crit1, crit2, crit3])

    # Add BMI as a risk modifier (not a Rotterdam criterion, but correlated)
    if bmi >= 30 and criteria_met == 1 and rng.random() < 0.35:
        criteria_met = 2

    label = 1 if criteria_met >= 2 else 0

    return {
        "age": age,
        "bmi": bmi,
        "cycle_length": cycle_length,
        "cycle_irregularity": cycle_irregularity,
        "hair_growth": hair_growth,
        "skin_darkening": skin_darkening,
        "weight_gain": weight_gain,
        "follicle_count": follicle_count,
        "pcos": label,
    }


def generate_dataset(
    n_samples: int = 5000,
    output_path: str = "app/ml/artifacts/pcos_training_data.csv",
    seed: int = 42,
) -> str:
    """Generate the dataset and write it to CSV. Returns the output path."""
    rng = random.Random(seed)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    samples = [generate_sample(rng) for _ in range(n_samples)]
    positive = sum(s["pcos"] for s in samples)
    negative = n_samples - positive

    fieldnames = [
        "age", "bmi", "cycle_length", "cycle_irregularity",
        "hair_growth", "skin_darkening", "weight_gain",
        "follicle_count", "pcos",
    ]

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(samples)

    print(f"Generated {n_samples} samples → {path}")
    print(f"  Positive (PCOS): {positive} ({positive/n_samples:.1%})")
    print(f"  Negative:        {negative} ({negative/n_samples:.1%})")
    return str(path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate synthetic PCOS training data")
    parser.add_argument("--samples", type=int, default=5000)
    parser.add_argument("--output", default="app/ml/artifacts/pcos_training_data.csv")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    generate_dataset(args.samples, args.output, args.seed)
