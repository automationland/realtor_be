
import sys
import os

# Add backend directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from config import settings as config_settings_module
    print("Found config.settings module via 'from config import settings'")
except ImportError:
    print("Could NOT import 'from config import settings'")

try:
    from config.settings import settings
    print("Found 'settings' object in config.settings")
except ImportError as e:
    print(f"Could NOT import 'settings' object from config.settings: {e}")

try:
    from config.settings import SQL_DATABASE_URL
    print(f"Found SQL_DATABASE_URL: {SQL_DATABASE_URL}")
except ImportError as e:
    print(f"Could NOT import SQL_DATABASE_URL: {e}")
