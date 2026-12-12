"""Generate plots from measured benchmark results."""

import csv
import statistics

from pathlib import Path

import matplotlib.pyplot as plt


RESULTS_DIR = Path("docs/performance")


def load_results(mode):

    path = RESULTS_DIR / f"benchmark_{mode}.csv"

    with path.open(
        encoding="utf-8"
    ) as file:

        return list(csv.DictReader(file))


def average(rows, operation):

    values = [
        float(row["latency_ms"])
        for row in rows
        if row["operation"] == operation
    ]

    return statistics.mean(values)


def plot_comparison(enabled, disabled):

    summary = []

    for operation in ["lookup", "purchase"]:

        with_cache = average(
            enabled, operation
        )

        without_cache = average(
            disabled, operation
        )

        improvement = (
            (without_cache - with_cache)
            / without_cache
        ) * 100

        summary.append({
            "operation": operation,
            "without_cache_ms": without_cache,
            "with_cache_ms": with_cache,
            "improvement_percent": improvement,
        })

        plt.figure(figsize=(7, 5))

        bars = plt.bar(
            ["Without Cache", "With Cache"],
            [without_cache, with_cache],
        )

        plt.bar_label(
            bars,
            fmt="%.3f ms",
            padding=4,
        )

        plt.ylabel("Average Response Time (ms)")

        plt.title(
            f"{operation.capitalize()} Response Time"
        )

        plt.ylim(
            0,
            max(with_cache, without_cache) * 1.2,
        )

        plt.tight_layout()

        plt.savefig(
            RESULTS_DIR / f"{operation}_comparison.png",
            dpi=200,
        )

        plt.close()

        print(operation)

        print(
            "Without cache:",
            round(without_cache, 4),
            "ms",
        )

        print(
            "With cache:",
            round(with_cache, 4),
            "ms",
        )

        print(
            "Improvement:",
            round(improvement, 2),
            "%",
        )

    with (
        RESULTS_DIR / "performance_summary.csv"
    ).open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(summary[0]),
        )

        writer.writeheader()
        writer.writerows(summary)


def plot_consistency():

    path = RESULTS_DIR / "consistency_results.csv"

    with path.open(
        encoding="utf-8"
    ) as file:

        rows = list(csv.DictReader(file))

    names = [
        row["operation"]
        for row in rows
    ]

    values = [
        float(row["latency_ms"])
        for row in rows
    ]

    plt.figure(figsize=(10, 7))

    plt.barh(names, values)

    plt.xlabel("Response Time (ms)")
    plt.title("Cache Consistency Operations")

    plt.tight_layout()

    plt.savefig(
        RESULTS_DIR / "cache_consistency.png",
        dpi=200,
    )

    plt.close()


def main():

    enabled = load_results("enabled")
    disabled = load_results("disabled")

    plot_comparison(enabled, disabled)
    plot_consistency()

    print("Performance plots generated.")


if __name__ == "__main__":
    main()