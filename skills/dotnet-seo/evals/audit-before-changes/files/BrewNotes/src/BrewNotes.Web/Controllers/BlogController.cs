using BrewNotes.Web.Data;
using Microsoft.AspNetCore.Mvc;

namespace BrewNotes.Web.Controllers;

public class BlogController(PostStore store) : Controller
{
    private const int PageSize = 3;

    [HttpGet("blog")]
    public IActionResult Index(int page = 1)
    {
        var all = store.All().ToList();
        ViewBag.Page = page;
        ViewBag.HasMore = all.Count > page * PageSize;
        ViewBag.Heading = "All notes";
        return View(all.Skip((page - 1) * PageSize).Take(PageSize).ToList());
    }

    [HttpGet("blog/{slug}")]
    public IActionResult Post(string slug)
    {
        var post = store.FindBySlug(slug);
        if (post == null) return View("NotFound");
        return View(post);
    }

    [HttpGet("blog/tag/{tag}")]
    public IActionResult Tag(string tag)
    {
        ViewBag.Heading = "Tagged " + tag;
        ViewBag.Page = 1;
        ViewBag.HasMore = false;
        return View("Index", store.ByTag(tag).ToList());
    }

    [HttpGet("blog/search")]
    public IActionResult Search(string? q)
    {
        ViewBag.Heading = "Search: " + q;
        ViewBag.Page = 1;
        ViewBag.HasMore = false;
        return View("Index", store.Search(q).ToList());
    }
}
