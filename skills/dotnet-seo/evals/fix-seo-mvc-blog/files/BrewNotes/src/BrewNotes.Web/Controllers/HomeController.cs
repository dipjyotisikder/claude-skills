using BrewNotes.Web.Data;
using Microsoft.AspNetCore.Mvc;

namespace BrewNotes.Web.Controllers;

public class HomeController(PostStore store) : Controller
{
    public IActionResult Index() => View(store.All().Take(3).ToList());

    public IActionResult About() => View();

    public IActionResult Error(int? code)
    {
        ViewBag.Code = code;
        return View();
    }
}
