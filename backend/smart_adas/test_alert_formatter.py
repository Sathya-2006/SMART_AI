from .alerts.alert_formatter import AlertFormatter

formatter = AlertFormatter()

test_risks = [
    {
        "cause": "Imminent collision in 0.4 seconds",
        "probability": 0.95,
        "priority": "HIGH"
    },
    {
        "cause": "Vehicle too close ahead",
        "probability": 0.6,
        "priority": "MEDIUM"
    }
]

alerts = formatter.format_alerts(test_risks)

for alert in alerts:
    print(alert)
