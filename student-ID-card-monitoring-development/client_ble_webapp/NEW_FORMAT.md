# New Serial Data Format Documentation

## Overview

The system has been updated to support a new simplified serial data format from ESP32. Instead of sending full JSON with all student details, the ESP32 now sends only:
- **Server ID** (which student/device)
- **Danger status** (1 = danger, 0 = safe)

Student details (name, roll number, class, section, mobile) are now stored in an **Excel file** (`students.xlsx`) and looked up by server ID.

## Serial Data Format

### New Format (Current)
```
Server 1 Data: 0
Server 2 Data: 1
Server 3 Data: 0
```

**Format:** `Server <ID> Data: <status>`
- `<ID>`: Integer server/student ID (1, 2, 3, etc.)
- `<status>`: 0 = Safe, 1 = Danger

### Legacy Format (Still Supported)
```json
{"name":"John","roll":"CS101","class":"10","section":"A","mobile":"9876543210","danger":true}
```

The system maintains backward compatibility with the old JSON format.

## Student Database (Excel File)

### File Location
`students.xlsx` in the project root directory

### Excel Structure
| id | name          | roll  | class | section | mobile      |
|----|---------------|-------|-------|---------|-------------|
| 1  | Rajesh Kumar  | CS101 | 10    | A       | 9876543210  |
| 2  | Priya Sharma  | CS102 | 10    | A       | 9876543211  |
| 3  | Amit Patel    | CS103 | 10    | B       | 9876543212  |
| ...| ...           | ...   | ...   | ...     | ...         |

**Required Columns:**
- `id`: Server ID (integer) - must match the Server ID from ESP32
- `name`: Student name (string)
- `roll`: Roll number (string)
- `class`: Class (string)
- `section`: Section (string)
- `mobile`: Mobile number (string)

### Sample Data
The system includes 10 sample students (IDs 1-10). You can edit `students.xlsx` to add/modify students.

## How It Works

### Server Mode (Web Dashboard)

1. **ESP32 sends:** `Server 3 Data: 1`
2. **serial_reader.py** parses the line and extracts:
   - `server_id = 3`
   - `danger = 1`
3. **app.py** receives notification with `{server_id: 3, danger: 1}`
4. **student_loader.py** looks up Server ID 3 in Excel:
   - Found: `{id: 3, name: 'Amit Patel', roll: 'CS103', ...}`
5. **app.py** merges data:
   ```python
   {
       'name': 'Amit Patel',
       'roll': 'CS103',
       'class': '10',
       'section': 'B',
       'mobile': '9876543212',
       'danger': 1  # from serial
   }
   ```
6. **Dashboard** receives full student info via WebSocket and displays it

### Offline Mode (Browser Web Serial)

1. **Browser** connects directly to ESP32 via Web Serial API
2. **serial-client.js** receives: `Server 3 Data: 1`
3. **dashboard-offline.js** sends API request to `/api/students/excel`
4. **Server** returns all students from Excel (cached on page load)
5. **dashboard-offline.js** looks up Server ID 3 locally:
   - Found: `{id: 3, name: 'Amit Patel', ...}`
6. **Dashboard** displays student with danger alert

## API Endpoints

### Get Students from Excel
```
GET /api/students/excel
```
Returns all students from the Excel file.

**Response:**
```json
{
  "students": [
    {"id": 1, "name": "Rajesh Kumar", "roll": "CS101", ...},
    {"id": 2, "name": "Priya Sharma", "roll": "CS102", ...}
  ],
  "count": 10
}
```

### Reload Student Data
```
POST /api/students/reload
```
Reloads student data from Excel file (useful after editing the file).

**Response:**
```json
{
  "success": true,
  "message": "Reloaded 10 students",
  "count": 10
}
```

## File Changes

### Modified Files
1. **serial_reader.py**
   - Added parsing for `Server X Data: Y` format
   - Maintains backward compatibility with JSON

