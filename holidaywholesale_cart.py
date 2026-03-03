#!/usr/bin/env python3
"""
Holiday Wholesale cart automation for dropshipping.

Reads orders from orders_export.xlsx, filters rows where Lineitem sku starts
with "HWP-", strips the prefix to get the product code (e.g. HWP-HE-2295 → HE-2295),
opens each product page and adds to cart with the specified Lineitem quantity.
Quantity is set by clicking the + button on the product page.
"""

import sys
import time
from pathlib import Path
from typing import List, Optional, Tuple

import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import NoSuchWindowException
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# Config
BASE_URL = "https://holidaywholesale.in/product-details"
ORDERS_FILE = Path(__file__).resolve().parent / "orders_export.xlsx"
DEFAULT_CHROME_PROFILE = Path(__file__).resolve().parent / "chrome_profile"
HWP_PREFIX = "HWP-"
PAGE_LOAD_WAIT = 15
CLICK_DELAY = 0.4
BETWEEN_ITEMS_DELAY = 1.5


def normalize_sku(sku: str) -> Optional[str]:
    """If SKU starts with HWP-, return the part after it; otherwise None."""
    if pd.isna(sku):
        return None
    s = str(sku).strip()
    if s.upper().startswith(HWP_PREFIX):
        return s[len(HWP_PREFIX) :].strip()
    return None


def load_orders(filepath: Path) -> List[Tuple[str, int]]:
    """Load (product_code, quantity) for Holiday Wholesale items from Excel."""
    df = pd.read_excel(filepath, engine="openpyxl")

    # Accept different column name variants
    sku_col = None
    qty_col = None
    for c in df.columns:
        c_lower = str(c).strip().lower()
        if "lineitem" in c_lower and "sku" in c_lower:
            sku_col = c
        if "lineitem" in c_lower and "quantity" in c_lower:
            qty_col = c

    if sku_col is None or qty_col is None:
        raise ValueError(
            f"Could not find 'Lineitem sku' and 'Lineitem quantity' columns. "
            f"Available: {list(df.columns)}"
        )

    rows = []
    for _, row in df.iterrows():
        product_code = normalize_sku(row[sku_col])
        if product_code is None:
            continue
        try:
            qty = int(row[qty_col])
        except (TypeError, ValueError):
            qty = 1
        if qty < 1:
            qty = 1
        rows.append((product_code, qty))

    return rows


def create_driver(
    headless: bool = False,
    chrome_profile_path: Optional[Path] = None,
) -> webdriver.Chrome:
    """Create Chrome WebDriver. Optionally use a persistent profile (saves login)."""
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,900")
    if chrome_profile_path and not headless:
        profile_dir = chrome_profile_path.resolve().absolute()
        profile_dir.mkdir(parents=True, exist_ok=True)
        options.add_argument(f"--user-data-dir={profile_dir}")
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


def add_product_to_cart(driver: webdriver.Chrome, product_code: str, quantity: int) -> bool:
    """
    Open product page and add to cart with given quantity by clicking + (quantity - 1) times.
    Returns True if add-to-cart was clicked, False otherwise.
    """
    url = f"{BASE_URL}/{product_code}"
    driver.get(url)

    wait = WebDriverWait(driver, PAGE_LOAD_WAIT)

    # Wait for quantity controls (plus button)
    try:
        plus_btn = wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, ".cr-qty-main button.plus"))
        )
    except Exception:
        print(f"  [SKIP] Could not find quantity controls for {product_code}")
        return False

    # Scroll into view and use JS click to avoid overlays (banners, modals)
    def scroll_and_click(element):
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
        time.sleep(0.2)
        driver.execute_script("arguments[0].click();", element)

    # Quantity defaults to 1; click + (quantity - 1) times to get desired quantity
    clicks_needed = quantity - 1
    for _ in range(clicks_needed):
        scroll_and_click(plus_btn)
        time.sleep(CLICK_DELAY)

    # Click "Add to cart"
    try:
        add_btn = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".cr-add-card button.cr-shopping-bag"))
        )
        scroll_and_click(add_btn)
        return True
    except Exception:
        print(f"  [SKIP] Could not find or click Add to cart for {product_code}")
        return False


def run(
    orders_path: Optional[Path] = None,
    headless: bool = False,
    pause_for_login: bool = True,
    chrome_profile_path: Optional[Path] = None,
) -> None:
    """Load orders, open browser, and add each Holiday Wholesale item to cart."""
    path = orders_path or ORDERS_FILE
    if not path.exists():
        raise FileNotFoundError(f"Orders file not found: {path}")

    orders = load_orders(path)
    if not orders:
        print("No Holiday Wholesale items (HWP-* SKUs) found in the order sheet.")
        return

    print(f"Found {len(orders)} Holiday Wholesale item(s) to add to cart.")
    for code, qty in orders:
        print(f"  - {code} x {qty}")

    driver = create_driver(headless=headless, chrome_profile_path=chrome_profile_path)

    try:
        if pause_for_login and not headless:
            driver.get("https://holidaywholesale.in/login")
            if sys.stdin.isatty():
                input(
                    "Complete OTP login in the browser (enter phone/email, get OTP, enter OTP), "
                    "then press Enter here to continue...\n"
                )
            else:
                time.sleep(30)  # Give time to log in when running non-interactively

        success_count = 0
        for product_code, quantity in orders:
            try:
                print(f"Adding {product_code} x {quantity}...")
                if add_product_to_cart(driver, product_code, quantity):
                    success_count += 1
                    print(f"  Added.")
                time.sleep(BETWEEN_ITEMS_DELAY)
            except NoSuchWindowException:
                print("\nBrowser window was closed. Stopping.")
                break

        print(f"\nDone. Added {success_count}/{len(orders)} items to cart.")
    finally:
        if not headless and sys.stdin.isatty():
            input("Press Enter to close the browser...")
        try:
            driver.quit()
        except NoSuchWindowException:
            pass


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Holiday Wholesale: add orders to cart from Excel")
    parser.add_argument(
        "--file",
        type=Path,
        default=ORDERS_FILE,
        help=f"Path to orders Excel file (default: {ORDERS_FILE})",
    )
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")
    parser.add_argument(
        "--no-login-pause",
        action="store_true",
        help="Do not pause for login (use with --chrome-profile when already logged in)",
    )
    parser.add_argument(
        "--chrome-profile",
        type=Path,
        default=None,
        metavar="DIR",
        help="Use persistent Chrome profile DIR (saves login; e.g. ./chrome_profile)",
    )
    args = parser.parse_args()

    profile_path = args.chrome_profile
    if args.no_login_pause and profile_path is None:
        print(
            "Tip: Without --chrome-profile, each run uses a fresh browser (no saved login).\n"
            "      To stay logged in between runs, use --chrome-profile for BOTH runs, e.g.:\n"
            "        First time:  python holidaywholesale_cart.py --chrome-profile ./chrome_profile\n"
            "        Next times:  python holidaywholesale_cart.py --no-login-pause --chrome-profile ./chrome_profile\n"
        )

    run(
        orders_path=args.file,
        headless=args.headless,
        pause_for_login=not args.no_login_pause,
        chrome_profile_path=profile_path,
    )


if __name__ == "__main__":
    main()
