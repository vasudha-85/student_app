"""
Student Data Loader
Loads and caches student information from Excel file
Maps server IDs to student records
"""
import pandas as pd
import os
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)

class StudentDataLoader:
    """Load and cache student data from Excel file"""
    
    def __init__(self, excel_file: str = "students.xlsx"):
        self.excel_file = excel_file
        self.students_cache: Dict[int, dict] = {}
        self.load_students()
    
    def load_students(self):
        """Load student data from Excel file into memory cache"""
        try:
            if not os.path.exists(self.excel_file):
                print(f"❌ Excel file not found: {self.excel_file}")
                return
            
            # Read Excel file
            df = pd.read_excel(self.excel_file, sheet_name='Students')
            
            # Convert to dictionary cache with id as key
            self.students_cache = {}
            for _, row in df.iterrows():
                student_id = int(row['id'])
                self.students_cache[student_id] = {
                    'id': student_id,
                    'name': str(row['name']),
                    'roll': str(row['roll']),
                    'class': str(row['class']),
                    'section': str(row['section']),
                    'mobile': str(row['mobile'])
                }
            
            print(f"✅ Loaded {len(self.students_cache)} students from {self.excel_file}")
            print(f"📋 Student IDs: {sorted(self.students_cache.keys())}")
            
        except Exception as e:
            print(f"❌ Error loading students from Excel: {e}")
            self.students_cache = {}
    
    def get_student(self, server_id: int) -> Optional[dict]:
        """
        Get student data by server ID
        
        Args:
            server_id: Server ID from ESP32 (e.g., 1, 2, 3)
        
        Returns:
            Student dict or None if not found
        """
        student = self.students_cache.get(server_id)
        if student is None:
            print(f"⚠️ No student found for Server ID: {server_id}")
        return student
    
    def reload(self):
        """Reload student data from Excel file"""
        print("🔄 Reloading student data from Excel...")
        self.load_students()
    
    def get_all_students(self) -> Dict[int, dict]:
        """Get all cached students"""
        return self.students_cache.copy()
    
    def student_count(self) -> int:
        """Get total number of students loaded"""
        return len(self.students_cache)


# Global instance
_student_loader = None

def get_student_loader(excel_file: str = "students.xlsx") -> StudentDataLoader:
    """Get or create global student loader instance"""
    global _student_loader
    if _student_loader is None:
        _student_loader = StudentDataLoader(excel_file)
    return _student_loader


def reload_student_data():
    """Reload student data from Excel file"""
    global _student_loader
    if _student_loader:
        _student_loader.reload()
