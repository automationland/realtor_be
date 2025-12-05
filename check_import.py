import sys
import os
sys.path.append(os.getcwd())

try:
    from agents.sales_agent import SalesAgent
    print("Import successful")
except Exception as e:
    print(f"Import failed: {e}")
    import traceback
    traceback.print_exc()
