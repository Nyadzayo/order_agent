#!/usr/bin/env python3
"""
Debug script to test order ID extraction with the exact message from the user
"""

import re
import time

def debug_order_id_extraction():
    # Exact message from user
    text = "Hi, I'm John Smith, I want 1 case, order id: or1223455 , phone 0821234567, Pick n Pay Rosebank, Johannesburg, Gauteng"
    
    print("Debugging order ID extraction")
    print("=" * 50)
    print(f"Input text: {text}")
    print()
    
    # Test the exact pattern from the code
    print("Testing pattern matching:")
    
    # Pattern 1: [Oo]rder\s*[Ii][Dd][:]?\s*([Oo][Rr]\d+)
    pattern1 = r'[Oo]rder\s*[Ii][Dd][:]?\s*([Oo][Rr]\d+)'
    match1 = re.search(pattern1, text)
    print(f"Pattern 1: {pattern1}")
    print(f"Match 1 result: {match1.group(1) if match1 else 'No match'}")
    if match1:
        print(f"  Full match: '{match1.group(0)}'")
        print(f"  Group 1: '{match1.group(1)}'")
    print()
    
    # Pattern 2: ([Oo][Rr]\d+)
    pattern2 = r'([Oo][Rr]\d+)'
    match2 = re.search(pattern2, text)
    print(f"Pattern 2: {pattern2}")
    print(f"Match 2 result: {match2.group(1) if match2 else 'No match'}")
    if match2:
        print(f"  Full match: '{match2.group(0)}'")
        print(f"  Group 1: '{match2.group(1)}'")
    print()
    
    # Test the actual logic from the code
    print("Testing actual extraction logic:")
    order_id_match = re.search(r'[Oo]rder\s*[Ii][Dd][:]?\s*([Oo][Rr]\d+)', text)
    if not order_id_match:
        print("  Pattern 1 failed, trying pattern 2...")
        order_id_match = re.search(r'([Oo][Rr]\d+)', text)
    
    if order_id_match:
        order_id_short = order_id_match.group(1).upper()
        print(f"✓ Extracted order ID: {order_id_short}")
    else:
        order_id_short = f"OR{int(time.time())}"
        print(f"✗ No order ID found, generated: {order_id_short}")

if __name__ == "__main__":
    debug_order_id_extraction()