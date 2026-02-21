    /* ============================================================
   ADAS DASHBOARD - WEBSOCKET CONNECTIONS
   ============================================================ */

class WebSocketManager {
    constructor() {
        this.connections = {
            gps: null,
            metrics: null,
            alerts: null,
            system: null
        };
        
        this.reconnectAttempts = {
            gps: 0,
            metrics: 0,
            alerts: 0,
            system: 0
        };
        
        this.maxReconnectAttempts = 10;
        this.reconnectDelay = 3000;
        
        this.callbacks = {
            gps: [],
            metrics: [],
            alerts: [],
            system: [],
            connectionStatus: []
        };
        
        this.connectionStatus = {
            gps: 'disconnected',
            metrics: 'disconnected',
            alerts: 'disconnected',
            system: 'disconnected'
        };
    }
    
    /**
     * Initialize all WebSocket connections
     */
    initializeAll() {
        console.log('[WebSocket Manager] Initializing all connections...');
        
        this.connectGPS();
        this.connectMetrics();
        this.connectAlerts();
        this.connectSystem();
    }
    
    /**
     * Connect to GPS WebSocket (port 8001)
     */
    connectGPS() {
        const wsUrl = 'ws://localhost:8001/ws/gps';
        
        try {
            this.connections.gps = new WebSocket(wsUrl);
            
            this.connections.gps.onopen = () => {
                console.log('[GPS WebSocket] Connected');
                this.reconnectAttempts.gps = 0;
                this.updateConnectionStatus('gps', 'connected');
            };
            
            this.connections.gps.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.notifyCallbacks('gps', data);
                } catch (error) {
                    console.error('[GPS WebSocket] Parse error:', error);
                }
            };
            
            this.connections.gps.onerror = (error) => {
                console.error('[GPS WebSocket] Error:', error);
                this.updateConnectionStatus('gps', 'error');
            };
            
