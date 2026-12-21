
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from urllib.request import urlopen
import json

# AWS Load Balancer URL
BASE_URL = "http://plant-nursery-alb-1025149144.ap-south-1.elb.amazonaws.com"

# Start Chrome
driver = webdriver.Chrome()
wait = WebDriverWait(driver, 20)

passed = 0
failed = 0


# Function to display test results
def check(condition, message):
    global passed, failed

    if condition:
        passed += 1
        print("PASS:", message)
    else:
        failed += 1
        print("FAIL:", message)


try:
    print("\n===== PLANT NURSERY SELENIUM TESTS =====\n")

    # TEST 1: Open the application
    driver.get(BASE_URL)

    wait.until(
        EC.visibility_of_element_located((By.TAG_NAME, "body"))
    )

    check(
        "Evergreen" in driver.title,
        "Page title contains Evergreen"
    )

    check(
        driver.current_url.startswith(BASE_URL),
        "Application opened through AWS Load Balancer"
    )

    # TEST 2: Check that the page contains visible text
    page_text = driver.find_element(By.TAG_NAME, "body").text

    check(
        len(page_text.strip()) > 0,
        "Page contains visible text"
    )

    # TEST 3: Check nursery or dashboard content
    nursery_words = ["Plant", "Plants", "Nursery", "Dashboard"]

    found_words = [
        word for word in nursery_words
        if word.lower() in page_text.lower()
    ]

    check(
        len(found_words) > 0,
        "Plant nursery or dashboard content is displayed"
    )

    if found_words:
        print("Content found:", ", ".join(found_words))

    # TEST 4: Check visible navigation links and buttons
    links = driver.find_elements(By.TAG_NAME, "a")
    buttons = driver.find_elements(By.TAG_NAME, "button")

    visible_links = [
        item for item in links
        if item.is_displayed() and item.text.strip()
    ]

    visible_buttons = [
        item for item in buttons
        if item.is_displayed() and item.text.strip()
    ]

    check(
        len(visible_links) + len(visible_buttons) > 0,
        "At least one visible link or button exists"
    )

    if visible_links:
        print(
            "Visible links:",
            ", ".join(item.text.strip() for item in visible_links)
        )

    if visible_buttons:
        print(
            "Visible buttons:",
            ", ".join(item.text.strip() for item in visible_buttons)
        )

    # TEST 5: Check backend health API
    try:
        with urlopen(BASE_URL + "/api/health", timeout=10) as response:
            health_data = json.loads(
                response.read().decode("utf-8")
            )

            check(
                response.status == 200,
                "Backend health API returns HTTP 200"
            )

            check(
                health_data.get("status") == "ok",
                "Backend reports status OK"
            )

            print("API response:", health_data)

    except Exception as error:
        check(False, "Backend health API is accessible")
        print("API error:", error)

finally:
    # Display final results
    print("\n===== TEST SUMMARY =====")
    print("Passed:", passed)
    print("Failed:", failed)

    driver.quit()

    if failed == 0:
        print("RESULT: ALL TESTS PASSED")
    else:
        print("RESULT: SOME TESTS FAILED")
