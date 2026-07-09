"""
Integration tests for the full processing pipeline.
"""

import pytest
import numpy as np
import pandas as pd
from pathlib import Path
import json
import os

# Add src to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from javelin.data.processor import process_csv, process_all_csvs


@pytest.fixture
def reference_results():
    """Load reference results from fixture file."""
    fixture_path = Path(__file__).parent.parent / "fixtures" / "reference_results.json"
    with open(fixture_path, 'r') as f:
        return json.load(f)


@pytest.fixture
def sample_csv_file():
    """Return path to a sample CSV file."""
    csv_dir = Path(__file__).parent.parent.parent / "DataCSV"
    if csv_dir.exists():
        csv_files = list(csv_dir.glob("*.csv"))
        if csv_files:
            return csv_files[0]
    return None


@pytest.fixture
def all_csv_files():
    """Return list of all CSV files."""
    csv_dir = Path(__file__).parent.parent.parent / "DataCSV"
    if csv_dir.exists():
        return list(csv_dir.glob("*.csv"))
    return []


class TestSingleFileProcessing:
    def test_process_single_file(self, sample_csv_file, reference_results):
        """Process a single CSV file and compare with reference."""
        if sample_csv_file is None:
            pytest.skip("No CSV files found in DataCSV/")
        
        result = process_csv(sample_csv_file, use_6dof_range=True)
        
        # Check that result is a dictionary with expected keys
        assert isinstance(result, dict)
        assert "label" in result
        assert "v0" in result
        assert "theta" in result
        assert "range_simple" in result
        assert "range_6dof" in result
        
        # Check that values are within reasonable range of reference
        ref = reference_results["single_file"]
        # Allow 10% tolerance for numerical differences
        assert result["v0"] == pytest.approx(ref["v0"], rel=0.1)
        assert result["theta"] == pytest.approx(ref["theta"], rel=0.1)
        assert result["range_simple"] == pytest.approx(ref["range_simple"], rel=0.1)
        # 6-DOF range may differ more due to different integration settings
        assert result["range_6dof"] == pytest.approx(ref["range_6dof"], rel=0.2)
    
    def test_no_nan_in_result(self, sample_csv_file):
        """Result should not contain NaN values."""
        if sample_csv_file is None:
            pytest.skip("No CSV files found in DataCSV/")
        
        result = process_csv(sample_csv_file, use_6dof_range=False)
        
        for key, value in result.items():
            if isinstance(value, float):
                assert not np.isnan(value), f"NaN found in {key}"
    
    def test_physical_constraints(self, sample_csv_file):
        """Result should satisfy physical constraints."""
        if sample_csv_file is None:
            pytest.skip("No CSV files found in DataCSV/")
        
        result = process_csv(sample_csv_file, use_6dof_range=False)
        
        assert result["v0"] > 0, "Release speed should be positive"
        assert result["theta"] > 0, "Release angle should be positive"
        assert result["theta"] < 90, "Release angle should be less than 90 degrees"
        assert result["release_height"] > 0, "Release height should be positive"
        assert result["range_simple"] > 0, "Range should be positive"


class TestBatchProcessing:
    def test_process_all_files_no_errors(self, all_csv_files):
        """Process all 28 files without errors."""
        if not all_csv_files:
            pytest.skip("No CSV files found in DataCSV/")
        
        results = []
        errors = []
        
        for csv_file in all_csv_files:
            try:
                result = process_csv(csv_file, use_6dof_range=False)  # skip 6-DOF for speed
                results.append(result)
            except Exception as e:
                errors.append((csv_file.name, str(e)))
        
        # Should process all files without errors
        assert len(errors) == 0, f"Errors processing files: {errors}"
        assert len(results) == len(all_csv_files)
    
    def test_statistics_match_reference(self, all_csv_files, reference_results):
        """Summary statistics should match reference within tolerance."""
        if not all_csv_files:
            pytest.skip("No CSV files found in DataCSV/")
        
        # Process a subset for speed (first 5 files)
        subset = all_csv_files[:5]
        results = []
        
        for csv_file in subset:
            try:
                result = process_csv(csv_file, use_6dof_range=False)
                results.append(result)
            except:
                continue
        
        if not results:
            pytest.skip("No files processed successfully")
        
        df = pd.DataFrame(results)
        
        # Check that mean v0 is within reasonable range of overall mean
        # (subset may differ from full set)
        overall_mean_v0 = reference_results["all_athletes"]["mean_v0"]
        subset_mean_v0 = df["v0"].mean()
        
        # Allow 20% tolerance (subset may have different distribution)
        assert subset_mean_v0 == pytest.approx(overall_mean_v0, rel=0.2)
        
        # Check that all v0 values are positive
        assert all(df["v0"] > 0)
        
        # Check that all theta values are positive and less than 90
        assert all(df["theta"] > 0)
        assert all(df["theta"] < 90)


class TestConsistency:
    def test_same_file_same_result(self, sample_csv_file):
        """Processing same file twice should give same result."""
        if sample_csv_file is None:
            pytest.skip("No CSV files found in DataCSV/")
        
        result1 = process_csv(sample_csv_file, use_6dof_range=False)
        result2 = process_csv(sample_csv_file, use_6dof_range=False)
        
        # Results should be identical (deterministic)
        for key in result1:
            if isinstance(result1[key], float):
                assert result1[key] == pytest.approx(result2[key]), \
                    f"Different results for {key}: {result1[key]} vs {result2[key]}"