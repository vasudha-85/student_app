"""
Create sample students Excel file with student data
Each server ID maps to a student record
"""
import openpyxl
from openpyxl import Workbook

# Sample student data
students_data = [
    {"id": 1, "name": "Rajesh Kumar", "roll": "CS101", "class": "10", "section": "A", "mobile": "9876543210"},
    {"id": 2, "name": "Priya Sharma", "roll": "CS102", "class": "10", "section": "A", "mobile": "9876543211"},
    {"id": 3, "name": "Amit Patel", "roll": "CS103", "class": "10", "section": "B", "mobile": "9876543212"},
    {"id": 4, "name": "Sneha Reddy", "roll": "CS104", "class": "10", "section": "B", "mobile": "9876543213"},
    {"id": 5, "name": "Vikram Singh", "roll": "CS105", "class": "10", "section": "A", "mobile": "9876543214"},
    {"id": 6, "name": "Ananya Desai", "roll": "CS106", "class": "9", "section": "C", "mobile": "9876543215"},
    {"id": 7, "name": "Karthik Krishnan", "roll": "CS107", "class": "9", "section": "C", "mobile": "9876543216"},
    {"id": 8, "name": "Meera Nair", "roll": "CS108", "class": "11", "section": "A", "mobile": "9876543217"},
    {"id": 9, "name": "Rohan Gupta", "roll": "CS109", "class": "11", "section": "B", "mobile": "9876543218"},
    {"id": 10, "name": "Divya Iyer", "roll": "CS110", "class": "11", "section": "B", "mobile": "9876543219"},
]

# Create workbook
wb = Workbook()
ws = wb.active
ws.title = "Students"

# Add headers
headers = ["id", "name", "roll", "class", "section", "mobile"]
ws.append(headers)

# Add data rows
for student in students_data:
    ws.append([
        student["id"],
        student["name"],
        student["roll"],
        student["class"],
        student["section"],
        student["mobile"]
    ])

# Format columns
ws.column_dimensions['A'].width = 8  # id
ws.column_dimensions['B'].width = 20  # name
ws.column_dimensions['C'].width = 12  # roll
ws.column_dimensions['D'].width = 8   # class
ws.column_dimensions['E'].width = 10  # section
ws.column_dimensions['F'].width = 15  # mobile

# Save file
wb.save("students.xlsx")
print("✅ students.xlsx created successfully with 10 student records")
