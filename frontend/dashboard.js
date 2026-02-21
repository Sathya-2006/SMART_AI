/* ============================================================
   ADAS DASHBOARD CONTROLLER — FINAL FIXED VERSION
   Handles nested packet: { metrics:{}, gps:{}, alerts:{}, system:{} }
   ============================================================ */

class DashboardController {
    constructor() {
        this.elements     = {};
        this.alertHistory = [];
        this.maxAlerts    = 8;
        this.lastMsg      = null;
        this.alertSound   = document.getElementById('collisionAlertSound');
        this.alertPlaying = false;

        document.body.addEventListener('click', () => {
            if (this.alertSound) {
                this.alertSound.play().then(() => {
                    this.alertSound.pause();
                    this.alertSound.currentTime = 0;
                }).catch(() => {});
            }
        }, { once: true });

        this._cacheElements();
        this._setupListeners();
        this._startLatencyTimer();
    }

    _cacheElements() {
        const g = id => document.getElementById(id);
        this.el = {
            // metric values
            speed:       g('metric-speed-value'),
            collision:   g('metric-collision-value'),
            lane:        g('metric-lane-value'),
            drowsiness:  g('metric-drowsiness-value'),
            environment: g('metric-environment-value'),
            v2v:         g('metric-v2v-value'),
            overtake:    g('metric-overtake-value'),
            // metric cards (for colour)
            cardCollision:  g('metric-collision'),
            cardLane:       g('metric-lane'),
            cardDrowsiness: g('metric-drowsiness'),
            // GPS
            gpsLat:   g('gps-lat'),
            gpsLng:   g('gps-lng'),
            gpsSpeed: g('gps-speed'),
            // header dots
            camDot:  g('camera-status-dot'),
            camLbl:  g('camera-status'),
            adasDot: g('adas-status-dot'),
            adasLbl: g('adas-status'),
            gpsDot:  g('gps-status-dot'),
            gpsLbl:  g('gps-status'),
            // gauge
            gaugePath:    g('gauge-progress'),
            gaugeValue:   g('overall-risk-value'),
            // alerts + mode
            alertsList: g('alerts-list'),
            systemMode: g('system-mode'),
            latency:    g('latency-value'),
        };
    }

    _setupListeners() {
        if (typeof wsManager === 'undefined') {
            console.error('[Dashboard] wsManager not found!');
            return;
        }

        wsManager.on('metrics', (msg) => {
            this.lastMsg = Date.now();

            // ── Unwrap nested packet ──────────────────────────────────────
            // Server sends: { metrics:{...}, gps:{...}, alerts:{...}, system:{...} }
            const M = msg.metrics || msg;    // metrics object
            const G = msg.gps     || {};     // gps object
            const A = msg.alerts  || {};     // alerts object
            const S = msg.system  || {};     // system object

            console.debug('[Dashboard] metrics packet:', M);

            // ── Speed ─────────────────────────────────────────────────────
            const spd = M.speed ?? G.speed;
            if (spd !== undefined && this.el.speed)
                this.el.speed.textContent = Math.round(spd);

            // ── Collision Risk ────────────────────────────────────────────
            if (M.collisionRisk !== undefined) {
                this._val(this.el.collision, M.collisionRisk);
                this._card(this.el.cardCollision, M.collisionRisk);
                this._sound(M.collisionRisk);
            }

            // ── Lane Departure ────────────────────────────────────────────
            if (M.laneDeparture !== undefined) {
                this._val(this.el.lane, M.laneDeparture);
                this._card(this.el.cardLane, M.laneDeparture);
            }

            // ── Drowsiness ────────────────────────────────────────────────
            const drowsy = M.driverDrowsiness ?? M.drowsiness;
            if (drowsy !== undefined) {
                this._val(this.el.drowsiness, drowsy);
                this._card(this.el.cardDrowsiness, drowsy);
            }

            // ── Environment Risk ──────────────────────────────────────────
            if (M.environmentRisk !== undefined && this.el.environment)
                this.el.environment.textContent = Math.round(M.environmentRisk * 100);

            // ── V2V Risk ──────────────────────────────────────────────────
            if (M.v2vRisk !== undefined && this.el.v2v)
                this.el.v2v.textContent = Math.round(M.v2vRisk * 100);

            // ── Overtake / Blindspot ──────────────────────────────────────
            const ovt = M.overtakeRisk ?? M.blindspotRisk;
            if (ovt !== undefined && this.el.overtake)
                this.el.overtake.textContent = Math.round(ovt * 100);

            // ── Overall Risk Gauge ────────────────────────────────────────
            const overall = M.overallRisk ?? 0;
            this._gauge(overall);

            // ── GPS ───────────────────────────────────────────────────────
            const lat = G.lat ?? G.latitude;
            const lng = G.lng ?? G.longitude ?? G.lon;
            const gspd = G.speed ?? G.speed_kmh;
            if (lat  && this.el.gpsLat)   this.el.gpsLat.textContent   = parseFloat(lat).toFixed(6);
            if (lng  && this.el.gpsLng)   this.el.gpsLng.textContent   = parseFloat(lng).toFixed(6);
            if (gspd && this.el.gpsSpeed) this.el.gpsSpeed.textContent = parseFloat(gspd).toFixed(1);
            this._dot(this.el.gpsDot, this.el.gpsLbl, 'connected');

            // ── System mode badge ─────────────────────────────────────────
            const mode = S.mode ?? A.alertLevel ?? 'SAFE';
            if (this.el.systemMode) {
                this.el.systemMode.textContent = mode;
                this.el.systemMode.className   = 'system-mode mode-' + mode.toLowerCase();
            }

            // ── Latency ───────────────────────────────────────────────────
            if (S.latency && this.el.latency)
                this.el.latency.textContent = S.latency + ' ms';

            // ── Camera / ADAS dots ────────────────────────────────────────
            const camSt = S.cameraStatus === 'ACTIVE' ? 'connected' : 'disconnected';
            this._dot(this.el.camDot,  this.el.camLbl,  camSt);
            this._dot(this.el.adasDot, this.el.adasLbl, 'connected');

            // ── Alerts panel ──────────────────────────────────────────────
            const alertArr = A.alerts || [];
            const hasNonSafe = alertArr.some(a => a.level !== 'SAFE');
            if (hasNonSafe) {
                alertArr.filter(a => a.level !== 'SAFE')
                        .forEach(a => this._pushAlert(a));
            } else if (alertArr.length > 0) {
                this._pushAlert({ level: 'SAFE', message: alertArr[0].message });
            }
        });

        wsManager.on('connectionStatus', ({ status }) => {
            this._dot(this.el.adasDot, this.el.adasLbl, status);
            this._dot(this.el.camDot,  this.el.camLbl,  status);
        });
    }

