/**
 * Offline Dashboard JavaScript
 * Connects directly to local ESP32 via Web Serial API
 * No server-side serial connection needed
 */

// Global state
let serialClient = null;
let students = {};
let alerts = [];
let alertSound = null;
let studentDatabase = {}; // Cache of student data from Excel

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    console.log('🚀 Offline Dashboard initializing...');
    
    // Load student database from server
    loadStudentDatabase();
    
    // Check for Web Serial API support
    if (!('serial' in navigator)) {
        showError('Web Serial API not supported. Please use Chrome or Edge browser.');
        document.getElementById('connectButton').disabled = true;
        return;
    }

    // Initialize serial client
    serialClient = new SerialClient();
    
    // Register callbacks
    serialClient.on('data', handleStudentData);
    serialClient.on('connect', handleConnect);
    serialClient.on('disconnect', handleDisconnect);
    serialClient.on('error', handleError);

    // Setup event listeners
    document.getElementById('connectButton').addEventListener('click', connectToESP32);

    // Initialize UI
    updateClock();
    setInterval(updateClock, 1000);
    updateStats();

    // Show instructions on first visit
    if (!localStorage.getItem('instructions_shown')) {
        showInstructions();
        localStorage.setItem('instructions_shown', 'true');
    }

    console.log('✅ Dashboard ready');
});

/**
 * Load student database from server's Excel file
 */
async function loadStudentDatabase() {
    try {
        console.log('📥 Loading student database from Excel...');
        const response = await fetch('/api/students/excel');
        const data = await response.json();
        
        // Cache students by ID
        studentDatabase = {};
        data.students.forEach(student => {
            studentDatabase[student.id] = student;
        });
        
        console.log(`✅ Loaded ${data.count} students from Excel`);
        console.log('📋 Student IDs available:', Object.keys(studentDatabase).sort((a, b) => a - b));
    } catch (error) {
        console.error('❌ Error loading student database:', error);
        showError('Failed to load student database from Excel file');
    }
}

/**
 * Connect to ESP32 button handler
 */
async function connectToESP32() {
    const button = document.getElementById('connectButton');
    
    // If already connected, disconnect
    if (serialClient && serialClient.isConnected) {
        button.textContent = '🔄 Disconnecting...';
        button.disabled = true;
        await serialClient.disconnect();
        button.textContent = '📱 Connect to ESP32';
        button.disabled = false;
        return;
    }

    try {
        button.textContent = '🔄 Connecting...';
        button.disabled = true;

        // Request port selection
        const portSelected = await serialClient.requestPort();
        if (!portSelected) {
            button.textContent = '📱 Connect to ESP32';
            button.disabled = false;
            return;
        }

        // Connect to the port
        const connected = await serialClient.connect(115200);
        if (!connected) {
            button.textContent = '📱 Connect to ESP32';
            button.disabled = false;
            return;
        }

        button.textContent = '🔌 Disconnect';
        button.disabled = false;

    } catch (error) {
        console.error('❌ Connection error:', error);
        showError('Failed to connect: ' + error.message);
        button.textContent = '📱 Connect to ESP32';
        button.disabled = false;
    }
}

/**
 * Handle incoming student data from ESP32
 */
