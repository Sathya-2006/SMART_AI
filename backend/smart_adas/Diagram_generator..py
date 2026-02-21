"""
Visual Architecture Diagram Generator
Creates an ASCII diagram of the ADAS system architecture.
"""

def print_architecture():
    diagram = """
╔═══════════════════════════════════════════════════════════════════════════════╗
║                         ADAS SYSTEM ARCHITECTURE                              ║
║                     Production-Ready Modular Design                           ║
╚═══════════════════════════════════════════════════════════════════════════════╝

┌───────────────────────────────────────────────────────────────────────────────┐
│ LAYER 5: APPLICATION LAYER                                                    │
│ ┌─────────────────────────────────────────────────────────────────────────┐   │
│ │  main.py                                                                │   │
│ │  - System initialization                                                │   │
│ │  - Component wiring                                                     │   │
│ │  - Entry point                                                          │   │
│ └─────────────────────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────┬────────────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼────────────────────────────────────────┐
│ LAYER 4: ORCHESTRATION LAYER                                                  │
│ ┌─────────────────────────────────────────────────────────────────────────┐   │
│ │  IntegratedADASPipeline (integrated_pipeline.py)                        │   │
│ │  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐                │   │
│ │  │ Data         │ → │ Risk         │ → │ Decision     │ → Actuators    │   │
│ │  │ Acquisition  │   │ Assessment   │   │ Making       │                │   │
│ │  └──────────────┘   └──────────────┘   └──────────────┘                │   │
│ │  - Frame processing loop                                                │   │
│ │  - Performance metrics                                                  │   │
│ │  - System diagnostics                                                   │   │
│ └─────────────────────────────────────────────────────────────────────────┘   │
└──────────────────────┬────────────────────────┬───────────────────────────────┘
                       │                        │
        ┌──────────────▼───────────┐  ┌─────────▼──────────┐
        │ RISK ASSESSMENT          │  │ DECISION MAKING     │
        │ (Integrated Risk Engine) │  │ (Decision Engine)   │
        └──────────────┬───────────┘  └─────────┬──────────┘
                       │                        │
┌──────────────────────▼────────────────────────▼───────────────────────────────┐
│ LAYER 3: INTEGRATION LAYER                                                    │
│                                                                                │
│ ┌──────────────────────────────────────────────────────────────────────────┐  │
│ │ IntegratedRiskEngine (integrated_risk_engine.py)                         │  │
│ │                                                                          │  │
│ │  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐        │  │
│ │  │  Adapter   │  │  Adapter   │  │  Adapter   │  │  Adapter   │  ...   │  │
│ │  │  Registry  │  │  Registry  │  │  Registry  │  │  Registry  │        │  │
│ │  └─────┬──────┘  └─────┬──────┘  └─────┬──────┘  └─────┬──────┘        │  │
│ │        │                │                │                │              │  │
│ │        ▼                ▼                ▼                ▼              │  │
│ │   Risk Score      Risk Score       Risk Score       Risk Score          │  │
│ │   [0.0-1.0]       [0.0-1.0]        [0.0-1.0]        [0.0-1.0]           │  │
│ │        │                │                │                │              │  │
│ │        └────────────────┴────────────────┴────────────────┘              │  │
│ │                              │                                           │  │
│ │                              ▼                                           │  │
│ │                    ┌──────────────────┐                                 │  │
│ │                    │ MasterFusion     │ ◄────── PRODUCTION-LOCKED       │  │
│ │                    │ Engine           │                                 │  │
│ │                    └────────┬─────────┘                                 │  │
│ │                             │                                           │  │
│ │                             ▼                                           │  │
│ │                    Fused Risk Score + Risk Level                        │  │
│ │                    [0.0-1.0] + {LOW|MED|HIGH|CRIT}                      │  │
│ └──────────────────────────────────────────────────────────────────────────┘  │
│                                                                                │
│ ┌──────────────────────────────────────────────────────────────────────────┐  │
│ │ DecisionEngine (decision_engine.py)                                      │  │
│ │                                                                          │  │
│ │  Risk Level → Decision Policy → ADAS Command                            │  │
│ │                                                                          │  │
│ │  LOW      → No Intervention                                             │  │
│ │  MEDIUM   → Warnings (Visual/Audible/Haptic)                            │  │
│ │  HIGH     → Gentle Intervention (0.2-0.6 brake)                         │  │
│ │  CRITICAL → Emergency Intervention (0.6-1.0 brake)                      │  │
│ │                                                                          │  │
│ │  Features:                                                               │  │
│ │  - Temporal smoothing (exponential moving average)                      │  │
│ │  - Multi-modal warnings                                                 │  │
│ │  - Priority-based arbitration                                           │  │
│ └──────────────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────┬──────────────────────────────────────────────┘
                                 │
┌────────────────────────────────▼──────────────────────────────────────────────┐
│ LAYER 2: ADAPTER LAYER                                                        │
│                                                                                │
│ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────┐ │
│ │  Temporal   │ │   Hazard    │ │ Blindspot   │ │   Driver    │ │   V2V   │ │
│ │  Risk       │ │   Risk      │ │   Risk      │ │   Risk      │ │  Risk   │ │
│ │  Adapter    │ │   Adapter   │ │   Adapter   │ │   Adapter   │ │ Adapter │ │
│ │             │ │             │ │             │ │             │ │         │ │
│ │ - Normalize │ │ - Aggregate │ │ - Convert   │ │ - Combine   │ │ - Max   │ │
│ │   0-100 →   │ │   hazards   │ │   occupancy │ │   drowsy +  │ │   of    │ │
│ │   0-1 scale │ │ - Weight by │ │   + dist →  │ │   distract  │ │   V2V   │ │
│ │ - Piecewise │ │   severity  │ │   risk      │ │ - Amplify   │ │   msgs  │ │
│ │   linear    │ │   × prox.   │ │ - Max L/R   │ │   if gaze   │ │         │ │
│ │             │ │             │ │             │ │   off road  │ │         │ │
│ └──────┬──────┘ └──────┬──────┘ └──────┬──────┘ └──────┬──────┘ └────┬────┘ │
│        │               │               │               │             │       │
└────────┼───────────────┼───────────────┼───────────────┼─────────────┼───────┘
         │               │               │               │             │
┌────────▼───────────────▼───────────────▼───────────────▼─────────────▼───────┐
│ LAYER 1: DOMAIN LOGIC LAYER (Production-Locked Modules)                      │
│                                                                                │
│ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌─────┐ │
│ │ Level1       │ │ Hazard       │ │ Blindspot    │ │ Driver       │ │ V2V │ │
│ │ Temporal     │ │ Detector     │ │ Analyzer     │ │ Monitor      │ │Comm │ │
│ │ Pipeline     │ │              │ │              │ │              │ │Engine│ │
│ │              │ │              │ │              │ │              │ │     │ │
│ │ LOCKED ⚠     │ │ Domain Logic │ │ Domain Logic │ │ Domain Logic │ │ ... │ │
│ │              │ │              │ │              │ │              │ │     │ │
│ │ - Feature    │ │ - Detect     │ │ - Analyze    │ │ - Analyze    │ │ - Get│ │
│ │   Buffer     │ │   hazards    │ │   L/R blind  │ │   drowsiness │ │   msg│ │
│ │ - Temporal   │ │ - Classify   │ │   spots      │ │ - Detect     │ │      │ │
│ │   Features   │ │   severity   │ │ - Measure    │ │   distract.  │ │      │ │
│ │ - Temporal   │ │ - Estimate   │ │   distances  │ │ - Track gaze │ │      │ │
│ │   Risk       │ │   distance   │ │              │ │              │ │      │ │
│ │   Engine     │ │              │ │              │ │              │ │      │ │
│ │              │ │              │ │              │ │              │ │      │ │
│ │ Returns:     │ │ Returns:     │ │ Returns:     │ │ Returns:     │ │Ret: │ │
│ │ temporal_    │ │ List[hazard] │ │ {left/right  │ │ {drowsy,     │ │{msgs│ │
│ │ collision_   │ │ {type,       │ │  occupied,   │ │  distract,   │ │ ...}│ │
│ │ risk: 0-100  │ │  severity,   │ │  distances}  │ │  gaze_off}   │ │     │ │
│ │              │ │  distance}   │ │              │ │              │ │     │ │
│ └──────┬───────┘ └──────┬───────┘ └──────┬───────┘ └──────┬───────┘ └──┬──┘ │
│        │                │                │                │            │     │
└────────┼────────────────┼────────────────┼────────────────┼────────────┼─────┘
         │                │                │                │            │
┌────────▼────────────────▼────────────────▼────────────────▼────────────▼─────┐
│ LAYER 0: SENSOR LAYER                                                         │
│                                                                                │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌──────┐  │
│  │ Forward │  │  Radar  │  │  Lidar  │  │ Driver  │  │ CAN Bus │  │ V2V  │  │
│  │ Camera  │  │         │  │         │  │ Camera  │  │ (Speed, │  │Radio │  │
│  │         │  │         │  │         │  │         │  │  Accel) │  │      │  │
│  └─────────┘  └─────────┘  └─────────┘  └─────────┘  └─────────┘  └──────┘  │
└───────────────────────────────────────────────────────────────────────────────┘

╔═══════════════════════════════════════════════════════════════════════════════╗
║                            KEY DESIGN PATTERNS                                ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║                                                                               ║
║  ► Adapter Pattern: Domain modules → Normalized risk scores                  ║
║  ► Facade Pattern: IntegratedRiskEngine hides complexity                     ║
║  ► Strategy Pattern: DecisionEngine with swappable policies                  ║
║  ► Pipeline Pattern: Sequential data flow through layers                     ║
║                                                                               ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║                           ARCHITECTURAL BENEFITS                              ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║                                                                               ║
║  ✓ No modification to production-locked components                           ║
║  ✓ Clean separation of concerns (each layer has one job)                     ║
║  ✓ Extensible (add new adapters without touching existing code)              ║
║  ✓ Testable (each layer can be tested independently)                         ║
║  ✓ Deterministic (no ML/stochastic components for safety)                    ║
║  ✓ IEEE/ISO compliant (explicit risk quantification)                         ║
║  ✓ Production-ready (error handling, logging, metrics)                       ║
║  ✓ No circular dependencies (strict unidirectional flow)                     ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝

DATA FLOW EXAMPLE:
──────────────────

Sensor Reading:        distance_to_lead = 15m, speed = 25 m/s
        ↓
Level1TemporalPipeline: TTC = 0.6s → temporal_collision_risk = 95.0 (0-100)
        ↓
TemporalRiskAdapter:    95.0 → normalized to 0.95 (piecewise linear)
        ↓
IntegratedRiskEngine:   {temporal: 0.95, hazard: 0.2, ...} → Fusion
        ↓
MasterFusionEngine:     weighted avg → fused_risk_score = 0.82, CRITICAL
        ↓
DecisionEngine:         CRITICAL + temporal=0.95 → Emergency brake 0.88
        ↓
Vehicle Actuators:      Apply 88% brake pressure + visual/audible/haptic alert

"""
    print(diagram)
    
    # Also save to file
    with open('/home/claude/adas_system/ARCHITECTURE_DIAGRAM.txt', 'w') as f:
        f.write(diagram)
    print("\n✓ Diagram saved to ARCHITECTURE_DIAGRAM.txt")

if __name__ == "__main__":
    print_architecture()