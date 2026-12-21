document.addEventListener("DOMContentLoaded", function () {
    var button = document.getElementById("load-more");
    if (!button) return;
    button.addEventListener("click", async function () {
        var page = button.getAttribute("data-next-page");
        var response = await fetch("/blog?page=" + page);
        var html = await response.text();
        var doc = new DOMParser().parseFromString(html, "text/html");
        var list = doc.getElementById("post-list");
        if (list) document.getElementById("post-list").insertAdjacentHTML("beforeend", list.innerHTML);
        var next = doc.getElementById("load-more");
        if (next) button.setAttribute("data-next-page", next.getAttribute("data-next-page"));
        else button.remove();
    });
});