function handleStudentData(data) {
    console.log('📨 Student data received:', data);

    // NEW FORMAT: Handle server_id + danger format
    if ('server_id' in data) {
        const serverId = data.server_id;
        const dangerStatus = data.danger;
        
        // Lookup student from database
        const studentInfo = studentDatabase[serverId];
        if (!studentInfo) {
            console.warn(`⚠️ No student found for Server ID ${serverId} in database`);
            return;
        }
        
        // Merge with danger status
        data = {
            name: studentInfo.name,
            roll: studentInfo.roll,
            class: studentInfo.class,
            section: studentInfo.section,
            mobile: studentInfo.mobile,
            danger: dangerStatus
        };
        
        console.log('📋 Merged data:', data);
    }

    // Use ISO-8601 UTC for storage; render as IST in UI via formatTime()
    const timestamp = new Date().toISOString();
    const studentId = `${data.roll}_${data.name}`;

    // Convert danger flag
    let dangerFlag = data.danger;
    if (typeof dangerFlag === 'string') {
        dangerFlag = dangerFlag.toLowerCase() === 'true' || dangerFlag === '1';
    } else if (typeof dangerFlag === 'number') {
        dangerFlag = dangerFlag === 1;
    } else {
        dangerFlag = Boolean(dangerFlag);
    }

    // Check if this is a new danger alert
    const existingStudent = students[studentId];
    const isDangerAlert = dangerFlag && (!existingStudent || !existingStudent.danger);

    // Update student record
    students[studentId] = {
        id: studentId,
        name: String(data.name),
        roll: String(data.roll),
        class: String(data.class),
        section: String(data.section),
        mobile: String(data.mobile),
        danger: dangerFlag,
        last_seen: timestamp
    };

    // Handle danger alert
    if (isDangerAlert) {
        const alert = {
            student_id: studentId,
            name: String(data.name),
            roll: String(data.roll),
            timestamp: timestamp
        };
        
        alerts.unshift(alert);
        
        // Keep only last 20 alerts
        if (alerts.length > 20) {
            alerts.pop();
        }

        showDangerAlert(alert);
        playAlertSound();
    }

    // Update UI
    renderStudents();
    renderAlerts();
    updateStats();
}

/**
 * Handle successful connection
 */
function handleConnect() {
    console.log('✅ Connected to ESP32');
    updateSerialStatus(true);
}

/**
 * Handle disconnection
 */
function handleDisconnect() {
    console.log('❌ Disconnected from ESP32');
    updateSerialStatus(false);
}

/**
 * Handle errors
 */
function handleError(error) {
    console.error('❌ Serial error:', error);
    showError(`Serial Error: ${error.message}`);
}

/**
 * Update serial connection status badge
 */
function updateSerialStatus(connected) {
    const badge = document.getElementById('serialStatus');
    
    if (connected) {
        badge.className = 'badge badge-success';
        badge.innerHTML = '<span class="status-icon">✅</span><span class="status-text">Connected</span>';
    } else {
        badge.className = 'badge badge-warning';
        badge.innerHTML = '<span class="status-icon">⚠️</span><span class="status-text">Not Connected</span>';
    }
}

/**
 * Render students grid
 */
function renderStudents() {
    const grid = document.getElementById('studentsGrid');
    const studentArray = Object.values(students);

    if (studentArray.length === 0) {
        grid.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">👥</div>
                <p>Waiting for student data...</p>
                <small>Make sure ESP32 is scanning for BLE devices</small>
            </div>
        `;
        return;
    }

    grid.innerHTML = studentArray.map(student => createStudentCard(student)).join('');
    document.getElementById('studentCount').textContent = `${studentArray.length} Student${studentArray.length !== 1 ? 's' : ''}`;
}

/**
 * Create student card HTML
 */
function createStudentCard(student) {
    const dangerClass = student.danger ? 'danger' : '';
    const dangerBadge = student.danger ? '<span class="danger-badge">🚨 DANGER</span>' : '';
    
    return `
        <div class="student-card ${dangerClass}" data-student-id="${student.id}">
            <div class="student-header">
                <div class="student-avatar">${student.name.charAt(0)}</div>
                <div class="student-info">
                    <h3>${student.name}</h3>
                    <p>Roll: ${student.roll}</p>
                </div>
                ${dangerBadge}
            </div>
            <div class="student-details">
                <div class="detail-item">
                    <span class="detail-label">Class:</span>
                    <span class="detail-value">${student.class} - ${student.section}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Mobile:</span>
                    <span class="detail-value">${student.mobile}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Last Seen:</span>
                    <span class="detail-value">${formatTime(student.last_seen)}</span>
                </div>
            </div>
        </div>
    `;
}

/**
 * Render alerts timeline
 */
function renderAlerts() {
    const timeline = document.getElementById('alertsTimeline');

    if (alerts.length === 0) {
        timeline.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">✅</div>
                <p>No danger alerts</p>
            </div>
        `;
        return;
    }

    timeline.innerHTML = alerts.map(alert => `
        <div class="alert-item">
            <div class="alert-icon">🚨</div>
            <div class="alert-content">
                <div class="alert-title">${alert.name} (Roll: ${alert.roll})</div>
                <div class="alert-time">${formatTime(alert.timestamp)}</div>
            </div>
        </div>
    `).join('');

    document.getElementById('alertCount').textContent = `${alerts.length} Alert${alerts.length !== 1 ? 's' : ''}`;
}

