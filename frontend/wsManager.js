/* ============================================================
   ADAS DASHBOARD - WEBSOCKET MANAGER
   FIX: All connections consolidated to ws://localhost:8000/ws
        (was incorrectly splitting across ports 8001-8004)
   ============================================================ */

class WebSocketManager {
    constructor() {
        this.BASE_URL = 'ws://localhost:8000/ws';

        // Single unified WebSocket connection to the FastAPI backend
        this.connection = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
        this.reconnectDelay = 3000;
        this.pingInterval = null;

        this.callbacks = {
            metrics:          [],
            gps:              [],
            alerts:           [],
            system:           [],
            connectionStatus: [],
        };

        this.connectionStatus = {
            ws: 'disconnected',
        };
    }

    /** Initialize the WebSocket connection */
    initializeAll() {
        console.log('[WS Manager] Connecting to', this.BASE_URL);
        this.connect();
    }

    connect() {
        try {
            this.connection = new WebSocket(this.BASE_URL);

            this.connection.onopen = () => {
                console.log('[WS Manager] ✅ Connected');
                this.reconnectAttempts = 0;
                this._updateStatus('connected');

                // Keepalive ping every 20s
                this.pingInterval = setInterval(() => {
                    if (this.connection && this.connection.readyState === WebSocket.OPEN) {
                        this.connection.send(JSON.stringify({ type: 'ping' }));
                    }
                }, 20000);
            };

            this.connection.onmessage = (event) => {
                try {
                    const msg = JSON.parse(event.data);

                    // Route by message type field, or broadcast to all listeners
                    const type = msg.type || 'metrics';

                    if (type === 'pong') return;

                    this._notify(type, msg);

                    // Always forward everything to metrics listeners too
                    // so dashboard.js gets collisionRisk, v2vRisk, etc.
                    if (type !== 'metrics') {
                        this._notify('metrics', msg);
                    }

                } catch (e) {
                    console.warn('[WS Manager] Parse error:', e);
                }
            };

            this.connection.onerror = (err) => {
                console.error('[WS Manager] Error:', err);
                this._updateStatus('error');
            };

            this.connection.onclose = () => {
                console.log('[WS Manager] Disconnected');
                clearInterval(this.pingInterval);
                this._updateStatus('disconnected');
                this._scheduleReconnect();
            };

        } catch (err) {
            console.error('[WS Manager] Connection failed:', err);
            this._scheduleReconnect();
        }
    }

    _scheduleReconnect() {
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
            this.reconnectAttempts++;
            this._updateStatus('reconnecting');
            console.log(`[WS Manager] Reconnecting in ${this.reconnectDelay}ms (attempt ${this.reconnectAttempts})`);
            setTimeout(() => this.connect(), this.reconnectDelay);
        } else {
            console.error('[WS Manager] Max reconnect attempts reached');
            this._updateStatus('failed');
        }
    }

    _updateStatus(status) {
        this.connectionStatus.ws = status;
        this._notify('connectionStatus', { status, allStatus: this.connectionStatus });
    }

    _notify(eventType, data) {
        (this.callbacks[eventType] || []).forEach(cb => {
            try { cb(data); } catch (e) {
                console.error(`[WS Manager] Callback error (${eventType}):`, e);
            }
        });
    }

    /** Register a callback for a message type */
    on(eventType, callback) {
        if (!this.callbacks[eventType]) {
            this.callbacks[eventType] = [];
        }
        this.callbacks[eventType].push(callback);
    }

    /** Send a message to the backend */
    send(message) {
        if (this.connection && this.connection.readyState === WebSocket.OPEN) {
            try {
                this.connection.send(typeof message === 'string' ? message : JSON.stringify(message));
                return true;
            } catch (e) {
                console.error('[WS Manager] Send error:', e);
                return false;
            }
        }
        console.warn('[WS Manager] Not connected — cannot send');
        return false;
    }

    closeAll() {
        clearInterval(this.pingInterval);
        if (this.connection) {
            try { this.connection.close(); } catch (e) {}
        }
    }

    getConnectionStatus()  { return { ...this.connectionStatus }; }
    isAllConnected()       { return this.connectionStatus.ws === 'connected'; }
    getReadinessSummary()  {
        const connected = this.connectionStatus.ws === 'connected' ? 1 : 0;
        return { total: 1, connected, percentage: connected * 100, ready: connected === 1 };
    }
}

// ── Singleton ────────────────────────────────────────────────────────────────
const wsManager = new WebSocketManager();

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => wsManager.initializeAll());
} else {
    wsManager.initializeAll();
}

window.addEventListener('beforeunload', () => wsManager.closeAll());
window.wsManager = wsManager;