            this.connections.gps.onclose = () => {
                console.log('[GPS WebSocket] Disconnected');
                this.updateConnectionStatus('gps', 'disconnected');
                this.handleReconnect('gps', () => this.connectGPS());
            };
            
        } catch (error) {
            console.error('[GPS WebSocket] Connection failed:', error);
            this.handleReconnect('gps', () => this.connectGPS());
        }
    }
    
    /**
     * Connect to Metrics WebSocket (port 8002)
    */
    connectMetrics() {
        const wsUrl = 'ws://localhost:8002/ws/metrics';
        
        try {
            this.connections.metrics = new WebSocket(wsUrl);
            
            this.connections.metrics.onopen = () => {
                console.log('[Metrics WebSocket] Connected');
                this.reconnectAttempts.metrics = 0;
                this.updateConnectionStatus('metrics', 'connected');
            };
            
            this.connections.metrics.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.notifyCallbacks('metrics', data);
                } catch (error) {
                    console.error('[Metrics WebSocket] Parse error:', error);
                }
            };
            
            this.connections.metrics.onerror = (error) => {
                console.error('[Metrics WebSocket] Error:', error);
                this.updateConnectionStatus('metrics', 'error');
            };
            
            this.connections.metrics.onclose = () => {
                console.log('[Metrics WebSocket] Disconnected');
                this.updateConnectionStatus('metrics', 'disconnected');
                this.handleReconnect('metrics', () => this.connectMetrics());
            };
            
        } catch (error) {
            console.error('[Metrics WebSocket] Connection failed:', error);
            this.handleReconnect('metrics', () => this.connectMetrics());
        }
    }
    
    /**
     * Connect to Alerts WebSocket (port 8003)
    */
    connectAlerts() {
        const wsUrl = 'ws://localhost:8003/ws/alerts';
        
        try {
            this.connections.alerts = new WebSocket(wsUrl);
            
            this.connections.alerts.onopen = () => {
                console.log('[Alerts WebSocket] Connected');
                this.reconnectAttempts.alerts = 0;
                this.updateConnectionStatus('alerts', 'connected');
            };
            
            this.connections.alerts.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.notifyCallbacks('alerts', data);
                } catch (error) {
                    console.error('[Alerts WebSocket] Parse error:', error);
                }
            };
            
            this.connections.alerts.onerror = (error) => {
                console.error('[Alerts WebSocket] Error:', error);
                this.updateConnectionStatus('alerts', 'error');
            };
            
            this.connections.alerts.onclose = () => {
                console.log('[Alerts WebSocket] Disconnected');
                this.updateConnectionStatus('alerts', 'disconnected');
                this.handleReconnect('alerts', () => this.connectAlerts());
            };
            
        } catch (error) {
            console.error('[Alerts WebSocket] Connection failed:', error);
            this.handleReconnect('alerts', () => this.connectAlerts());
        }
    }
    
    /**
     * Connect to System Status WebSocket (port 8004)
     */
    connectSystem() {
        const wsUrl = 'ws://localhost:8004/ws/system';
        
        try {
            this.connections.system = new WebSocket(wsUrl);
            
            this.connections.system.onopen = () => {
                console.log('[System WebSocket] Connected');
                this.reconnectAttempts.system = 0;
                this.updateConnectionStatus('system', 'connected');
            };
            
            this.connections.system.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.notifyCallbacks('system', data);
                } catch (error) {
                    console.error('[System WebSocket] Parse error:', error);
                }
            };
            
            this.connections.system.onerror = (error) => {
                console.error('[System WebSocket] Error:', error);
                this.updateConnectionStatus('system', 'error');
            };
            
            this.connections.system.onclose = () => {
                console.log('[System WebSocket] Disconnected');
                this.updateConnectionStatus('system', 'disconnected');
                this.handleReconnect('system', () => this.connectSystem());
            };
            
        } catch (error) {
            console.error('[System WebSocket] Connection failed:', error);
            this.handleReconnect('system', () => this.connectSystem());
        }
    }
    
    /**
     * Handle reconnection logic
     */
    handleReconnect(connectionType, reconnectFunction) {
        if (this.reconnectAttempts[connectionType] < this.maxReconnectAttempts) {
            this.reconnectAttempts[connectionType]++;
            
            console.log(
                `[${connectionType.toUpperCase()} WebSocket] Reconnecting in ${this.reconnectDelay}ms ` +
                `(Attempt ${this.reconnectAttempts[connectionType]}/${this.maxReconnectAttempts})`
            );
            
            this.updateConnectionStatus(connectionType, 'reconnecting');
            
            setTimeout(() => {
                reconnectFunction();
            }, this.reconnectDelay);
        } else {
            console.error(
                `[${connectionType.toUpperCase()} WebSocket] Max reconnection attempts reached. Giving up.`
            );
            this.updateConnectionStatus(connectionType, 'failed');
        }
    }
    
    /**
     * Update connection status and notify listeners
     */
    updateConnectionStatus(connectionType, status) {
        this.connectionStatus[connectionType] = status;
        this.notifyCallbacks('connectionStatus', {
            type: connectionType,
            status: status,
            allStatus: this.connectionStatus
        });
    }
    
    /**
     * Register callback for specific data type
     */
    on(eventType, callback) {
        if (this.callbacks[eventType]) {
            this.callbacks[eventType].push(callback);
        } else {
            console.warn(`[WebSocket Manager] Unknown event type: ${eventType}`);
        }
    }
    
    /**
     * Notify all registered callbacks
     */
    notifyCallbacks(eventType, data) {
        if (this.callbacks[eventType]) {
            this.callbacks[eventType].forEach(callback => {
                try {
                    callback(data);
                } catch (error) {
                    console.error(`[WebSocket Manager] Callback error for ${eventType}:`, error);
                }
            });
        }
    }
    
    /**
     * Send message to specific WebSocket
     */
    send(connectionType, message) {
        const connection = this.connections[connectionType];
        
        if (connection && connection.readyState === WebSocket.OPEN) {
            try {
                const payload = typeof message === 'string' ? message : JSON.stringify(message);
                connection.send(payload);
                return true;
            } catch (error) {
                console.error(`[${connectionType.toUpperCase()} WebSocket] Send error:`, error);
                return false;
            }
        } else {
            console.warn(`[${connectionType.toUpperCase()} WebSocket] Not connected. Cannot send message.`);
            return false;
        }
    }
    
    /**
     * Close all WebSocket connections
     */
    closeAll() {
        console.log('[WebSocket Manager] Closing all connections...');
        
        Object.keys(this.connections).forEach(key => {
            if (this.connections[key]) {
                try {
                    this.connections[key].close();
                } catch (error) {
                    console.error(`[${key.toUpperCase()} WebSocket] Error closing:`, error);
                }
            }
        });
    }
    
    /**
     * Get connection status for all WebSockets
     */
    getConnectionStatus() {
        return { ...this.connectionStatus };
    }
    
    /**
     * Check if all connections are active
     */
    isAllConnected() {
        return Object.values(this.connectionStatus).every(status => status === 'connected');
    }
    
    /**
     * Get connection readiness summary
     */
    getReadinessSummary() {
        const total = Object.keys(this.connectionStatus).length;
        const connected = Object.values(this.connectionStatus).filter(s => s === 'connected').length;
        
        return {
            total,
            connected,
            percentage: Math.round((connected / total) * 100),
            ready: connected === total
        };
    }
}

// Create global WebSocket manager instance
const wsManager = new WebSocketManager();

// Auto-initialize on page load
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        console.log('[WebSocket Manager] Page loaded, initializing WebSockets...');
        wsManager.initializeAll();
    });
} else {
    console.log('[WebSocket Manager] Page already loaded, initializing WebSockets...');
    wsManager.initializeAll();
}

// Graceful shutdown on page unload
window.addEventListener('beforeunload', () => {
    wsManager.closeAll();
});

// Export for use in other scripts
window.wsManager = wsManager;


