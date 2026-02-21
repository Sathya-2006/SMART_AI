"""
Example Usage of Alert Formatter Module
Demonstrates how to use the AlertFormatter class
"""

from smart_adas.alerts.alert_formatter import AlertFormatter


def main():
    """Demonstrate alert formatter usage"""
    
    # Initialize formatter
    formatter = AlertFormatter()
    
    print("="*70)
    print("ADAS Alert Formatter - Usage Examples")
    print("="*70)
    
    # Example 1: Single risk alert
    print("\n1. SINGLE RISK ALERT")
    print("-" * 70)
    
    single_risk = {
        'cause': 'Drowsy driving detected',
        'probability': 0.60,
        'priority': 'HIGH'
    }
    
    alert = formatter.format_single_alert(single_risk)
    print("Formatted Alert (Dictionary):")
    for key, value in alert.items():
        print(f"  {key}: {value}")
    
    print("\nJSON Output (Pretty):")
    print(formatter.format_alert_json(single_risk, pretty=True))
    
    # Example 2: Multiple risks
    print("\n" + "="*70)
    print("2. MULTIPLE RISKS ALERT")
    print("-" * 70)
    
    multiple_risks = [
        {
            'cause': 'Tailgating - following too closely',
            'probability': 0.45,
            'priority': 'HIGH'
        },
        {
            'cause': 'Driver distraction detected',
            'probability': 0.55,
            'priority': 'HIGH'
        }
    ]
    
    alerts = formatter.format_multiple_alerts(multiple_risks)
    print("Formatted Alerts (List of Dictionaries):")
    for i, alert in enumerate(alerts, 1):
        print(f"\nAlert {i}:")
        for key, value in alert.items():
            print(f"  {key}: {value}")
    
    print("\nJSON Output (Pretty):")
    print(formatter.format_alerts_json(multiple_risks, pretty=True))
    
    # Example 3: Highest priority alert
    print("\n" + "="*70)
    print("3. HIGHEST PRIORITY ALERT")
    print("-" * 70)
    
    mixed_risks = [
        {
            'cause': 'High speed operation',
            'probability': 0.15,
            'priority': 'MEDIUM'
        },
        {
            'cause': 'Sudden braking by front vehicle',
            'probability': 0.35,
            'priority': 'HIGH'
        },
        {
            'cause': 'Poor visibility conditions',
            'probability': 0.18,
            'priority': 'MEDIUM'
        }
    ]
    
    highest_alert = formatter.get_highest_priority_alert(mixed_risks)
    print("Highest Priority Alert:")
    for key, value in highest_alert.items():
        print(f"  {key}: {value}")
    
    # Example 4: Safe driving alert
    print("\n" + "="*70)
    print("4. SAFE DRIVING ALERT")
    print("-" * 70)
    
    safe_alert = formatter.create_safe_alert()
    print("Safe Driving Alert:")
    for key, value in safe_alert.items():
        print(f"  {key}: {value}")
    
    print("\nJSON Output:")
    print(json.dumps(safe_alert, indent=2))
    
    # Example 5: Alert summary
    print("\n" + "="*70)
    print("5. ALERT SUMMARY")
    print("-" * 70)
    
    summary = formatter.create_alert_summary(multiple_risks)
    print("Summary Alert:")
    for key, value in summary.items():
        print(f"  {key}: {value}")
    
    # Example 6: Compact JSON (no pretty print)
    print("\n" + "="*70)
    print("6. COMPACT JSON FORMAT")
    print("-" * 70)
    
    compact_json = formatter.format_alert_json(single_risk, pretty=False)
    print("Compact JSON:")
    print(compact_json)
    
    print("\n" + "="*70)


if __name__ == "__main__":
    import json
    main()