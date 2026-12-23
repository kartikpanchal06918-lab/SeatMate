
import json
import re
import urllib.parse
import urllib.request
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from movies.models import Movie


TMDB_SEARCH_URL = "https://api.themoviedb.org/3/search/movie"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"


def normalize_title(title):
    return re.sub(r"[^a-z0-9]", "", title.lower())


class Command(BaseCommand):
    help = "Fetch and save remote movie poster URLs from TMDB."

    def handle(self, *args, **options):
        api_key = getattr(settings, "TMDB_API_KEY", "")

        if not api_key:
            raise CommandError("TMDB_API_KEY is missing from Django settings.")

        movies = Movie.objects.filter(is_active=True).filter(
            poster_url=""
        )

        if not movies.exists():
            self.stdout.write(
                self.style.WARNING("No movies need TMDB poster URLs.")
            )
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

                if not match or not match.get("poster_path"):
                    self.stdout.write(
                        self.style.WARNING(f"No poster found: {movie.title}")
                    )
                    skipped += 1
                    continue

                movie.poster_url = (
                    TMDB_IMAGE_BASE + match["poster_path"]
                )
                movie.save(update_fields=["poster_url"])

                self.stdout.write(
                    self.style.SUCCESS(f"Poster URL saved: {movie.title}")
                )
                success += 1

            except (HTTPError, URLError, TimeoutError, ValueError) as error:
                self.stdout.write(
                    self.style.ERROR(f"Failed: {movie.title} - {error}")
                )
                skipped += 1

        self.stdout.write("\n------------------------------")
        self.stdout.write(self.style.SUCCESS(f"URLs saved: {success}"))
        self.stdout.write(self.style.WARNING(f"Skipped or failed: {skipped}"))
        self.stdout.write("------------------------------")
