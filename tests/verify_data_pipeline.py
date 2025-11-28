import sys
import os
import pandas as pd
import asyncio
from pathlib import Path

# Add backend to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from services.data_service import DataService
from services.qdrant_service import QdrantService

async def main():
    print("🚀 Starting Data Pipeline Verification")
    
    # 1. Create Dummy Excel
    data = {
        'STT': [1, 2, 3],
        'Mã căn': ['S1.05.12', 'S2.10.05', 'S3.20.01'],
        'Tòa': ['S1', 'S2', 'S3'],
        'Tầng': [5, 10, 20],
        'Loại phòng': ['2PN', '3PN', '1PN'],
        'Diện tích': [70.5, 95.0, 45.2],
        'Giá bán': [3500, 5200, 2100], # Triệu
        'Hướng': ['Đông Nam', 'Tây Bắc', 'Nam']
    }
    
    df = pd.DataFrame(data)
    excel_path = "test_data.xlsx"
    df.to_excel(excel_path, index=False)
    print(f"✅ Created dummy Excel: {excel_path}")
    
    try:
        # 2. Process Excel -> JSON
        print("\n📊 Processing Excel...")
        data_service = DataService(upload_dir="test_upload")
        
        with open(excel_path, "rb") as f:
            content = f.read()
            
        result = data_service.process_excel_upload(content, "test_data.xlsx")
        
        if result['error']:
            print(f"❌ Processing failed: {result['error']}")
            return
            
        json_path = result['json_file']
        print(f"✅ Converted to JSON: {json_path}")
        print(f"   Records: {result['total_records']}")
        
        # 3. Upload to Qdrant
        print("\n☁️ Uploading to Qdrant...")
        qdrant_service = QdrantService()
        collection_name = "test_real_estate"
        
        # Clean up old test collection
        try:
            qdrant_service.delete_collection(collection_name)
            print(f"   Deleted old collection '{collection_name}'")
        except:
            pass
            
        upload_result = qdrant_service.upload_from_json(
            json_path=json_path,
            collection_name=collection_name
        )
        
        if not upload_result['success']:
            print(f"❌ Upload failed: {upload_result['error']}")
            return
            
        print(f"✅ Uploaded to Qdrant: {upload_result['uploaded']} records")
        
        # 4. Verify Search
        print("\n🔍 Verifying Search...")
        # Give Qdrant a moment to index
        await asyncio.sleep(2)
        
        # Search for "2 phòng ngủ hướng Đông Nam"
        # We need to manually encode query since we are bypassing the agent
        from services.embedding_service import get_embedding_service
        embed_service = get_embedding_service()
        query_vec = embed_service.encode("căn 2 phòng ngủ hướng đông nam")[0].tolist()
        
        search_results = qdrant_service.search(
            collection_name=collection_name,
            query_vector=query_vec,
            limit=1
        )
        
        if search_results:
            top_hit = search_results[0]
            print(f"✅ Search successful! Top hit: {top_hit.payload.get('ma_can')}")
            print(f"   Score: {top_hit.score}")
            print(f"   Payload: {top_hit.payload}")
        else:
            print("❌ Search returned no results")
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        # Cleanup
        if os.path.exists(excel_path):
            os.remove(excel_path)
        # Keep upload dir for inspection if needed, or clean it up
        # import shutil
        # shutil.rmtree("test_upload")

if __name__ == "__main__":
    asyncio.run(main())