/**
 * Update statistics
 */
function updateStats() {
    const studentArray = Object.values(students);
    const dangerCount = studentArray.filter(s => s.danger).length;
    const safeCount = studentArray.length - dangerCount;

    document.getElementById('totalStudents').textContent = studentArray.length;
    document.getElementById('dangerCount').textContent = dangerCount;
    document.getElementById('safeCount').textContent = safeCount;
    
    if (studentArray.length > 0) {
        const latestUpdate = studentArray.reduce((latest, student) => {
            return new Date(student.last_seen) > new Date(latest) ? student.last_seen : latest;
        }, studentArray[0].last_seen);
        document.getElementById('lastUpdate').textContent = formatTime(latestUpdate);
    }
}

/**
 * Show danger alert modal
 */
function showDangerAlert(alert) {
    const modal = document.getElementById('dangerModal');
    const message = document.getElementById('dangerMessage');
    
    message.textContent = `${alert.name} (Roll: ${alert.roll}) needs immediate attention!`;
    modal.classList.add('show');
}

/**
 * Close danger alert modal
 */
function closeDangerModal() {
    const modal = document.getElementById('dangerModal');
    modal.classList.remove('show');
}

/**
 * Play alert sound
 */
function playAlertSound() {
    try {
        if (!alertSound) {
            alertSound = new Audio('data:audio/wav;base64,UklGRnoGAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQoGAACBhYqFbF1fdJivrJBhNjVgodDbq2EcBj+a2/LDciUFLIHO8tiJNwgZaLvt559NEAxQp+PwtmMcBjiR1/LMeSwFJHfH8N2QQAoUXrTp66hVFApGn+DyvmwhBjaJ0fPTgjMGHG2+7+OZRQ0PVKXi8LJpHgU7kdbyzX0qBSd7yfDekjkKF2O56+umVBIIQpvh87dpIAU2htDz1YU3Bx1ru+/mm0cOD1Ol4u+yaR4FOY/U8s+AMQUpesr0okkSCF+16+2jVBEJQZnd8blqIQU0g83z2Ig7Bx9ruO/om0gOD1Sj4O6zaB4EOo7T8NF/LwUqdsv0o0sRCmC16+yiVBEJQJnd8btqIQU0g83z14g7CCAru/DnmkYOD1Sg3+6za'
            );
        }
        alertSound.play().catch(e => console.log('Audio play failed:', e));
    } catch (e) {
        console.log('Audio not supported');
    }
}

/**
 * Update clock
 */
function updateClock() {
    const now = new Date();
    const timeString = now.toLocaleTimeString('en-IN', { 
        timeZone: 'Asia/Kolkata',
        hour12: false,
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
    });
    document.getElementById('clock').textContent = timeString;
}

/**
 * Format time for display
 */
function formatTime(timestamp) {
    if (!timestamp) return 'Never';
    const date = new Date(timestamp);
    return date.toLocaleTimeString('en-IN', { 
        timeZone: 'Asia/Kolkata',
        hour: '2-digit', 
        minute: '2-digit', 
        second: '2-digit',
        hour12: false
    });
}

/**
 * Show instructions modal
 */
function showInstructions() {
    const modal = document.getElementById('instructionsModal');
    modal.classList.add('show');
}

/**
 * Close instructions modal
 */
function closeInstructionsModal() {
    const modal = document.getElementById('instructionsModal');
    modal.classList.remove('show');
}

/**
 * Show error message
 */
function showError(message) {
    // Simple alert for now - you can replace with a better modal
    alert(message);
}
