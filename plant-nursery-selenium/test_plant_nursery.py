from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from urllib.request import urlopen
import json
import time

BASE_URL = "http://localhost:8081"

driver = webdriver.Chrome()
wait = WebDriverWait(driver, 20)

passed = 0
failed = 0


def check(condition, message):
    global passed, failed

    if condition:
        passed += 1
        print("PASS:", message)
    else:
        failed += 1
        print("FAIL:", message)


def get_api_data(endpoint):
    last_error = None

    for attempt in range(3):
        try:
            with urlopen(BASE_URL + endpoint, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
                return response.status, data

        except Exception as error:
            last_error = error
            print(f"Attempt {attempt + 1}/3 failed: {error}")
            time.sleep(2)

    raise last_error


try:
    print("\n===== PLANT NURSERY SELENIUM TESTS =====\n")

    # TEST 1: Application loading
    driver.get(BASE_URL)

    wait.until(
        EC.visibility_of_element_located((By.TAG_NAME, "body"))
    )

    check(
        driver.title.strip() != "",
        "Application page has a title"
    )

    check(
        "localhost:8081" in driver.current_url,
        "Application opened through Kubernetes port forwarding"
    )

    # TEST 2: Visible application content
    page_text = driver.find_element(By.TAG_NAME, "body").text

    check(
        len(page_text.strip()) > 0,
        "Application displays visible content"
    )

    nursery_words = ["Plant", "Plants", "Nursery", "Dashboard"]

    found_words = [
        word for word in nursery_words
        if word.lower() in page_text.lower()
    ]

    check(
        len(found_words) > 0,
        "Plant Nursery or Dashboard content is displayed"
    )

    print("Content found:", ", ".join(found_words))

    # TEST 3: Navigation elements
    links = driver.find_elements(By.TAG_NAME, "a")
    buttons = driver.find_elements(By.TAG_NAME, "button")

    visible_elements = [
        item for item in links + buttons
        if item.is_displayed() and item.text.strip()
    ]

    check(
        len(visible_elements) > 0,
        "Visible navigation links or buttons exist"
    )

    # TEST 4: Backend health API with retries
    try:
        status, health_data = get_api_data("/api/health")

        check(
            status == 200,
            "Backend health API returns HTTP 200"
        )

        check(
            health_data.get("status") == "ok",
            "Backend reports status OK"
        )

        print("Health API response:", health_data)

    except Exception as error:
        check(False, "Backend health API is accessible")
        print("Health API error:", error)

    # TEST 5: Database-backed dashboard API
    try:
        status, dashboard_data = get_api_data("/api/dashboard")

        check(
            status == 200,
            "Dashboard API returns HTTP 200"
        )

        expected_keys = [
            "varieties",
            "stock",
            "low_stock",
            "revenue"
        ]

        check(
            all(key in dashboard_data for key in expected_keys),
            "Dashboard API returns expected database fields"
        )

        print("Dashboard API response:", dashboard_data)

    except Exception as error:
        check(False, "Dashboard API is accessible")
        print("Dashboard API error:", error)

finally:
    print("\n===== TEST SUMMARY =====")
    print("Passed:", passed)
    print("Failed:", failed)

    driver.quit()

    if failed == 0:
        print("\nRESULT: ALL TESTS PASSED")
    else:
        print("\nRESULT: SOME TESTS FAILED")
