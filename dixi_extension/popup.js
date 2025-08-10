var url;

document.getElementById("saveData").addEventListener("click", () => {
    chrome.storage.local.get(["dixi_data"]).then((result) => {
        let name = document.getElementById("productNameInput").value.replace(" ", "_")
        let volume = document.getElementById("productVolumeInput").value
        let servings = document.getElementById("productServingsInput").value
        data = `
${name}:
\tdixi: "${url}"\n`
        if (volume != "") {
            data += `\tvolume: ${volume}\n`
        }
        
        if (document.getElementById("weighty").checked) {
            data += `\tservings: null\n`
        } else if (servings != "") {
            data += `\tservings: ${servings}\n`
        }
        chrome.storage.local.set({ "dixi_data": result.dixi_data + data + "\n" })
    })
})


document.getElementById("weighty").addEventListener("input", () => {
    document.getElementById('productServingsInput').style.display = document.getElementById("weighty").checked ? 'none' : 'inline'
})

document.getElementById("clear").addEventListener("click", () => {
    chrome.storage.local.set({ "dixi_data": " " })
})

document.getElementById("exportData").addEventListener("click", () => {
    chrome.storage.local.get(["dixi_data"]).then((result) => {
        navigator.clipboard.writeText(result.dixi_data)
    })
})


document.addEventListener("DOMContentLoaded", () => {
    let browserObject = chrome;
    let title;
	browserObject.tabs.query({currentWindow: true, active: true}, async function(tabs) {
		title = tabs[0].title;
        url = tabs[0].url;
        document.getElementById("productNameInput").value = title.split(" ")[0]

        document.getElementById("Cookie").addEventListener("click", async () => {
            const cookies = await chrome.cookies.getAll({ url });
            navigator.clipboard.writeText(cookies.map(c => c.name + "=" + c.value + ";").join(""))
        })
	});

    

});