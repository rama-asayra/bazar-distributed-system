"""Analyze cache coordination and post-invalidation lookup latency."""

import csv
import re
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


RESULTS_DIR = Path("docs/performance")


def load_csv(filename):
    with (RESULTS_DIR / filename).open(
        encoding="utf-8"
    ) as file:
        return list(csv.DictReader(file))


def save_csv(filename, rows):
    with (RESULTS_DIR / filename).open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0]),
        )

        writer.writeheader()
        writer.writerows(rows)


def analyze_benchmarks():

    summary = []

    for mode in ("enabled", "disabled"):

        rows = load_csv(f"benchmark_{mode}.csv")

        for operation in ("lookup", "purchase"):

            selected = [
                row for row in rows
                if row["operation"] == operation
            ]

            values = [
                float(row["latency_ms"])
                for row in selected
            ]

            expected = 100 if operation == "lookup" else 20
            assert len(values) == expected

            hits = sum(
                row["cache_status"] == "HIT"
                for row in selected
            )

            misses = sum(
                row["cache_status"] == "MISS"
                for row in selected
            )

            summary.append({
                "cache_mode": mode,
                "operation": operation,
                "requests": len(values),
                "average_ms": round(statistics.mean(values), 4),
                "minimum_ms": round(min(values), 4),
                "maximum_ms": round(max(values), 4),
                "median_ms": round(statistics.median(values), 4),
                "standard_deviation_ms": round(
                    statistics.stdev(values), 4
                ),
                "cache_hits": hits if operation == "lookup" else "N/A",
                "cache_misses": misses if operation == "lookup" and mode == "enabled" else "N/A",
                "hit_ratio_percent": round(
                    hits / len(values) * 100, 2
                ) if operation == "lookup" and mode == "enabled" else "N/A",
            })

    save_csv("detailed_benchmark_summary.csv", summary)

    print("\nDETAILED BENCHMARK SUMMARY")

    for row in summary:
        print(row)


def extract_metrics(filename, book_id, expected):

    content = (RESULTS_DIR / filename).read_text(
        encoding="utf-8-sig"
    )

    invalidation = [
        float(value)
        for value in re.findall(
            rf"CACHE_METRIC operation=invalidate book_id={book_id} latency_ms=([\d.]+)",
            content,
        )
    ]

    release = [
        float(value)
        for value in re.findall(
            rf"CACHE_METRIC operation=release book_id={book_id} latency_ms=([\d.]+)",
            content,
        )
    ]

    assert len(invalidation) == expected
    assert len(release) == expected

    return invalidation, release


def analyze_coordination():

    experiments = [
        ("benchmark", "catalog_enabled.log", 6, 20),
        ("consistency", "catalog_consistency.log", 5, 3),
    ]

    summary = []
    raw_samples = []

    for name, filename, book_id, count in experiments:

        invalidation, release = extract_metrics(
            filename, book_id, count
        )

        for operation, values in (
            ("invalidation", invalidation),
            ("release", release),
        ):

            for index, value in enumerate(values, start=1):

                raw_samples.append({
                    "experiment": name,
                    "operation": operation,
                    "sample_number": index,
                    "latency_ms": value,
                })

        average_invalidation = statistics.mean(invalidation)
        average_release = statistics.mean(release)

        summary.append({
            "experiment": name,
            "invalidation_samples": len(invalidation),
            "release_samples": len(release),
            "average_invalidation_ms": round(
                average_invalidation, 4
            ),
            "average_release_ms": round(
                average_release, 4
            ),
            "average_combined_ms": round(
                average_invalidation + average_release, 4
            ),
        })

    save_csv("cache_coordination_samples.csv", raw_samples)
    save_csv("cache_coordination_summary.csv", summary)

    print("\nCACHE COORDINATION SUMMARY")

    for row in summary:
        print(row)

    labels = ["Purchase benchmark", "Consistency experiment"]

    invalidation = [
        row["average_invalidation_ms"]
        for row in summary
    ]

    release = [
        row["average_release_ms"]
        for row in summary
    ]

    fig, ax = plt.subplots(figsize=(8, 5))

    ax.bar(
        labels,
        invalidation,
        label="Invalidation",
    )

    ax.bar(
        labels,
        release,
        bottom=invalidation,
        label="Release",
    )

    for i, row in enumerate(summary):

        total = row["average_combined_ms"]

        ax.text(
            i,
            total + 0.1,
            f"{total:.4f} ms",
            ha="center",
        )

    ax.set_ylabel("Average latency (ms)")
    ax.set_title("Cache Coordination Overhead")
    ax.set_ylim(
        0,
        max(row["average_combined_ms"] for row in summary) * 1.2,
    )

    ax.legend()

    fig.tight_layout()

    fig.savefig(
        RESULTS_DIR / "cache_coordination_overhead.png",
        dpi=200,
    )

    plt.close(fig)


