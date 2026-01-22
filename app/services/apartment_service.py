"""
Apartment Service - Handle apartment data operations with PostgreSQL
"""
import json
import logging
from typing import Dict, Any, List, Optional
from sqlalchemy import or_

from app.core.database import SessionLocal
from app.models.apartment import Apartment

logger = logging.getLogger("apartment_service")
logger.setLevel(logging.INFO)


class ApartmentService:
    """Service for managing apartment data in PostgreSQL"""

    def import_from_json(self, json_path: str) -> Dict[str, Any]:
        """
        Import apartment data from JSON file to PostgreSQL
        
        Args:
            json_path: Path to JSON file
            
        Returns:
            Dict with success status and statistics
        """
        try:
            # Load JSON data
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if 'data' not in data or not isinstance(data['data'], list):
                raise ValueError("Invalid JSON structure: missing 'data' array")
            
            records = data['data']
            batch_id = data.get('batch_id')
            source_file = data.get('source_file')
            
            logger.info(f"Importing {len(records)} records from {json_path}")
            
            # Create database session
            db = SessionLocal()
            
            try:
                # 1. Collect all ma_cans from the input records
                ma_cans = list(set(record.get('ma_can') for record in records if record.get('ma_can')))
                
                # 2. Bulk fetch existing apartments
                existing_apartments = []
                # Process in chunks to avoid overwhelming the query IN clause
                chunk_size = 1000
                for i in range(0, len(ma_cans), chunk_size):
                    chunk = ma_cans[i:i + chunk_size]
                    if chunk:
                        existing_apartments.extend(
                            db.query(Apartment).filter(Apartment.ma_can.in_(chunk)).all()
                        )
                
                # 3. Create a map for quick lookup: ma_can -> Apartment object
                apartment_map = {appt.ma_can: appt for appt in existing_apartments}
                
                inserted = 0
                updated = 0
                skipped = 0
                
                for record in records:
                    ma_can = record.get('ma_can')
                    
                    if not ma_can:
                        skipped += 1
                        continue
                    
                    # Check against our local map (which includes DB existing AND newly added in this batch)
                    existing = apartment_map.get(ma_can)
                    
                    # Metadata fields to update
                    meta_fields = {
                         'original_data': record,
                         'batch_id': batch_id,
                         'source_file': source_file,
                         # Ensure these fields are updated if they exist in record
                         'ngay_update': record.get('ngay_update')
                    }

                    if existing:
                        # Update existing record
                        for key, value in record.items():
                            if hasattr(existing, key) and key not in ['id', '_id']:
                                # Only update if value is not None? Or overwrite? 
                                # Current logic overwrites everything including potentially clearing data if None?
                                # Original code: setattr(existing, key, value) 
                                setattr(existing, key, value)
                        
                        # Explicitly update metadata
                        for k, v in meta_fields.items():
                             if v is not None:
                                 setattr(existing, k, v)
                        
                        updated += 1
                    else:
                        # Create new apartment
                        apartment_data = {
                            'ma_can': ma_can,
                            'toa': record.get('toa'),
                            'tang': record.get('tang'),
                            'can': record.get('can'),
                            'khu_vuc': record.get('khu_vuc'),
                            'du_an': record.get('du_an'),
                            'so_phong_ngu': record.get('so_phong_ngu'),
                            'so_phong_wc': record.get('so_phong_wc'),
                            'dien_tich': record.get('dien_tich'),
                            'dien_tich_tim_tuong': record.get('dien_tich_tim_tuong'),
                            'huong': record.get('huong'),
                            'view': record.get('view'),
                            'gia_ban': record.get('gia_ban'),
                            'gia_thue': record.get('gia_thue'),
                            'gia_net': record.get('gia_net'),
                            'gia_bao_khach': record.get('gia_bao_khach'),
                            'tinh_trang': record.get('tinh_trang'),
                            'nhu_cau': record.get('nhu_cau'),
                            'noi_that': record.get('noi_that'),
                            'khach_hang': record.get('khach_hang'),
                            'dien_thoai': record.get('dien_thoai'),
                            'email': record.get('email'),
                            'ghi_chu': record.get('ghi_chu'),
                            'ngay_update': record.get('ngay_update'),
                            'original_data': record,
                            'batch_id': batch_id,
                            'source_file': source_file
                        }
                        
                        new_apartment = Apartment(**apartment_data)
                        db.add(new_apartment)
                        
                        # Add to map so subsequent duplicates in this loop find it!
                        apartment_map[ma_can] = new_apartment
                        inserted += 1
                
                # Commit all changes
                db.commit()
                
                logger.info(f"Import completed: {inserted} inserted, {updated} updated, {skipped} skipped")
                
                return {
                    'success': True,
                    'total_records': len(records),
                    'inserted': inserted,
                    'updated': updated,
                    'skipped': skipped,
                    'source_file': source_file
                }
                
            except Exception as e:
                db.rollback()
                logger.error(f"Error during import: {e}", exc_info=True)
                raise
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error importing from JSON: {e}", exc_info=True)
            return {
                'success': False,
                'error': str(e)
            }

    def search_apartments(
        self,
        khu_vuc: Optional[str] = None,
        so_phong_ngu: Optional[int] = None,
        gia_ban_max: Optional[int] = None,
        gia_ban_min: Optional[int] = None,
        dien_tich_min: Optional[float] = None,
        nhu_cau: Optional[str] = None,
        du_an: Optional[str] = None,
        limit: int = 10
    ) -> List[Apartment]:
        """
        Search apartments with filters
        
        Args:
            khu_vuc: Khu vực/Quận
            so_phong_ngu: Số phòng ngủ
            gia_ban_max: Giá bán tối đa (VND)
            gia_ban_min: Giá bán tối thiểu (VND)
            dien_tich_min: Diện tích tối thiểu (m2)
            nhu_cau: Nhu cầu (Bán/Thuê)
            du_an: Tên dự án
            limit: Số lượng kết quả tối đa
            
        Returns:
            List of Apartment objects
        """
        db = SessionLocal()
        
        try:
            query = db.query(Apartment)
            
            # Apply filters
            if khu_vuc:
                query = query.filter(Apartment.khu_vuc.ilike(f"%{khu_vuc}%"))
            
            if so_phong_ngu is not None:
                query = query.filter(Apartment.so_phong_ngu == so_phong_ngu)
            
            if gia_ban_max is not None:
                query = query.filter(
                    or_(
                        Apartment.gia_ban <= gia_ban_max,
                        Apartment.gia_ban.is_(None)
                    )
                )
            
            if gia_ban_min is not None:
                query = query.filter(Apartment.gia_ban >= gia_ban_min)
            
            if dien_tich_min is not None:
                query = query.filter(Apartment.dien_tich >= dien_tich_min)
            
            if nhu_cau:
                query = query.filter(Apartment.nhu_cau.ilike(f"%{nhu_cau}%"))
            
            if du_an:
                query = query.filter(Apartment.du_an.ilike(f"%{du_an}%"))
            
            # Order by price (nulls last)
            query = query.order_by(Apartment.gia_ban.asc().nullslast())
            
            # Limit results
            results = query.limit(limit).all()
            
            return results
            
        finally:
            db.close()

    def get_apartment_by_ma_can(self, ma_can: str) -> Optional[Apartment]:
        """Get apartment by ma_can"""
        db = SessionLocal()
        try:
            return db.query(Apartment).filter(Apartment.ma_can == ma_can).first()
        finally:
            db.close()

    def count_apartments(self) -> int:
        """Count total apartments in database"""
        db = SessionLocal()
        try:
            return db.query(Apartment).count()
        finally:
            db.close()


# Singleton instance
apartment_service = ApartmentService()


def get_apartment_service() -> ApartmentService:
    """Get apartment service instance"""
    return apartment_service
