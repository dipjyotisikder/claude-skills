namespace BrewNotes.Web.Models;

public sealed record Post(
    int Id,
    string Slug,
    string Title,
    string Summary,
    string Body,
    string CoverImage,
    DateTime PublishedOn,
    DateTime? UpdatedOn,
    string[] Tags,
    string[] PreviousSlugs);
