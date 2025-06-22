import requests


import translators as ts

translate = ts.translate_text("гречневая мука", from_language="ru", translator="alibaba")


api_url = "https://api.calorieninjas.com/v1/nutrition?query="
print(translate)
query = "100g " + translate
response = requests.get(api_url + query, headers={"origin": "https://calorieninjas.com", "priority": "u=1, i"}, timeout=10)
if response.status_code == requests.codes.ok:
    print(response.text)
else:
    print("Error:", response.status_code, response.text)