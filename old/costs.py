from bs4 import BeautifulSoup

product = "манго свежее"
shops = "retailerUuid=94d987b8-42c3-11e6-9419-52540010b608&retailerUuid=94d985de-42c3-11e6-9419-52540010b608"
url = f"https://edadeal.ru/sankt-peterburg/offers/search?keywords={product}&{shops}&sort=%2BpriceNew"

print(url)

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.common.exceptions import TimeoutException
import subprocess

options = Options()
options.add_argument("--headless")  # Enable headless mode
# options.add_argument("--window-size=1920,1200")  # Set the window si

# service = webdriver.ChromeService(service_args=["--log-level=SEVERE"], log_output=subprocess.STDOUT)

# Initialize the Chrome driver
driver = webdriver.Chrome(options=options)

# Navigate to the URL
driver.get(url)
delay = 9  # seconds
try:
    myElem = WebDriverWait(driver, delay).until(
        EC.presence_of_all_elements_located((By.CLASS_NAME, "b-money__baseunit"))
    )
except TimeoutException:
    print("Loading took too much time!")

# Set the path to the Chromedriver
# DRIVER_PATH = '/path/to/chromedriver'
i = 0
for element in driver.find_elements(By.CLASS_NAME, "p-dsk-offers-search__card"):
    if not element.is_displayed():
        continue
    print(
        element.find_element(By.CLASS_NAME, "b-srch-card__card-link").get_attribute(
            "href"
        )
    )
    subunits = element.find_elements(By.CLASS_NAME, "b-money__subunit")
    subunits = "0" if len(subunits) == 0 else subunits[0].text

    if len(units := element.find_elements(By.CLASS_NAME, "b-money__baseunit")) == 0:
        print("No price...")
        continue

    print(units[0].text + "." + subunits)
    print(element.find_element(By.CLASS_NAME, "b-srch-card__title").text)


# It's a good practice to close the browser when done
driver.quit()
