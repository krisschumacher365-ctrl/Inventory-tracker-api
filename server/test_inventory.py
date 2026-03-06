"""
Inventory Tracker API — Integration Tests
==========================================
Tests all inventory endpoints: categories, products, stock, stats.
"""

import httpx
import sys

BASE = "https://localhost:8443"
VERIFY = False  # self-signed cert

passed = 0
failed = 0
token = None


def test(name: str, response: httpx.Response, expected_status: int, check=None):
    global passed, failed
    ok = response.status_code == expected_status
    if ok and check:
        try:
            ok = check(response.json())
        except Exception as e:
            ok = False
            print(f"  FAIL  {name} — check error: {e}")
            failed += 1
            return None
    status = "PASS" if ok else "FAIL"
    if not ok:
        print(f"  {status}  {name} — got {response.status_code}, expected {expected_status}")
        try:
            print(f"         Body: {response.text[:300]}")
        except Exception:
            pass
        failed += 1
    else:
        print(f"  {status}  {name}")
        passed += 1
    return response.json() if ok and response.status_code != 204 else True


with httpx.Client(base_url=BASE, verify=VERIFY) as c:
    headers = {}

    # ── Auth: register + login ────────────────────────────────────────
    print("\n=== AUTH ===")
    
    # Register
    r = c.post("/api/v1/auth/register", json={
        "email": "inventorytest@example.com",
        "username": "invtester",
        "password": "SecurePass123!"
    })
    if r.status_code == 201:
        test("Register user", r, 201)
    else:
        # Already exists from prior run — that's fine
        print(f"  SKIP  Register (user may already exist: {r.status_code})")

    # Login
    r = c.post("/api/v1/auth/token", data={
        "username": "inventorytest@example.com",
        "password": "SecurePass123!"
    })
    result = test("Login", r, 200, lambda j: "access_token" in j)
    if result and isinstance(result, dict):
        token = result["access_token"]
    elif result is True:
        # Fallback
        token = r.json().get("access_token")
    
    if not token:
        print("\n  FATAL: Could not authenticate. Aborting.")
        sys.exit(1)

    headers = {"Authorization": f"Bearer {token}"}

    # ── Categories ────────────────────────────────────────────────────
    print("\n=== CATEGORIES ===")

    # Create category
    r = c.post("/api/v1/categories/", json={
        "name": "Electronics",
        "description": "Electronic devices and accessories"
    }, headers=headers)
    cat1 = test("Create category", r, 201, lambda j: j["name"] == "Electronics")
    cat1_id = cat1["id"] if isinstance(cat1, dict) else None

    # Create second category
    r = c.post("/api/v1/categories/", json={
        "name": "Office Supplies",
        "description": "Paper, pens, etc."
    }, headers=headers)
    cat2 = test("Create category 2", r, 201)
    cat2_id = cat2["id"] if isinstance(cat2, dict) else None

    # Duplicate category
    r = c.post("/api/v1/categories/", json={"name": "Electronics"}, headers=headers)
    test("Reject duplicate category", r, 409)

    # List categories
    r = c.get("/api/v1/categories/", headers=headers)
    test("List categories", r, 200, lambda j: len(j) >= 2)

    # Get single category
    if cat1_id:
        r = c.get(f"/api/v1/categories/{cat1_id}", headers=headers)
        test("Get category by ID", r, 200, lambda j: j["id"] == cat1_id)

    # Update category
    if cat1_id:
        r = c.put(f"/api/v1/categories/{cat1_id}", json={
            "description": "Updated electronics description"
        }, headers=headers)
        test("Update category", r, 200, lambda j: j["description"] == "Updated electronics description")

    # Update with duplicate name
    if cat1_id and cat2_id:
        r = c.put(f"/api/v1/categories/{cat1_id}", json={
            "name": "Office Supplies"
        }, headers=headers)
        test("Reject duplicate rename", r, 409)

    # Get nonexistent category
    r = c.get("/api/v1/categories/nonexistent-id", headers=headers)
    test("404 for bad category ID", r, 404)

    # ── Products ──────────────────────────────────────────────────────
    print("\n=== PRODUCTS ===")

    # Create product
    r = c.post("/api/v1/products/", json={
        "name": "Wireless Mouse",
        "sku": "WM-001",
        "description": "Ergonomic wireless mouse",
        "quantity": 100,
        "cost_price": 15.00,
        "sell_price": 29.99,
        "low_stock_threshold": 10,
        "category_id": cat1_id,
    }, headers=headers)
    prod1 = test("Create product", r, 201, lambda j: j["sku"] == "WM-001")
    prod1_id = prod1["id"] if isinstance(prod1, dict) else None

    # Create low-stock product
    r = c.post("/api/v1/products/", json={
        "name": "USB Cable",
        "sku": "USB-001",
        "quantity": 3,
        "cost_price": 2.00,
        "sell_price": 9.99,
        "low_stock_threshold": 10,
        "category_id": cat1_id,
    }, headers=headers)
    prod2 = test("Create low-stock product", r, 201)
    prod2_id = prod2["id"] if isinstance(prod2, dict) else None

    # Create out-of-stock product
    r = c.post("/api/v1/products/", json={
        "name": "Stapler",
        "sku": "STP-001",
        "quantity": 0,
        "cost_price": 5.00,
        "sell_price": 12.00,
        "category_id": cat2_id,
    }, headers=headers)
    prod3 = test("Create out-of-stock product", r, 201)

    # Duplicate SKU
    r = c.post("/api/v1/products/", json={
        "name": "Another Mouse",
        "sku": "WM-001",
        "quantity": 5,
        "cost_price": 10.0,
        "sell_price": 20.0,
    }, headers=headers)
    test("Reject duplicate SKU", r, 409)

    # Bad category
    r = c.post("/api/v1/products/", json={
        "name": "Ghost Product",
        "sku": "GP-001",
        "quantity": 1,
        "cost_price": 1.0,
        "sell_price": 2.0,
        "category_id": "nonexistent-category",
    }, headers=headers)
    test("Reject bad category_id", r, 404)

    # List all products
    r = c.get("/api/v1/products/", headers=headers)
    test("List products", r, 200, lambda j: len(j) >= 3)

    # Search products
    r = c.get("/api/v1/products/?search=mouse", headers=headers)
    test("Search products by name", r, 200, lambda j: len(j) >= 1 and "Mouse" in j[0]["name"])

    # Filter by category
    if cat1_id:
        r = c.get(f"/api/v1/products/?category_id={cat1_id}", headers=headers)
        test("Filter by category", r, 200, lambda j: len(j) >= 2)

    # Low stock filter
    r = c.get("/api/v1/products/?low_stock_only=true", headers=headers)
    test("Low stock filter", r, 200, lambda j: len(j) >= 1)

    # Get single product
    if prod1_id:
        r = c.get(f"/api/v1/products/{prod1_id}", headers=headers)
        test("Get product by ID", r, 200, lambda j: j["sku"] == "WM-001")

    # ── Stock Adjustments ─────────────────────────────────────────────
    print("\n=== STOCK MANAGEMENT ===")

    if prod1_id:
        # Add stock
        r = c.post(f"/api/v1/products/{prod1_id}/stock", json={
            "adjustment": 50,
            "reason": "New shipment arrived"
        }, headers=headers)
        test("Add stock (+50)", r, 200, lambda j: j["quantity"] == 150)

        # Remove stock  
        r = c.post(f"/api/v1/products/{prod1_id}/stock", json={
            "adjustment": -20,
            "reason": "Sold to customer"
        }, headers=headers)
        test("Remove stock (-20)", r, 200, lambda j: j["quantity"] == 130)

        # Try to remove more than available
        r = c.post(f"/api/v1/products/{prod1_id}/stock", json={
            "adjustment": -999,
            "reason": "Bad request"
        }, headers=headers)
        test("Reject over-removal", r, 400)

    # ── Update Product ────────────────────────────────────────────────
    print("\n=== UPDATE / DELETE ===")

    if prod1_id:
        r = c.put(f"/api/v1/products/{prod1_id}", json={
            "sell_price": 34.99,
            "description": "Updated description"
        }, headers=headers)
        test("Update product", r, 200, lambda j: j["sell_price"] == 34.99)

    # ── Delete (soft) ─────────────────────────────────────────────────
    if cat2_id:
        r = c.delete(f"/api/v1/categories/{cat2_id}", headers=headers)
        test("Soft-delete category", r, 204)

        # Verify it's hidden from active list
        r = c.get("/api/v1/categories/?active_only=true", headers=headers)
        test("Deleted category hidden", r, 200,
             lambda j: all(cat["id"] != cat2_id for cat in j))

    # ── Inventory Stats ───────────────────────────────────────────────
    print("\n=== INVENTORY STATS ===")

    r = c.get("/api/v1/products/stats", headers=headers)
    stats = test("Get inventory stats", r, 200, lambda j: (
        j["total_products"] >= 3 and
        j["total_categories"] >= 1 and
        j["total_stock_value"] > 0 and
        j["total_retail_value"] > 0 and
        "low_stock_count" in j and
        "out_of_stock_count" in j
    ))
    if isinstance(stats, dict):
        print(f"         → {stats['total_products']} products, {stats['total_categories']} categories")
        print(f"         → Stock value: ${stats['total_stock_value']:,.2f}, Retail: ${stats['total_retail_value']:,.2f}")
        print(f"         → Low stock: {stats['low_stock_count']}, Out of stock: {stats['out_of_stock_count']}")

    # ── Auth Required Check ───────────────────────────────────────────
    print("\n=== AUTH ENFORCEMENT ===")

    r = c.get("/api/v1/categories/")
    test("Categories require auth", r, 401)

    r = c.get("/api/v1/products/")
    test("Products require auth", r, 401)

    r = c.get("/api/v1/products/stats")
    test("Stats require auth", r, 401)

    # ── Summary ───────────────────────────────────────────────────────
    total = passed + failed
    print(f"\n{'='*50}")
    print(f"  Results: {passed}/{total} passed, {failed} failed")
    print(f"{'='*50}")

    sys.exit(0 if failed == 0 else 1)
