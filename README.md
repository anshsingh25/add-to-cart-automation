# Dropshipping automation – Holiday Wholesale

Automates adding Holiday Wholesale products to cart from an order export Excel file.

## How it works

1. Reads **orders_export.xlsx** (or a file you specify).
2. Finds rows where **Lineitem sku** starts with `HWP-` (e.g. `HWP-HE-2295`).
3. For each such row:
   - Strips the `HWP-` prefix → product code (e.g. `HE-2295`).
   - Opens `https://holidaywholesale.in/product-details/{product_code}`.
   - Sets quantity by clicking the **+** button (so quantity matches **Lineitem quantity**).
   - Clicks **Add to cart**.

## Setup

1. **Python 3.9+** installed.
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Chrome browser installed (ChromeDriver is installed automatically via `webdriver-manager`).

## Usage

```bash
# Default: use orders_export.xlsx in the same folder, pause for you to log in
python holidaywholesale_cart.py

# Use a different Excel file
python holidaywholesale_cart.py --file path/to/orders.xlsx

# Run without pausing for login (e.g. you’re already logged in in a previous run)
python holidaywholesale_cart.py --no-login-pause --chrome-profile ./chrome_profile

# Run browser in headless mode (no visible window)
python holidaywholesale_cart.py --headless
```

**Note:** The site shows “To proceed with adding items to your cart, kindly register or log in.” So the first time you run (without `--headless`), the script opens the login page and waits for you to log in and press Enter before it starts adding items.

**Log in once, then reuse:** Use **the same Chrome profile** for both runs. 1) First time: `python holidaywholesale_cart.py --chrome-profile ./chrome_profile` — complete OTP login, press Enter (session saved in ./chrome_profile). 2) Next times: `python holidaywholesale_cart.py --no-login-pause --chrome-profile ./chrome_profile` — you stay logged in. Without --chrome-profile, each run is a new browser and the site will ask for login again.

## Excel format

The script looks for columns (names are matched case-insensitively):

- **Lineitem sku** – e.g. `HWP-HE-2295` (only rows starting with `HWP-` are processed).
- **Lineitem quantity** – number of units to add to cart.

Other columns are ignored.

## Example

| Lineitem sku  | Lineitem quantity |
|---------------|-------------------|
| HWP-HE-2295   | 3                 |
| HWP-HE-2679   | 1                 |

Result: opens HE-2295, sets quantity to 3 (clicks + twice), adds to cart; then opens HE-2679, quantity 1, adds to cart.
# add-to-cart-automation
