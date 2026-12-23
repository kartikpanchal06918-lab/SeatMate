
import json
import re
import urllib.parse
import urllib.request
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from movies.models import Movie


TMDB_SEARCH_URL = "https://api.themoviedb.org/3/search/movie"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"


def normalize_title(title):
    return re.sub(r"[^a-z0-9]", "", title.lower())


class Command(BaseCommand):
    help = "Fetch and save missing movie posters from TMDB."

    def handle(self, *args, **options):
        api_key = getattr(settings, "TMDB_API_KEY", None)

        if not api_key:
            raise CommandError("TMDB_API_KEY is missing from Django settings.")

        movies = Movie.objects.filter(poster="")

        if not movies.exists():
            self.stdout.write(self.style.WARNING(
                "No movies with missing posters were found."
            ))
            return

        success = 0
        skipped = 0

        for movie in movies:
            self.stdout.write(f"\nSearching: {movie.title}")

            try:
                params = urllib.parse.urlencode({
                    "api_key": api_key,
                    "query": movie.title,
                    "include_adult": "false",
                    "language": "en-US",
                })

                request = urllib.request.Request(
                    f"{TMDB_SEARCH_URL}?{params}",
                    headers={"User-Agent": "SeatMate/1.0"}
                )

                with urllib.request.urlopen(request, timeout=20) as response:
                    data = json.loads(response.read().decode("utf-8"))

                results = data.get("results", [])
                target = normalize_title(movie.title)

                match = next(
                    (
                        item for item in results
                        if normalize_title(item.get("title", "")) == target
                        or normalize_title(item.get("original_title", "")) == target
                    ),
                    None
                )

                if not match:
                    self.stdout.write(self.style.WARNING(
                        f"No exact TMDB match found: {movie.title}"
                    ))
                    skipped += 1
                    continue

                poster_path = match.get("poster_path")

                if not poster_path:
                    self.stdout.write(self.style.WARNING(
                        f"TMDB has no poster for: {movie.title}"
                    ))
                    skipped += 1
                    continue

                image_url = TMDB_IMAGE_BASE + poster_path
                image_request = urllib.request.Request(
                    image_url,
                    headers={"User-Agent": "SeatMate/1.0"}
                )

                with urllib.request.urlopen(
                    image_request, timeout=30
                ) as response:
                    image_data = response.read()

                filename = f"tmdb_{movie.pk}.jpg"

                movie.poster.save(
                    filename,
                    ContentFile(image_data),
                    save=True
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Poster saved: {movie.title}"
                ))
                success += 1

            except (HTTPError, URLError, TimeoutError, ValueError) as error:
                self.stdout.write(self.style.ERROR(
                    f"Failed: {movie.title} — {error}"
                ))
                skipped += 1

        self.stdout.write("\n------------------------------")
        self.stdout.write(self.style.SUCCESS(
            f"Posters downloaded: {success}"
        ))
        self.stdout.write(self.style.WARNING(
            f"Skipped or failed: {skipped}"
        ))
        self.stdout.write("------------------------------")