    // ── Gauge ─────────────────────────────────────────────────────────────────
    _gauge(fraction) {
        const pct    = Math.min(Math.max(fraction, 0), 1);
        const circ   = 2 * Math.PI * 85;
        const offset = circ * (1 - pct);
        const colour = pct < 0.4 ? '#22c55e'
                     : pct < 0.6 ? '#f59e0b'
                     : pct < 0.75 ? '#f97316'
                     : '#ef4444';
        if (this.el.gaugePath) {
            this.el.gaugePath.style.strokeDasharray  = circ;
            this.el.gaugePath.style.strokeDashoffset = offset;
            this.el.gaugePath.style.stroke           = colour;
        }
        if (this.el.gaugeValue)
            this.el.gaugeValue.textContent = Math.round(pct * 100);
    }

    // ── Alerts panel ──────────────────────────────────────────────────────────
    _pushAlert(alert) {
        if (!this.el.alertsList) return;
        const level   = (alert.level || 'INFO').toUpperCase();
        const message = alert.message || level;

        // Deduplicate
        if (this.alertHistory.length &&
            this.alertHistory[0].level   === level &&
            this.alertHistory[0].message === message) return;

        this.alertHistory.unshift({ level, message, ts: Date.now() });
        if (this.alertHistory.length > this.maxAlerts) this.alertHistory.pop();

        this.el.alertsList.innerHTML = this.alertHistory.map(a => {
            const cls  = { SAFE:'alert-safe', CAUTION:'alert-caution',
                           WARNING:'alert-warning', DANGER:'alert-danger',
                           CRITICAL:'alert-critical', EMERGENCY:'alert-critical' }[a.level] || 'alert-info';
            const icon = a.level === 'SAFE' ? '✓' : a.level === 'CAUTION' ? '⚡' : '⚠';
            return `<div class="alert-item ${cls}">
                <div class="alert-icon">${icon}</div>
                <div class="alert-content">
                    <div class="alert-level">${a.level}</div>
                    <div class="alert-message">${a.message}</div>
                </div>
                <div class="alert-time">${new Date(a.ts).toLocaleTimeString()}</div>
            </div>`;
        }).join('');
    }

    // ── Helpers ───────────────────────────────────────────────────────────────
    _val(el, fraction) {
        if (el) el.textContent = Math.round(fraction * 100);
    }

    _card(el, fraction) {
        if (!el) return;
        el.classList.remove('safe', 'warning', 'danger');
        el.classList.add(fraction < 0.4 ? 'safe' : fraction < 0.7 ? 'warning' : 'danger');
    }

    _dot(dot, lbl, status) {
        if (dot) dot.className = 'indicator-dot dot-' + status;
        if (lbl) lbl.textContent = status === 'connected' ? 'OK'
                                 : status === 'reconnecting' ? 'SYNC'
                                 : status === 'failed' ? 'FAIL' : '--';
    }

    _sound(risk) {
        if (!this.alertSound) return;
        if (risk >= 0.7 && !this.alertPlaying) {
            this.alertSound.play().catch(() => {});
            this.alertPlaying = true;
        } else if (risk < 0.7 && this.alertPlaying) {
            this.alertSound.pause();
            this.alertSound.currentTime = 0;
            this.alertPlaying = false;
        }
    }

    _startLatencyTimer() {
        setInterval(() => {
            if (!this.el.latency || !this.lastMsg) return;
            if (Date.now() - this.lastMsg > 10000)
                this.el.latency.textContent = '-- ms';
        }, 1000);
    }
}

window.dashboardController = new DashboardController();