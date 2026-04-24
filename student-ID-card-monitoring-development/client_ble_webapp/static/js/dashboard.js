// Dashboard JavaScript for Classroom BLE Monitor
// Handles real-time updates via Socket.IO

// Initialize Socket.IO connection
const socket = io();

// Global state
let students = {};
let alerts = [];
let connectionStatus = {
    servers_connected: 0,
    scanning: false,
    last_update: null
};
let currentClassroom = 'all';  // Filter: 'all' or specific classroom name
let availableClassrooms = [];  // Track all available classrooms

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    console.log('🚀 Dashboard initializing...');
    initializeSocketListeners();
    updateClock();
    setInterval(updateClock, 1000);
});

// Socket.IO Event Listeners
function initializeSocketListeners() {
    // Connection established
    socket.on('connect', function() {
        console.log('✅ Connected to server');
        updateConnectionStatus(true);
        socket.emit('request_refresh');
    });

    // Connection lost
    socket.on('disconnect', function() {
        console.log('❌ Disconnected from server');
        updateConnectionStatus(false);
    });

    // Initial state received
    socket.on('initial_state', function(data) {
        console.log('📦 Received initial state:', data);
        
        // Update students
        students = {};
        data.students.forEach(student => {
            students[student.id] = student;
        });
        
        // Update alerts
        alerts = data.alerts || [];
        
        // Update connection status
        if (data.connection) {
            connectionStatus = data.connection;
            updateSerialStatus(data.connection);
        }
        
        // Render everything
        renderStudents();
        renderAlerts();
        updateStats();
    });

    // Student update
    socket.on('student_update', function(student) {
        console.log('👤 Student update:', student.name, 'Roll:', student.roll, 'ID:', student.id, 'Danger:', student.danger);
        students[student.id] = student;
        console.log('📊 Total students in client:', Object.keys(students).length, 'IDs:', Object.keys(students));
        renderStudents();
        updateStats();
    });

    // Danger alert
    socket.on('danger_alert', function(alert) {
        console.log('🚨🚨🚨 DANGER ALERT EVENT RECEIVED 🚨🚨🚨');
        console.log('Alert data:', JSON.stringify(alert));
        
        alerts.unshift(alert);
        if (alerts.length > 20) {
            alerts = alerts.slice(0, 20);
        }
        
        console.log('Rendering alerts...');
        renderAlerts();
        
        console.log('Calling showDangerModal...');
        showDangerModal(alert);
        
        console.log('Playing alert sound...');
        playAlertSound();
        
        console.log('Updating stats...');
        updateStats();
        
        console.log('✅ Danger alert processing complete');
    });

    // Student removed (inactive timeout)
    socket.on('student_removed', function(data) {
        console.log('🗑️ Student removed:', data.id);
        delete students[data.id];
        renderStudents();
        updateStats();
    });

    // Server found
    socket.on('server_found', function(data) {
        console.log('📡 Server found:', data);
        connectionStatus.scanning = true;
        updateStats();
    });

    // Connection status update
    socket.on('connection_status', function(status) {
        console.log('🔗 Connection status:', status);
        connectionStatus = status;
        updateStats();
        updateSerialStatus(status);
    });

    // Error
    socket.on('error', function(error) {
        console.error('❌ Error:', error);
        showNotification('Error: ' + error.message, 'error');
    });
}

// Update connection status indicator
function updateConnectionStatus(connected) {
    const statusBadge = document.getElementById('connectionStatus');
    const statusDot = statusBadge.querySelector('.status-dot');
    const statusText = statusBadge.querySelector('.status-text');
    
    if (connected) {
        statusDot.className = 'status-dot status-connected';
        statusText.textContent = 'WebSocket: Connected';
    } else {
        statusDot.className = 'status-dot status-disconnected';
        statusText.textContent = 'WebSocket: Disconnected';
    }
}

