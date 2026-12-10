from pathlib import Path
from datetime import date

# Reproducibility 
RANDOM_SEED = 42

# Product directories
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"

# Simulation mode
PILOT_MODE = True

if PILOT_MODE:
    NUM_PRODUCTS = 100
    NUM_SUPPLIERS = 15
    NUM_CUSTOMERS = 200
    NUM_WAREHOUSES = 3

    START_DATE = date(2023, 1, 1)
    END_DATE = date(2023, 3 , 31)

else:
    NUM_PRODUCTS = 3000
    NUM_SUPPLIERS = 150
    NUM_CUSTOMERS = 5000
    NUM_WAREHOUSES = 3


    START_DATE = date(2023, 1, 1)
    END_DATE = date(2025, 12, 31)


# Business Settings
BASE_CURRENCY = "KES"

# Create data directories if they do not exist
RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    print("Configuration loaded successfully.")
    print(f"Pilot mode: {PILOT_MODE}")
    print(f"Products: {NUM_PRODUCTS}")
    print(f"Suppliers: {NUM_SUPPLIERS}")
    print(f"Customers: {NUM_CUSTOMERS}")
    print(f"Warehouses: {NUM_WAREHOUSES}")
    print(f"Period: {START_DATE} to {END_DATE}")
