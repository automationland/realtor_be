#!/usr/bin/env python3
"""
Master test runner - Runs all tests in sequence.

Usage:
    cd backend
    python -m tests.run_all_tests
    python -m tests.run_all_tests --unit      # Only unit tests
    python -m tests.run_all_tests --integration  # Only integration tests
    python -m tests.run_all_tests --quick     # Skip slow tests
"""

import os
import sys
import io
import time
import argparse
import subprocess
from typing import List, Tuple

# Fix encoding for Windows console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Define test modules
UNIT_TESTS = [
    ("DataService", "tests.test_data_service"),
    ("EmbeddingService", "tests.test_embedding_service"),
    ("STM Memory", "tests.test_memory"),
    ("Decision Chain", "tests.test_decision_chain"),
    ("Qdrant Service", "tests.test_khu_vuc"),
    ("Qdrant Queries", "tests.test_qdrant_query"),
]

INTEGRATION_TESTS = [
    ("NLU Chain", "tests.test_nlu_chain"),
    ("Search Flow (E2E)", "tests.test_search_flow"),
]

SLOW_TESTS = [
    "tests.test_nlu_chain",
    "tests.test_search_flow",
]


def run_test_module(name: str, module: str, verbose: bool = False) -> Tuple[bool, float, str]:
    """
    Run a test module and return (passed, duration, output).
    """
    start = time.time()
    
    try:
        result = subprocess.run(
            [sys.executable, "-m", module],
            capture_output=True,
            text=True,
            timeout=120,  # 2 minute timeout
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            encoding='utf-8',
            errors='replace'
        )
        
        duration = time.time() - start
        passed = result.returncode == 0
        
        output = result.stdout + result.stderr if verbose else ""
        
        return passed, duration, output
        
    except subprocess.TimeoutExpired:
        return False, 120, "TIMEOUT"
    except Exception as e:
        return False, 0, str(e)


def print_header(title: str):
    """Print a formatted header."""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_result(name: str, passed: bool, duration: float):
    """Print a test result line."""
    status = "✓ PASS" if passed else "✗ FAIL"
    color_status = f"\033[92m{status}\033[0m" if passed else f"\033[91m{status}\033[0m"
    print(f"  {name:.<40} {color_status} ({duration:.1f}s)")


def main():
    parser = argparse.ArgumentParser(description="Run all tests")
    parser.add_argument("--unit", action="store_true", help="Run only unit tests")
    parser.add_argument("--integration", action="store_true", help="Run only integration tests")
    parser.add_argument("--quick", action="store_true", help="Skip slow tests (NLU, E2E)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Show test output")
    args = parser.parse_args()

    # Determine which tests to run
    tests_to_run: List[Tuple[str, str]] = []
    
    if args.unit:
        tests_to_run = UNIT_TESTS
    elif args.integration:
        tests_to_run = INTEGRATION_TESTS
    else:
        tests_to_run = UNIT_TESTS + INTEGRATION_TESTS
    
    # Filter out slow tests if --quick
    if args.quick:
        tests_to_run = [(name, mod) for name, mod in tests_to_run if mod not in SLOW_TESTS]

    print_header("Real Estate AI Backend - Test Suite")
    print(f"  Tests to run: {len(tests_to_run)}")
    print(f"  Mode: {'Unit' if args.unit else 'Integration' if args.integration else 'All'}")
    if args.quick:
        print("  Quick mode: Skipping slow tests")

    # Run tests
    results = []
    total_start = time.time()
    
    print_header("Running Tests")
    
    for name, module in tests_to_run:
        print(f"\n  Testing {name}...", flush=True)
        passed, duration, output = run_test_module(name, module, args.verbose)
        results.append((name, passed, duration))
        
        if args.verbose and output:
            for line in output.split('\n'):
                if line.strip():
                    print(f"    {line}")
        
        print_result(name, passed, duration)
    
    total_duration = time.time() - total_start

    # Summary
    print_header("Test Summary")
    
    passed_count = sum(1 for _, passed, _ in results if passed)
    failed_count = len(results) - passed_count
    
    print(f"\n  Total tests: {len(results)}")
    print(f"  Passed: {passed_count}")
    print(f"  Failed: {failed_count}")
    print(f"  Duration: {total_duration:.1f}s")
    
    # Show failed tests
    if failed_count > 0:
        print("\n  Failed tests:")
        for name, passed, _ in results:
            if not passed:
                print(f"    - {name}")
    
    print("\n" + "=" * 70)
    
    if failed_count == 0:
        print("  ✓ ALL TESTS PASSED!")
        print("=" * 70 + "\n")
        return 0
    else:
        print(f"  ✗ {failed_count} TEST(S) FAILED")
        print("=" * 70 + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())








