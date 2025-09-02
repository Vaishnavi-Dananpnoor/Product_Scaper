import json
import os
from playwright.sync_api import sync_playwright, TimeoutError, Playwright


BASE_URL = "https://hiring.idenhq.com"
LOGIN_URL = BASE_URL   # ✅ homepage handles login
PRODUCTS_TABLE_URL = f"{BASE_URL}/instructions"
USERNAME = "vaishnavi.baswaraj@campusuvce.in"
PASSWORD = "EL6pzFgZ"
SESSION_FILE = "session.json"


SELECTORS = {
    "dashboard_tools_accordion": 'button[data-testid="tools-accordion"]',
    "data_visualization_section": 'div[data-testid="data-visualization-panel"]',
    "inventory_management_panel": 'div[data-testid="inventory-management-panel"]',
    "view_products_link": 'a[data-testid="product-inventory-link"]',

    "login_form": 'form',
    "username_input": 'input#email',
    "password_input": 'input#password',
    "login_button": 'text=Sign in',

    "product_table": 'table[data-testid="product-table"]',
    "table_rows": 'table[data-testid="product-table"] tbody tr',
    "pagination_next_button": 'button[data-testid="pagination-next"]:not([disabled])',
}

def get_session_context(playwright: Playwright):
    if os.path.exists(SESSION_FILE):
        print("Attempting to load existing session...")
        return playwright.chromium.launch(headless=False).new_context(
            storage_state=SESSION_FILE
        )
    else:
        print("No session found. A new session will be created.")
        return playwright.chromium.launch(headless=False).new_context()

def authenticate_and_save_session(page):
    print("Navigating to login page...")
    try:
        page.goto(LOGIN_URL, wait_until="domcontentloaded")
        page.wait_for_selector(SELECTORS["login_form"], state="visible", timeout=10000)

        print("Authenticating with credentials...")
        page.fill(SELECTORS["username_input"], USERNAME)
        page.fill(SELECTORS["password_input"], PASSWORD)
        page.click(SELECTORS["login_button"])

      
        page.wait_for_selector("text=Iden Challenge Instructions", timeout=15000)
        print("Authentication successful!")

        page.context.storage_state(path=SESSION_FILE)
        print(f"Session saved to '{SESSION_FILE}' for future use.")
        return True
    except TimeoutError:
        print("Authentication failed or page took too long to load.")
        return False
    except Exception as e:
        print(f"An error occurred during authentication: {e}")
        return False

def navigate_to_product_table(page):
    try:
        print("Navigating to the product inventory page...")

      
        try:
            launch_button = page.query_selector("text=Launch Challenge")
            if launch_button:
                launch_button.click()
                print("Clicked 'Launch Challenge'.")
                page.wait_for_load_state("networkidle")
        except Exception:
            print("No Launch Challenge button found, continuing...")

        page.wait_for_selector("table", state="visible", timeout=20000)
        page.screenshot(path="product_table.png")
        print("Product table is now visible. Saved screenshot: product_table.png")
        return True

    except TimeoutError:
        print("Navigation failed. Product table not found in time.")
        page.screenshot(path="navigation_failed.png")
        print("Saved screenshot: navigation_failed.png")
        return False
    except Exception as e:
        print(f"An error occurred during navigation: {e}")
        page.screenshot(path="navigation_error.png")
        print("Saved screenshot: navigation_error.png")
        return False
def scrape_product_data(page, output_file="products.json"):
    
    all_products = []

    try:
        # Wait for table
        page.wait_for_selector("table", state="visible", timeout=30000)
        table = page.query_selector("table")

        # Get headers
        headers = [th.inner_text().strip() for th in table.query_selector_all("thead tr th")]
        print(f"Detected headers: {headers}")

        prev_count = 0
        stable_iterations = 0
        max_stable = 5  # scroll 5 times with no new rows to stop

        while True:
            rows = table.query_selector_all("tbody tr")
            current_count = len(rows)

            if current_count > prev_count:
                print(f"Loaded {current_count} rows so far...")
                prev_count = current_count
                stable_iterations = 0

                # Extract all rows
                all_products = []
                for row in rows:
                    cols = row.query_selector_all("td")
                    values = [col.inner_text().strip() for col in cols]
                    product = dict(zip(headers, values)) if headers else values
                    all_products.append(product)

                
                export_to_json(all_products, filename=output_file)

            else:
                stable_iterations += 1

          
            try:
                page.evaluate("window.scrollBy(0, document.body.scrollHeight)")
                page.wait_for_timeout(1500)
            except Exception as e:
                print(f" Scroll failed (page may have closed): {e}")
                break

            if stable_iterations >= max_stable:
                break

        print(f"Finished scrolling. Total products collected: {len(all_products)}")
        return all_products

    except Exception as e:
        print(f"Error scraping product data: {e}")
        return all_products


def export_to_json(data, filename="products.json"):
    """
    Exports the collected data to a JSON file (always overwrites).
    """
    try:
        with open(filename, "w", encoding="utf-8") as f:   
            json.dump(data, f, indent=4)
        abs_path = os.path.abspath(filename)
        print(f"Successfully exported {len(data)} products to '{abs_path}'.")
    except Exception as e:
        print(f"Failed to export data to JSON: {e}")

def main():
    with sync_playwright() as p:
        context = get_session_context(p)
        page = context.new_page()

        try:
            try:
                page.goto(PRODUCTS_TABLE_URL, wait_until="domcontentloaded")
                page.wait_for_selector("text=Iden Challenge Instructions", timeout=5000)
                print("Session is valid and ready to use.")
            except TimeoutError:
                print("Session is invalid or expired. Re-authenticating...")
                if not authenticate_and_save_session(page):
                    print("Failed to authenticate. Exiting.")
                    context.close()
                    return

            if not navigate_to_product_table(page):
                print("Failed to navigate to the product table. Exiting.")
                context.close()
                return

            product_data = scrape_product_data(page)
            export_to_json(product_data)

        except Exception as e:
            print(f"An unexpected error occurred during execution: {e}")
            import traceback
            traceback.print_exc()
        finally:
         
         print("Scraping finished. Browser will stay open until you manually close it.")

    try:
        while not page.is_closed():
            page.wait_for_timeout(1000)
    except KeyboardInterrupt:
        print("Interrupted by user.")

    try:
        if not context.is_closed():
            context.close()
    except Exception:
        pass  

    print("Browser closed, exiting script.")

if _name_ == "_main_":
    main()