// Update serial connection status
function updateSerialStatus(status) {
    const serialBadge = document.getElementById('serialStatus');
    const statusDot = serialBadge.querySelector('.status-dot');
    const statusText = serialBadge.querySelector('.status-text');
    
    if (status.serial_connected) {
        statusDot.className = 'status-dot status-connected';
        const portName = status.serial_port || 'Unknown';
        statusText.textContent = `ESP32: Connected (${portName})`;
    } else {
        statusDot.className = 'status-dot status-disconnected';
        const portName = status.serial_port || 'Unknown';
        statusText.textContent = `ESP32: Disconnected (${portName})`;
    }
}

// Render students grid
function renderStudents() {
    const container = document.getElementById('studentsContainer');
    
    console.log('🎨 Rendering students:', Object.keys(students).length, 'total students');
    
    if (Object.keys(students).length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">📭</div>
                <div class="empty-text">No students detected yet</div>
                <div class="empty-subtext">Waiting for BLE notifications...</div>
            </div>
        `;
        return;
    }
    
    // Group students by classroom
    const studentsByClassroom = {};
    Object.values(students).forEach(student => {
        const classroom = student.classroom || 'Unknown';
        if (!studentsByClassroom[classroom]) {
            studentsByClassroom[classroom] = [];
        }
        studentsByClassroom[classroom].push(student);
    });
    
    // Sort classrooms
    const classrooms = Object.keys(studentsByClassroom).sort();
    
    // Build HTML for each classroom section
    let html = '';
    classrooms.forEach(classroom => {
        const studentsInClass = studentsByClassroom[classroom];
        const studentCount = studentsInClass.length;
        
        html += `
            <div class="classroom-section">
                <div class="classroom-section-header">
                    <span class="classroom-section-title">📍 ${classroom}</span>
                    <span class="classroom-section-count">${studentCount} student${studentCount !== 1 ? 's' : ''}</span>
                </div>
                <div class="students-grid">
                    ${studentsInClass.map(student => createStudentCard(student)).join('')}
                </div>
            </div>
        `;
    });
    
    container.innerHTML = html;
}

// Get RSSI CSS class based on signal strength
function getRssiClass(rssi) {
    if (rssi === null || rssi === undefined) return '';
    if (rssi >= -50) return 'rssi-good';
    if (rssi >= -70) return 'rssi-medium';
    return 'rssi-poor';
}

// Get RSSI icon based on signal strength
function getRssiIcon(rssi) {
    if (rssi === null || rssi === undefined) return '';
    if (rssi >= -50) return '📶';  // Excellent
    if (rssi >= -70) return '📶';  // Good
    return '📉';  // Poor
}

// Create student card HTML
function createStudentCard(student) {
    // Ensure danger is treated as boolean
    const isDanger = student.danger === true || student.danger === 1 || student.danger === '1' || student.danger === 'true';
    const statusClass = isDanger ? 'status-danger' : 'status-safe';
    const cardClass = isDanger ? 'student-card danger' : 'student-card';
    const statusIcon = isDanger ? '🚨' : '✅';
    const statusText = isDanger ? 'DANGER' : 'Safe';
    
    // Debug log
    console.log(`Creating card for ${student.name}: danger=${student.danger}, isDanger=${isDanger}`);
    
    return `
        <div class="${cardClass}" data-student-id="${student.id}">
            <div class="student-header">
                <div class="student-avatar">👨‍🎓</div>
                <div class="student-status ${statusClass}">
                    <span>${statusIcon}</span>
                    <span>${statusText}</span>
                </div>
            </div>
            
            <div class="student-info">
                <div class="student-name">${student.name}</div>
                
                <div class="student-detail">
                    <span class="detail-label">Roll No:</span>
                    <span class="detail-value">${student.roll}</span>
                </div>
                
                <div class="student-detail">
                    <span class="detail-label">Class:</span>
                    <span class="detail-value">${student.class}-${student.section}</span>
                </div>
                
                <div class="student-detail">
                    <span class="detail-label">Mobile:</span>
                    <span class="detail-value">${formatMobile(student.mobile)}</span>
                </div>
                
                ${student.latency_ms !== null && student.latency_ms !== undefined ? `
                <div class="student-detail latency-detail">
                    <span class="detail-label">⚡ Latency:</span>
                    <span class="detail-value latency-value">${student.latency_ms}ms</span>
                </div>
                ` : ''}
                
                ${student.classroom ? `
                <div class="classroom-badge">
                    📍 ${student.classroom}
                </div>
                ` : ''}
                
                ${student.rssi !== null && student.rssi !== undefined ? `
                <div class="student-detail rssi-detail">
                    <span class="detail-label">📶 Signal:</span>
                    <span class="detail-value ${getRssiClass(student.rssi)}">${student.rssi} dBm ${getRssiIcon(student.rssi)}</span>
                </div>
                ` : ''}
            </div>
            
            ${isDanger ? '<div class="danger-badge">⚠️ NEEDS ATTENTION</div>' : ''}
            
            <div class="student-footer">
                <span>📍 Last seen: ${formatTime(student.last_seen)}</span>
            </div>
        </div>
    `;
}

// Render alerts timeline
function renderAlerts() {
    const container = document.getElementById('alertsContainer');
    
    if (alerts.length === 0) {
        container.innerHTML = `
            <div class="empty-state-small">
                <div class="empty-text">No alerts yet</div>
            </div>
        `;
        return;
    }
    
    container.innerHTML = alerts.map(alert => `
        <div class="alert-item">
            <div class="alert-icon">🚨</div>
            <div class="alert-content">
                <div class="alert-title">
                    ${alert.name} (Roll: ${alert.roll}) - DANGER ALERT
                </div>
                <div class="alert-time">${formatDateTime(alert.timestamp)}</div>
            </div>
        </div>
    `).join('');
}

// Update statistics
function updateStats() {
    // Server count
    document.getElementById('serverCount').textContent = connectionStatus.servers_connected || 0;
    
    // Update server status based on serial connection
    let statusText = 'Disconnected';
    if (connectionStatus.serial_connected) {
        if (connectionStatus.scanning) {
            statusText = 'Scanning...';
        } else if (connectionStatus.servers_connected > 0) {
            statusText = 'Connected';
        } else {
            statusText = 'Ready';
        }
    }
    document.getElementById('serverStatus').textContent = statusText;
    
    // Student count - all students
    document.getElementById('studentCount').textContent = Object.keys(students).length;
    
    // Alert count (active danger students)
    const dangerCount = Object.values(students).filter(s => 
        s.danger === true || s.danger === 1 || s.danger === '1' || s.danger === 'true'
    ).length;
    document.getElementById('alertCount').textContent = dangerCount;
    
    // Highlight alert card if there are active dangers
    const alertCard = document.querySelector('.stat-card-alerts');
    if (dangerCount > 0) {
        alertCard.style.background = 'rgba(239, 68, 68, 0.1)';
    } else {
        alertCard.style.background = '';
    }
}

// Update clock
function updateClock() {
    const now = new Date();
    const timeString = now.toLocaleTimeString('en-IN', { 
        timeZone: 'Asia/Kolkata',
        hour: '2-digit', 
        minute: '2-digit', 
        second: '2-digit',
        hour12: false 
    });
    document.getElementById('lastUpdate').textContent = timeString;
}

// Show danger modal
function showDangerModal(alert) {
    console.log('=== showDangerModal START ===');
    console.log('Alert data:', alert);
    
    const modal = document.getElementById('dangerModal');
    const message = document.getElementById('dangerMessage');
    
    console.log('Modal element:', modal);
    console.log('Message element:', message);
    
    if (!modal) {
        console.error('❌ dangerModal element not found in DOM!');
        console.error('Searched for ID: dangerModal');
        return;
    }
    
    if (!message) {
        console.error('❌ dangerMessage element not found in DOM!');
        console.error('Searched for ID: dangerMessage');
        return;
    }
    
    const messageText = `${alert.name} (Roll: ${alert.roll}) needs immediate attention!`;
    console.log('Setting message text:', messageText);
    message.textContent = messageText;
    
    console.log('Modal classList before:', Array.from(modal.classList));
    modal.classList.add('show');
    console.log('Modal classList after:', Array.from(modal.classList));
    
    // Check computed styles
    const modalStyles = window.getComputedStyle(modal);
    console.log('Modal display:', modalStyles.display);
    console.log('Modal visibility:', modalStyles.visibility);
    console.log('Modal opacity:', modalStyles.opacity);
    
    console.log('✅ Modal should now be visible!');
    console.log('=== showDangerModal END ===');
    
    // Auto-close after 5 seconds
    setTimeout(() => {
        console.log('Auto-closing modal after 5 seconds');
        closeDangerModal();
    }, 5000);
}

// Close danger modal
function closeDangerModal() {
    const modal = document.getElementById('dangerModal');
    modal.classList.remove('show');
}

// Show port selector modal
function showPortSelector() {
    const modal = document.getElementById('portModal');
    modal.classList.add('show');
    refreshPorts();
}

// Close port modal
function closePortModal() {
    const modal = document.getElementById('portModal');
    modal.classList.remove('show');
}

// Refresh available ports
async function refreshPorts() {
    const portList = document.getElementById('portList');
    portList.innerHTML = '<div class="loading">Loading available ports...</div>';
    
    try {
        const response = await fetch('/api/ports');
        const data = await response.json();
        
        // Update current port info
        document.getElementById('currentPort').textContent = data.current_port || 'None';
        document.getElementById('currentMode').textContent = data.demo_mode ? 'Demo Mode' : 'Real Hardware';
        
        // Display ports
        if (data.ports && data.ports.length > 0) {
            portList.innerHTML = data.ports.map(port => {
                const isActive = port.port === data.current_port && !data.demo_mode;
                const statusClass = isActive ? 'connected' : 'available';
                const statusText = isActive ? 'Connected' : 'Available';
                const itemClass = isActive ? 'port-item active' : 'port-item';
                
                return `
                    <div class="${itemClass}" onclick="connectToPort('${port.port}')">
                        <div>
                            <div class="port-name">📌 ${port.port}</div>
                            <div class="port-desc">${port.description}</div>
                        </div>
                        <span class="port-status ${statusClass}">${statusText}</span>
                    </div>
                `;
            }).join('');
        } else {
            portList.innerHTML = '<div class="loading">No serial ports found. Connect your ESP32 and click Refresh.</div>';
        }
    } catch (error) {
        console.error('Error fetching ports:', error);
        portList.innerHTML = '<div class="loading">Error loading ports. Please try again.</div>';
    }
}

// Connect to a specific port
async function connectToPort(port) {
    const portList = document.getElementById('portList');
    const originalContent = portList.innerHTML;
    
    // Show connecting state
    portList.innerHTML = portList.innerHTML.replace(
        new RegExp(`onclick="connectToPort\\('${port}'\\)"`),
        'class="port-item connecting"'
    );
    
    try {
        const response = await fetch('/api/connect', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ port: port })
        });
        
        const data = await response.json();
        
        if (data.success) {
            showNotification(`Connected to ${port}`, 'success');
            setTimeout(() => {
                closePortModal();
                refreshPorts();
            }, 1000);
        } else {
            showNotification(`Failed to connect: ${data.message}`, 'error');
            portList.innerHTML = originalContent;
        }
    } catch (error) {
        console.error('Error connecting to port:', error);
        showNotification('Connection error. Please try again.', 'error');
        portList.innerHTML = originalContent;
    }
}

// Play alert sound
function playAlertSound() {
    try {
        const audio = document.getElementById('alertSound');
        audio.play().catch(e => console.log('Could not play alert sound:', e));
    } catch (e) {
        console.log('Alert sound not available');
    }
}

// Refresh data
function refreshData() {
    console.log('🔄 Refreshing data...');
    socket.emit('request_refresh');
    showNotification('Data refreshed', 'success');
}

// Clear alerts
function clearAlerts() {
    alerts = [];
    renderAlerts();
    showNotification('Alerts cleared', 'success');
}

// Show notification
function showNotification(message, type = 'info') {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;
    
    // Style the notification
    Object.assign(notification.style, {
        position: 'fixed',
        top: '20px',
        right: '20px',
        padding: '15px 20px',
        borderRadius: '8px',
        color: 'white',
        fontWeight: '600',
        zIndex: '9999',
        animation: 'slideIn 0.3s ease-out',
        maxWidth: '300px',
        boxShadow: '0 4px 6px rgba(0, 0, 0, 0.3)'
    });
    
    // Set background color based on type
    if (type === 'success') {
        notification.style.background = '#10b981';
    } else if (type === 'error') {
        notification.style.background = '#ef4444';
    } else {
        notification.style.background = '#3b82f6';
    }
    
    // Add to page
    document.body.appendChild(notification);
    
    // Remove after 3 seconds
    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s ease-out';
        setTimeout(() => {
            document.body.removeChild(notification);
        }, 300);
    }, 3000);
    
    console.log(`[${type.toUpperCase()}] ${message}`);
}

// Utility: Format mobile number
function formatMobile(mobile) {
    if (!mobile) return 'N/A';
    // Show full phone number
    return mobile;
}

// Utility: Format time
function formatTime(datetime) {
    if (!datetime) return 'N/A';
    const date = new Date(datetime);
    return date.toLocaleTimeString('en-IN', { 
        timeZone: 'Asia/Kolkata',
        hour: '2-digit', 
        minute: '2-digit', 
        second: '2-digit',
        hour12: false 
    });
}

// Utility: Format date time
function formatDateTime(datetime) {
    if (!datetime) return 'N/A';
    const date = new Date(datetime);
    return date.toLocaleString('en-IN', { 
        timeZone: 'Asia/Kolkata',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit', 
        minute: '2-digit', 
        second: '2-digit',
        hour12: false 
    });
}

// Handle visibility change (pause/resume updates when tab is hidden/visible)
document.addEventListener('visibilitychange', function() {
    if (document.hidden) {
        console.log('📱 Tab hidden - maintaining connection');
    } else {
        console.log('📱 Tab visible - refreshing data');
        socket.emit('request_refresh');
        loadHistory();
    }
});

// Load and display history
function loadHistory() {
    fetch('/api/history')
        .then(response => response.json())
        .then(data => {
            renderHistory(data.history || []);
        })
        .catch(error => {
            console.error('Error loading history:', error);
        });
}

// Render history log
function renderHistory(history) {
    const container = document.getElementById('historyContainer');
    
    if (!history || history.length === 0) {
        container.innerHTML = `
            <div class="empty-state-small">
                <div class="empty-text">No activity yet</div>
            </div>
        `;
        return;
    }
    
    container.innerHTML = history.map(entry => {
        // Only show danger entries
        const statusClass = 'history-danger';
        const statusIcon = '🚨';
        const latencyInfo = entry.latency_ms !== null && entry.latency_ms !== undefined 
            ? ` (⚡${entry.latency_ms}ms)` 
            : '';
        
        return `
            <div class="history-item ${statusClass}">
                <div class="history-icon">${statusIcon}</div>
                <div class="history-content">
                    <div class="history-title">
                        ${entry.name} (Roll: ${entry.roll}) - DANGER ALERT${latencyInfo}
                    </div>
                    <div class="history-time">${entry.timestamp}</div>
                </div>
            </div>
        `;
    }).join('');
}

// Auto-refresh history every 5 seconds
setInterval(loadHistory, 5000);

// Initial load of history
setTimeout(loadHistory, 1000);

// Handle window close
window.addEventListener('beforeunload', function() {
    socket.disconnect();
});

console.log('✅ Dashboard JavaScript loaded');