2. **student_loader.py** (NEW)
   - Loads and caches student data from Excel
   - Provides lookup by server ID
   - Supports reload functionality

3. **app.py**
   - Imports and initializes student_loader
   - Modified `on_notification()` to handle new format
   - Added `process_student_data()` helper function
   - Added `/api/students/excel` endpoint
   - Added `/api/students/reload` endpoint

4. **static/js/serial-client.js**
   - Added parsing for `Server X Data: Y` format
   - Emits `{server_id: X, danger: Y}` for new format

5. **static/js/dashboard-offline.js**
   - Loads student database from `/api/students/excel` on startup
   - Looks up student details locally when receiving serial data
   - Merges server_id + danger with Excel data

### New Files
1. **student_loader.py** - Student data management module
2. **create_students_excel.py** - Script to generate sample Excel file
3. **students.xlsx** - Excel database of students
4. **NEW_FORMAT.md** - This documentation

## Updating Student Data

### Option 1: Edit Excel Directly
1. Open `students.xlsx` in Excel/LibreOffice/Google Sheets
2. Add/edit student records
3. Save the file
4. Restart the server OR use reload API:
   ```bash
   curl -X POST https://localhost:5000/api/students/reload
   ```

### Option 2: Regenerate Excel Programmatically
1. Edit `create_students_excel.py`
2. Modify the `students_data` list
3. Run:
   ```bash
   python create_students_excel.py
   ```
4. Restart server

## ESP32 Code Changes Required

Your ESP32 code should now send data in this simple format:

```cpp
// Example ESP32 code
void sendStudentStatus(int serverId, bool isDanger) {
    int dangerStatus = isDanger ? 1 : 0;
    Serial.print("Server ");
    Serial.print(serverId);
    Serial.print(" Data: ");
    Serial.println(dangerStatus);
}

// Usage:
sendStudentStatus(1, false);  // Server 1 Data: 0
sendStudentStatus(3, true);   // Server 3 Data: 1
```

## Testing

### Test with Sample Data
The system includes 10 sample students (IDs 1-10). Test by:

1. **Server Mode:**
   - Visit https://localhost:5000/server
   - Connect to serial port with ESP32
   - ESP32 sends: `Server 3 Data: 1`
   - Should see "Amit Patel" with danger alert

2. **Offline Mode:**
   - Visit https://localhost:5000/offline
   - Click "Connect to ESP32"
   - Select ESP32 serial port in browser
   - ESP32 sends: `Server 1 Data: 0`
   - Should see "Rajesh Kumar" as safe

### Verify Student Database
```bash
python -c "from student_loader import get_student_loader; loader = get_student_loader(); print(loader.get_all_students())"
```

## Dependencies

New Python packages added:
- `openpyxl` - For reading/writing Excel files
- `pandas` - For Excel data manipulation

Install with:
```bash
pip install openpyxl pandas
```

Or:
```bash
pip install -r requirements.txt
```

## Migration from Old Format

If you have existing ESP32 code sending JSON, you have two options:

1. **Keep using JSON format** - The system still supports it
2. **Update to new format** - Edit ESP32 code and update `students.xlsx`

Both formats work simultaneously - no need to update all devices at once!

## Troubleshooting

### "No student found for Server ID X"
- Check if Server ID X exists in `students.xlsx`
- Verify Excel file is in project root directory
- Check terminal for "✅ Loaded X students" message

### Excel file errors
- Make sure `students.xlsx` exists
- Check file permissions (readable)
- Regenerate with `python create_students_excel.py`

### Student data not updating
- Reload data: `POST /api/students/reload`
- Or restart the server
- Check browser console for offline mode

## Benefits of New Format

1. **Simpler ESP32 code** - Just send ID and status
2. **Less bandwidth** - Shorter serial messages
3. **Centralized data** - Easy to update student info in Excel
4. **Scalability** - Add students without changing ESP32 code
5. **Data consistency** - One source of truth (Excel file)
6. **Backward compatible** - Old JSON format still works
