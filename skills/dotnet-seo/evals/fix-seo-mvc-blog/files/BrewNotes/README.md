# BrewNotes

A small coffee blog built with ASP.NET Core MVC (.NET 10).

- Run locally: `dotnet run --project src/BrewNotes.Web` (https://localhost:5001)
- Tests: `dotnet test`
- Production: Docker container on Linux behind nginx, which terminates TLS and proxies to the
  container on port 8080. Public address: https://brewnotes.example (no www).
