/**
 * Web Serial API Client
 * Connects directly to ESP32 via browser's Web Serial API
 * Each client connects to their own local ESP32
 */

class SerialClient {
    constructor() {
        this.port = null;
        this.reader = null;
        this.writer = null;
        this.isConnected = false;
        this.isReading = false;
        this.callbacks = {
            onData: null,
            onConnect: null,
            onDisconnect: null,
            onError: null
        };
    }

    /**
     * Check if Web Serial API is supported
     */
    isSupported() {
        return 'serial' in navigator;
    }

    /**
     * Request user to select a serial port
     */
    async requestPort() {
        try {
            if (!this.isSupported()) {
                throw new Error('Web Serial API not supported in this browser. Please use Chrome or Edge.');
            }

            // Request port from user
            this.port = await navigator.serial.requestPort();
            console.log('✅ Serial port selected');
            return true;
        } catch (error) {
            console.error('❌ Error selecting port:', error);
            if (this.callbacks.onError) {
                this.callbacks.onError({ type: 'selection', message: error.message });
            }
            return false;
        }
    }

    /**
     * Connect to the selected serial port
     */
    async connect(baudRate = 115200) {
        try {
            if (!this.port) {
                throw new Error('No port selected. Call requestPort() first.');
            }

            // Open the port
            await this.port.open({ baudRate });
            this.isConnected = true;
            console.log(`✅ Connected to serial port at ${baudRate} baud`);

            // Get reader and writer
            this.reader = this.port.readable.getReader();
            this.writer = this.port.writable.getWriter();

            // Notify connection
            if (this.callbacks.onConnect) {
                this.callbacks.onConnect();
            }

            // Start reading
            this.startReading();

            return true;
        } catch (error) {
            console.error('❌ Error connecting to port:', error);
            this.isConnected = false;
            let msg = error && error.message ? error.message : 'Unknown error';
            // Add friendly guidance for common causes
            if (msg.includes('Failed to open serial port') || msg.includes('NetworkError')) {
                msg += ' — Make sure no other app is using this port (e.g., Arduino IDE, Python server /server mode, or another tab). Then try again.';
            }
            if (this.callbacks.onError) {
                this.callbacks.onError({ type: 'connection', message: msg });
            }
            return false;
        }
    }

    /**
     * Start reading data from serial port
     */
    async startReading() {
        this.isReading = true;
        let buffer = '';

        try {
            while (this.isReading && this.reader) {
                const { value, done } = await this.reader.read();
                
                if (done) {
                    console.log('📖 Reader closed');
                    break;
                }

                // Decode received data
                const text = new TextDecoder().decode(value);
                buffer += text;

                // Process complete lines
                while (buffer.includes('\n')) {
                    const newlineIndex = buffer.indexOf('\n');
                    const line = buffer.substring(0, newlineIndex).trim();
                    buffer = buffer.substring(newlineIndex + 1);

                    if (line.length > 0) {
                        this.processLine(line);
                    }
                }
            }
        } catch (error) {
            console.error('❌ Error reading from port:', error);
            if (this.callbacks.onError) {
                this.callbacks.onError({ type: 'read', message: error.message });
            }
            await this.disconnect();
        }
    }

    /**
     * Process a line of data from ESP32
     */
    processLine(line) {
        console.log('📨 Received:', line);

        // NEW FORMAT: Check for "Server X Data: Y" format
        const serverMatch = line.match(/Server\s+(\d+)\s+Data:\s+(\d+)/i);
        if (serverMatch) {
            const serverId = parseInt(serverMatch[1]);
            const dangerStatus = parseInt(serverMatch[2]);
            
            // Trigger callback with server_id and danger status
            if (this.callbacks.onData) {
                this.callbacks.onData({
                    server_id: serverId,
                    danger: dangerStatus
                });
            }
            return;
        }

        // LEGACY FORMAT: Try to extract JSON from the line
        const jsonMatch = line.match(/\{[^}]+\}/);
        if (!jsonMatch) {
            return; // Not JSON data
        }

        try {
            const data = JSON.parse(jsonMatch[0]);
            
            // Validate required fields
            const requiredFields = ['name', 'roll', 'class', 'section', 'mobile', 'danger'];
            const hasAllFields = requiredFields.every(field => field in data);
            
            if (hasAllFields && this.callbacks.onData) {
                this.callbacks.onData(data);
            }
        } catch (error) {
            console.error('❌ Error parsing JSON:', error);
        }
    }

    /**
     * Write data to serial port
     */
    async write(data) {
        try {
            if (!this.writer) {
                throw new Error('Port not open for writing');
            }

            const encoder = new TextEncoder();
            await this.writer.write(encoder.encode(data));
            return true;
        } catch (error) {
            console.error('❌ Error writing to port:', error);
            if (this.callbacks.onError) {
                this.callbacks.onError({ type: 'write', message: error.message });
            }
            return false;
        }
    }

    /**
     * Disconnect from serial port
     */
    async disconnect() {
        this.isReading = false;

        try {
            // Release reader
            if (this.reader) {
                await this.reader.cancel();
                this.reader.releaseLock();
                this.reader = null;
            }

            // Release writer
            if (this.writer) {
                this.writer.releaseLock();
                this.writer = null;
            }

            // Close port
            if (this.port) {
                await this.port.close();
                this.port = null;
            }

            this.isConnected = false;
            console.log('✅ Disconnected from serial port');

            // Notify disconnection
            if (this.callbacks.onDisconnect) {
                this.callbacks.onDisconnect();
            }

            return true;
        } catch (error) {
            console.error('❌ Error disconnecting:', error);
            return false;
        }
    }

    /**
     * Register callback functions
     */
    on(event, callback) {
        switch (event) {
            case 'data':
                this.callbacks.onData = callback;
                break;
            case 'connect':
                this.callbacks.onConnect = callback;
                break;
            case 'disconnect':
                this.callbacks.onDisconnect = callback;
                break;
            case 'error':
                this.callbacks.onError = callback;
                break;
            default:
                console.warn(`Unknown event: ${event}`);
        }
    }

    /**
     * Get connection status
     */
    getStatus() {
        return {
            isConnected: this.isConnected,
            isReading: this.isReading,
            hasPort: this.port !== null
        };
    }
}

// Export for use in other scripts
window.SerialClient = SerialClient;
