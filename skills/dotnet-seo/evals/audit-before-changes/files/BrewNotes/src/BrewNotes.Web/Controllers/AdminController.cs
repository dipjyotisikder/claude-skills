using Microsoft.AspNetCore.Mvc;

namespace BrewNotes.Web.Controllers;

public class AdminController : Controller
{
    public IActionResult Index() => View();
}
