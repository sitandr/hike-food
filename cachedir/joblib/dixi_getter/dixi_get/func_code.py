# first line: 21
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
