# first line: 21
@memory.cache
def dixi_get(url):
    response = requests.get(url, headers=headers)
    ans = response.text

    start_res = ans.find("initElementData") + len("initElementData") + 1
    ans = ans[start_res:]
    end_res = ans.find("})") + 1
    ans = ans[:end_res]

    json_res = json.loads(ans)
    # .encode('latin-1').decode('unicode-escape')
    return json_res
