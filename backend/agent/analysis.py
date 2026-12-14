
import statistics


TARGET_CURRENCY = "INR"

PERIOD_TO_ANNUAL = {
    "annual": 1,
    "yearly": 1,
    "annually": 1,
    "per year": 1,
    "year": 1,
    "monthly": 12,
    "per month": 12,
    "month": 12,
    "weekly": 52,
    "per week": 52,
    "week": 52,
    "daily": 260,
    "per day": 260,
    "day": 260,
}


def normalize_period(period):
    if not isinstance(period, str):
        return None

    value = period.strip().lower()

    aliases = {
        "pa": "annual",
        "p.a.": "annual",
        "per annum": "annual",
        "annum": "annual",
        "yearly": "annual",
        "annually": "annual",
        "per year": "annual",
        "per month": "monthly",
        "per week": "weekly",
        "per day": "daily",
    }

    return aliases.get(value, value)


def parse_salary_value(value):
    """Convert a numeric salary value or numeric string into a float."""

    if isinstance(value, bool) or value is None:
        return None

    try:
        number = float(value)
    except (TypeError, ValueError):
        return None

    if number <= 0:
        return None

    return number


def valid_salary_range(minimum, maximum):
    if minimum is None or maximum is None:
        return False

    return maximum >= minimum


def parse_predicted(value):
    """Handle boolean, numeric and string prediction flags."""

    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes"}

    return bool(value)


def calculate_salary_statistics(salaries):
    """Calculate median and middle 50% range from salary midpoints."""

    if not salaries:
        return None

    salaries = sorted(salaries)
    median = statistics.median(salaries)

    if len(salaries) >= 2:
        quartiles = statistics.quantiles(salaries, n=4)
        q1, q3 = quartiles[0], quartiles[2]
    else:
        q1 = q3 = salaries[0]

    return {
        "median_salary": round(median),
        "middle_50_percent": {
            "minimum": round(q1),
            "maximum": round(q3),
        },
    }


def analyze_salary(jobs):
    """
    Analyze INR salary data without inventing missing pay periods.

    All valid INR salary values are included in reported statistics.
    Salaries with unknown periods are labelled as period-unspecified.
    Only salaries with recognized periods are annualized.
    Predicted and non-predicted salaries are kept separate.
    """

    total_jobs = len(jobs)

    reported_disclosed = []
    reported_predicted = []

    annual_disclosed = []
    annual_predicted = []

    unknown_period_count = 0
    unsupported_currency_count = 0
    invalid_salary_count = 0
    missing_salary_count = 0

    period_counts = {}

    for job in jobs:
        raw_minimum = job.get("salary_min")
        raw_maximum = job.get("salary_max")

        if raw_minimum is None or raw_maximum is None:
            missing_salary_count += 1
            continue

        minimum = parse_salary_value(raw_minimum)
        maximum = parse_salary_value(raw_maximum)

        if not valid_salary_range(minimum, maximum):
            invalid_salary_count += 1
            continue

        currency = str(
            job.get("salary_currency") or ""
        ).strip().upper()

        if currency != TARGET_CURRENCY:
            unsupported_currency_count += 1
            continue

        midpoint = (minimum + maximum) / 2
        is_predicted = parse_predicted(
            job.get("salary_is_predicted", False)
        )

        # Keep the original reported value, even when its period is unknown.
        if is_predicted:
            reported_predicted.append(midpoint)
        else:
            reported_disclosed.append(midpoint)

        period = normalize_period(job.get("salary_period"))

        if period not in PERIOD_TO_ANNUAL:
            unknown_period_count += 1
            continue

        factor = PERIOD_TO_ANNUAL[period]
        annual_midpoint = midpoint * factor

        if is_predicted:
            annual_predicted.append(annual_midpoint)
        else:
            annual_disclosed.append(annual_midpoint)

        period_counts[period] = period_counts.get(period, 0) + 1

    # Statistics using all valid reported INR salary values.
    all_reported = reported_disclosed + reported_predicted

    reported_disclosed_stats = calculate_salary_statistics(
        reported_disclosed
    )
    reported_predicted_stats = calculate_salary_statistics(
        reported_predicted
    )
    reported_combined_stats = calculate_salary_statistics(
        all_reported
    )

    # Statistics using only salaries with a recognized pay period,
    # converted to annual values.
    all_annual = annual_disclosed + annual_predicted

    annual_disclosed_stats = calculate_salary_statistics(
        annual_disclosed
    )
    annual_predicted_stats = calculate_salary_statistics(
        annual_predicted
    )
    annual_combined_stats = calculate_salary_statistics(
        all_annual
    )

    reported_count = len(all_reported)
    annual_count = len(all_annual)

    result = {
        "total_postings": total_jobs,
        "currency": TARGET_CURRENCY,

        # Reported values: pay period may be unknown.
        "reported_salary_postings": reported_count,
        "reported_disclosed_salary_postings": len(reported_disclosed),
        "reported_predicted_salary_postings": len(reported_predicted),
        "reported_salary_statistics": reported_combined_stats,
        "reported_disclosed_salary_statistics": reported_disclosed_stats,
        "reported_predicted_salary_statistics": reported_predicted_stats,
        "reported_salary_period": (
            "not specified; values are shown as returned by Adzuna"
        ),
        "salary_disclosure_percentage": (
            round(reported_count / total_jobs * 100, 1)
            if total_jobs else 0
        ),

        # Annual values: only recognized periods are included.
        "postings_with_salary": annual_count,
        "disclosed_salary_postings": len(annual_disclosed),
        "predicted_salary_postings": len(annual_predicted),
        "annual_salary_statistics": annual_combined_stats,
        "disclosed_salary_statistics": annual_disclosed_stats,
        "predicted_salary_statistics": annual_predicted_stats,
        "annual_salary_coverage_percentage": (
            round(annual_count / total_jobs * 100, 1)
            if total_jobs else 0
        ),
        "period": "annual",
        "period_counts": period_counts,

        # Data quality counts.
        "unknown_period_postings": unknown_period_count,
        "unsupported_currency_postings": unsupported_currency_count,
        "invalid_salary_postings": invalid_salary_count,
        "missing_salary_postings": missing_salary_count,
    }

    # Preserve legacy fields for existing report code.
    # These fields remain annual-only and must not be populated
    # using salaries whose pay period is unknown.
    if annual_disclosed_stats:
        result["median_salary"] = annual_disclosed_stats["median_salary"]
        result["middle_50_percent"] = (
            annual_disclosed_stats["middle_50_percent"]
        )
        result["salary_data_type"] = "disclosed"

    elif annual_predicted_stats:
        result["median_salary"] = annual_predicted_stats["median_salary"]
        result["middle_50_percent"] = (
            annual_predicted_stats["middle_50_percent"]
        )
        result["salary_data_type"] = "predicted_only"

    else:
        result["median_salary"] = None
        result["middle_50_percent"] = None
        result["salary_data_type"] = "unavailable"

    return result
