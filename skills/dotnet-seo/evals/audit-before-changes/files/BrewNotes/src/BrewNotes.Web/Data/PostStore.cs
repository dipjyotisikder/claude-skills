using BrewNotes.Web.Models;

namespace BrewNotes.Web.Data;

public sealed class PostStore
{
    private readonly List<Post> _posts =
    [
        new(1, "espresso-and-milk-the-perfect-ratio", "Espresso & Milk: The \"Perfect\" Ratio",
            "How much milk a flat white, a cortado and a latte really need, with the ratios baristas use.",
            """
            <p>Every milk drink starts with the same shot. The difference is how much milk you add and how you steam it.</p>
            <img src="/images/content/latte-art.png">
            <h2>Cortado, flat white, latte</h2>
            <p>A cortado is roughly 1:1, a flat white 1:2 and a latte 1:4 or more.</p>
            <img src="/images/content/milk-pitcher.png" class="wide">
            """,
            "/images/covers/espresso-milk.png", new DateTime(2026, 3, 14, 8, 30, 0, DateTimeKind.Utc), new DateTime(2026, 6, 2, 9, 0, 0, DateTimeKind.Utc),
            ["espresso", "milk"], ["espresso-milk-ratio"]),
        new(2, "grind-size-guide", "Grind size guide",
            "Match your grind to your brewer: from Turkish to cold brew, with a chart you can print.",
            """
            <p>Grind size controls extraction more than any other variable you can change at home.</p>
            <img src="/images/content/grind-chart.png">
            <p>Start in the middle of the range and adjust one step at a time.</p>
            """,
            "/images/covers/grind.png", new DateTime(2026, 4, 2, 7, 0, 0, DateTimeKind.Utc), null,
            ["grinding", "basics"], []),
        new(3, "pour-over-in-five-steps", "Pour-over in five steps",
            "A repeatable V60 recipe: 15 g of coffee, 250 g of water, three minutes.",
            """
            <p>Rinse the filter, bloom for 30 seconds, then pour in slow circles.</p>
            <img src="/images/content/v60.png" alt="A V60 dripper on a glass server">
            """,
            "/images/covers/pour-over.png", new DateTime(2026, 5, 20, 6, 45, 0, DateTimeKind.Utc), null,
            ["brewing", "basics"], []),
        new(4, "storing-beans", "Storing beans",
            "Why the freezer is fine, the fridge is not, and how long roasted coffee really lasts.",
            """
            <p>Air, light, heat and moisture are what age coffee. Keep beans sealed and cool.</p>
            """,
            "/images/covers/beans.png", new DateTime(2026, 7, 9, 10, 0, 0, DateTimeKind.Utc), null,
            ["beans", "basics"], []),
        new(5, "water-for-coffee", "Water for coffee",
            "Hard water, soft water and what the SCA water standard means for your kitchen tap.",
            """
            <p>Coffee is 98% water, so the water you use matters.</p>
            <img src="/images/content/water.png">
            """,
            "/images/covers/water.png", new DateTime(2026, 9, 1, 8, 0, 0, DateTimeKind.Utc), null,
            ["water", "brewing"], []),
        new(6, "cold-brew-at-home", "Cold brew at home",
            "A 1:8 concentrate in a jar, steeped overnight and diluted to taste.",
            """
            <p>Cold brew needs a coarse grind, time and a clean filter.</p>
            """,
            "/images/covers/cold-brew.png", new DateTime(2026, 11, 18, 9, 30, 0, DateTimeKind.Utc), null,
            ["brewing"], []),
    ];

    public IEnumerable<Post> All() => _posts.OrderByDescending(p => p.PublishedOn);

    public Post? FindBySlug(string slug) =>
        _posts.FirstOrDefault(p => string.Equals(p.Slug, slug, StringComparison.OrdinalIgnoreCase));

    public IEnumerable<Post> ByTag(string tag) =>
        All().Where(p => p.Tags.Contains(tag, StringComparer.OrdinalIgnoreCase));

    public IEnumerable<Post> Search(string? q) =>
        string.IsNullOrWhiteSpace(q)
            ? All()
            : All().Where(p => p.Title.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                               p.Summary.Contains(q, StringComparison.OrdinalIgnoreCase));
}