def analyze_post_invalidation():

    rows = {
        row["operation"]: row
        for row in load_csv("consistency_results.csv")
    }

    scenarios = [
        (
            "Price update",
            "lookup_after_price_update",
            "price_cache_hit",
        ),
        (
            "Stock update",
            "lookup_after_stock_update",
            "stock_cache_hit",
        ),
        (
            "Purchase",
            "lookup_after_purchase",
            "purchase_cache_hit",
        ),
    ]

    summary = []

    for name, miss_key, hit_key in scenarios:

        assert rows[miss_key]["cache_status"] == "MISS"
        assert rows[hit_key]["cache_status"] == "HIT"

        miss = float(rows[miss_key]["latency_ms"])
        hit = float(rows[hit_key]["latency_ms"])

        summary.append({
            "scenario": name,
            "miss_latency_ms": miss,
            "hit_latency_ms": hit,
            "latency_reduction_ms": round(miss - hit, 4),
            "latency_reduction_percent": round(
                (miss - hit) / miss * 100, 2
            ),
        })

    save_csv("post_invalidation_summary.csv", summary)

    print("\nPOST-INVALIDATION SUMMARY")

    for row in summary:
        print(row)

    average_miss = statistics.mean(
        row["miss_latency_ms"]
        for row in summary
    )

    average_hit = statistics.mean(
        row["hit_latency_ms"]
        for row in summary
    )

    print(f"Average post-invalidation MISS: {average_miss:.4f} ms")
    print(f"Average subsequent HIT: {average_hit:.4f} ms")

    print(
        "Average latency reduction:",
        round(
            (average_miss - average_hit) / average_miss * 100,
            2,
        ),
        "%",
    )

    positions = list(range(len(summary)))
    width = 0.35

    fig, ax = plt.subplots(figsize=(8, 5))

    misses = ax.bar(
        [x - width / 2 for x in positions],
        [row["miss_latency_ms"] for row in summary],
        width,
        label="First lookup: MISS",
    )

    hits = ax.bar(
        [x + width / 2 for x in positions],
        [row["hit_latency_ms"] for row in summary],
        width,
        label="Next lookup: HIT",
    )

    ax.bar_label(misses, fmt="%.2f", padding=3)
    ax.bar_label(hits, fmt="%.2f", padding=3)

    ax.set_xticks(
        positions,
        [row["scenario"] for row in summary],
    )

    ax.set_ylabel("Response time (ms)")
    ax.set_title("Lookup Latency After Cache Invalidation")

    ax.set_ylim(
        0,
        max(row["miss_latency_ms"] for row in summary) * 1.2,
    )

    ax.legend()

    fig.tight_layout()

    fig.savefig(
        RESULTS_DIR / "post_invalidation_comparison.png",
        dpi=200,
    )

    plt.close(fig)


def main():

    analyze_benchmarks()
    analyze_coordination()
    analyze_post_invalidation()

    print("\nALL ADDITIONAL PERFORMANCE ANALYSES COMPLETED")


if __name__ == "__main__":
    main()
