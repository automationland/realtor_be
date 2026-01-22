
import os
import sys
from sqlalchemy import create_engine, text

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config.settings import DATABASE_URL

def check_data():
    url = DATABASE_URL
    # Ensure sync driver
    if "+asyncpg" in url:
        display_url = url.replace("+asyncpg", "+psycopg2")
        connect_url = display_url
    elif "postgresql://" in url and "+" not in url:
        display_url = url
        connect_url = url
    else:
        display_url = url
        connect_url = url

    # Extract info for display
    try:
        # crude parsing
        parts = display_url.split("@")
        if len(parts) > 1:
            host_db = parts[1]
            user_pass = parts[0].split("//")[1]
            user = user_pass.split(":")[0]
            print(f"Database Config:")
            print(f"  - Host/Port/DB: {host_db}")
            print(f"  - User: {user}")
            print(f"  - Driver: {display_url.split(':')[0]}")
        else:
             print(f"Database URL: {display_url}")
    except:
        print(f"Database URL: {display_url}")

    print("-" * 30)
    print(f"Connecting to database...")
    
    try:
        engine = create_engine(connect_url)
        with engine.connect() as conn:
            # Check apartments count
            result = conn.execute(text("SELECT COUNT(*) FROM apartments"))
            count = result.scalar()
            print(f"Table 'apartments': {count} records found.")
            
            if count > 0:
                print("✅ Data exists in database.")
                # Show sample
                sample = conn.execute(text("SELECT id, ma_can, du_an, gia_ban FROM apartments LIMIT 3")).fetchall()
                print("Sample data:")
                for row in sample:
                    print(f"  - {row}")
            else:
                print("❌ No data in 'apartments' table.")
            
            # Check users
            user_count = conn.execute(text("SELECT COUNT(*) FROM users")).scalar()
            print(f"Table 'users': {user_count} records found.")

    except Exception as e:
        print(f"Error connecting or querying: {e}")

if __name__ == "__main__":
    check_data()
