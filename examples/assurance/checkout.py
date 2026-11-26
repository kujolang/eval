"""Small Python checkout application used for a paired Eval behavior test."""
import argparse
import json
from pathlib import Path

def quote(cart):
    subtotal = sum(item["unit_cents"] * item["quantity"] for item in cart["items"])
    discount = min(cart.get("discount_cents", 0), subtotal)
    net = subtotal - discount
    shipping = 0 if subtotal >= 5000 else 499
    return {"subtotal_cents": subtotal, "shipping_cents": shipping,
            "total_cents": net + shipping}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cart", type=Path)
    args = parser.parse_args()
    print(json.dumps(quote(json.loads(args.cart.read_text()))))

if __name__ == "__main__":
    main()
