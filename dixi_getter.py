from dataclasses import dataclass
import requests
import json
import sys
from joblib import Memory

memory = Memory("cachedir")

sys.stdout.reconfigure(encoding="utf-8")  # type: ignore

headers = {
    "Cookie": open("cookie.txt", encoding="utf-8").read().strip(),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "Host": "dixy.ru",
    "Referer": "https://dixy.ru",
    "Sec-Ch-Ua": '"Chromium";v="136", "Microsoft Edge";v="136", "Not.A/Brand";v="99"',
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36 Edg/136.0.0.0",
}


@memory.cache
def dixi_get(url):
    response = requests.get(url, headers=headers, timeout=10)
    ans = response.text
    print(response)
    assert "initElementData" in ans

    start_res = ans.find("initElementData") + len("initElementData") + 1
    ans = ans[start_res:]
    end_res = ans.find(',"renderedProps"')
    ans = ans[:end_res] + "}"

    json_res = json.loads(ans)
    # .encode('latin-1').decode('unicode-escape')
    return json_res


@dataclass
class DixiFood:
    title: str
    food_value: list[float]
    cost: float
    weight: float
    text: str


def dixi_get_processed(url):
    result = dixi_get(url)
    title = result["title"]
    food_value_before = result["food_price"]  # if result["has_food_price"] else None
    food_value = []
    assert list(map(lambda it: it["name"], food_value_before)) == [
        "Калории",
        "Белки",
        "Жиры",
        "Углеводы",
    ]
    for item in food_value_before:
        food_value.append(float(item["value"].strip("г")))
    cost = float(result["priceSimple"])
    weight = float(result["weight"].strip("гр"))
    text = result["text"]

    return DixiFood(
        title=title, food_value=food_value, cost=cost, weight=weight, text=text
    )
    # ещё есть oldPriceSimple


# print(dixi_get("https://dixy.ru/catalog/zamorojennye-produkty/blinchiki-syrniki/2000110199/"))
# print(dixi_get("https://dixy.ru/catalog/chay-kofe-kakao/chay-chernyy/2000175074/"))
