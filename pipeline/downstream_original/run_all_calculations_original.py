import subprocess
import argparse
import os

def run_step(label, command):
    print(f"\n🚀 Running {label}: {' '.join(command)}")
    try:
        subprocess.run(command, check=True)
        print(f"✅ Completed: {label}")
    except subprocess.CalledProcessError as e:
        print(f"❌ Error in {label}: {e}")

def main():
    parser = argparse.ArgumentParser(description="Run all mass balance calculations")
    parser.add_argument("--year", required=True, help="Target year to process, e.g., 2022")
    args = parser.parse_args()

    year = args.year

    print(f"=== 🍅 Starting Full Mass Balance Pipeline for {year} ===")

    # Step 1: Crop & Graded
    run_step(
        "Crop & Graded Mass Balance",
        [
            "python3",
            "calc_Crop_and_Graded/run_mass_balance_v4.py",
            "--year", year
        ]
    )

    # Step 2: Grading
    run_step(
        "Grading Stage",
        [
            "python3",
            "calc_Grading_and_Washing/run_grading.py",
            "--year", year
        ]
    )

    # Step 3: Washing
    run_step("Washing Stage", ["python3", "calc_Grading_and_Washing/run_washing_v2.py", "--year", year])

    # Step 4: Sorting (AgSeed + TSLSeed)
    run_step("Sorting Stage", ["python3", "calc_Sorting/run_sorting_v2.py"])

    # Step 5: Paste Processing
    run_step("Paste Processing Stage", ["python3", "calc_Paste_Processing/run_paste_processing.py"])

    # Step 6: Peeled Processing
    run_step("Peeled Processing Stage", ["python3", "calc_Peeled_Processing/run_peeled_processing.py"])

    print(f"\n🎉 All calculations for {year} completed.")

if __name__ == "__main__":
    main()
