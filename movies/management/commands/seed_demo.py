from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from movies.models import Genre, Language, Movie, Theater, Screen, Seat, Show, CastMember

class Command(BaseCommand):
    help = 'Add demo movies, genres, languages, theaters, screens, seats and upcoming shows.'
    def handle(self, *args, **options):
        genre_names = ['Action','Adventure','Science Fiction','Drama','Comedy','Animation','Thriller','Fantasy']
        genres = {n: Genre.objects.get_or_create(name=n)[0] for n in genre_names}
        languages = {n: Language.objects.get_or_create(name=n)[0] for n in ['English','Hindi','Tamil']}
        movies = [
            ('Interstellar','A team travels beyond the limits of space and time to secure humanity’s future.',['Adventure','Science Fiction'],['English'],'2014-11-07','U/A',169,'https://www.youtube.com/watch?v=zSWdZVtXT7E'),
            ('Inception','A skilled team enters layered dreams to plant an idea.',['Action','Science Fiction','Thriller'],['English'], '2010-07-16','U/A',148,'https://www.youtube.com/watch?v=YoHD9XEInc0'),
            ('The Dark Knight','A city faces a new criminal threat and a test of its values.',['Action','Drama','Thriller'],['English'], '2008-07-18','U/A',152,'https://www.youtube.com/watch?v=EXeTwQWrcwY'),
            ('Dune: Part Two','A young heir joins the desert people in a struggle for a world.',['Adventure','Science Fiction','Drama'],['English'], '2024-03-01','U/A',166,'https://www.youtube.com/watch?v=Way9Dexny3w'),
            ('Spider-Man: Across the Spider-Verse','Miles Morales discovers a multiverse of heroes and difficult choices.',['Action','Adventure','Animation'],['English'], '2023-06-02','U/A',140,'https://www.youtube.com/watch?v=cqGjhVJWtEg'),
            ('Avengers: Endgame','The remaining heroes unite for one final mission.',['Action','Adventure','Science Fiction'],['English','Hindi'], '2019-04-26','U/A',181,'https://www.youtube.com/watch?v=TcMBFSGVi1c'),
            ('Jawan','A man driven by a promise takes on a powerful system.',['Action','Thriller'],['Hindi'], '2023-09-07','U/A',169,'https://www.youtube.com/watch?v=COv52Qyctws'),
            ('3 Idiots','Three friends challenge convention while finding their own paths.',['Comedy','Drama'],['Hindi'], '2009-12-25','U',170,'https://www.youtube.com/watch?v=K0eDlFX9GMc'),
            ('RRR','Two revolutionaries form an extraordinary friendship under colonial rule.',['Action','Drama'],['Hindi'], '2022-03-25','U/A',187,'https://www.youtube.com/watch?v=NgBoMJy386M'),
            ('Kalki 2898 AD','A future shaped by myth, technology and a dangerous prophecy.',['Action','Adventure','Science Fiction'],['Hindi'], '2024-06-27','U/A',181,'https://www.youtube.com/watch?v=y1-w1kUGuz8'),
            ('Inside Out 2','A growing mind welcomes new emotions and unexpected change.',['Animation','Comedy','Adventure'],['English','Hindi'], '2024-06-14','U',96,'https://www.youtube.com/watch?v=LEjhY15eCx0'),
            ('The Batman','A detective follows a trail of corruption through Gotham.',['Action','Drama','Thriller'],['English'], '2022-03-04','U/A',176,'https://www.youtube.com/watch?v=mqqft2x_Aa4'),
            ('Leo','A quiet life is disrupted by a violent past.',['Action','Thriller'],['Tamil','Hindi'], '2023-10-19','U/A',164,'https://www.youtube.com/watch?v=Po3jStA0930'),
            ('Frozen II','Two sisters journey into an enchanted forest to uncover the past.',['Animation','Adventure','Fantasy'],['English','Hindi'], '2019-11-22','U',103,'https://www.youtube.com/watch?v=Zi4LMpSDccc'),
            ('The Martian','An astronaut must use science and ingenuity to survive alone.',['Adventure','Science Fiction','Drama'],['English'], '2015-10-02','U/A',144,'https://www.youtube.com/watch?v=ej3ioOneTy8'),
        ]
        cast_map = {
            'Interstellar':['Matthew McConaughey','Anne Hathaway'], 'Inception':['Leonardo DiCaprio','Joseph Gordon-Levitt'],
            'The Dark Knight':['Christian Bale','Heath Ledger'], 'Dune: Part Two':['Timothée Chalamet','Zendaya'],
            'Spider-Man: Across the Spider-Verse':['Shameik Moore','Hailee Steinfeld'], 'Avengers: Endgame':['Robert Downey Jr.','Chris Evans'],
            'Jawan':['Shah Rukh Khan','Nayanthara'], '3 Idiots':['Aamir Khan','R. Madhavan'], 'RRR':['N. T. Rama Rao Jr.','Ram Charan'],
            'Kalki 2898 AD':['Prabhas','Deepika Padukone'], 'Inside Out 2':['Amy Poehler','Maya Hawke'],
            'The Batman':['Robert Pattinson','Zoë Kravitz'], 'Leo':['Vijay','Trisha Krishnan'],
            'Frozen II':['Kristen Bell','Idina Menzel'], 'The Martian':['Matt Damon','Jessica Chastain']
        }
        created = 0
        for title, synopsis, gs, ls, released, cert, duration, trailer in movies:
            slug = title.lower().replace(':','').replace(' ','-').replace("'",'')
            movie, was_created = Movie.objects.get_or_create(slug=slug, defaults={
                'title': title, 'synopsis': synopsis, 'release_date': date.fromisoformat(released),
                'certification': cert, 'duration_minutes': duration, 'trailer_url': trailer,
                'is_active': True,
            })
            movie.genres.set([genres[g] for g in gs]); movie.languages.set([languages[l] for l in ls])
            cast_members = [CastMember.objects.get_or_create(name=name)[0] for name in cast_map.get(title, [])]
            movie.cast.set(cast_members)
            created += int(was_created)
        theater, _ = Theater.objects.get_or_create(name='SeatMate Cinemas - Central', city='Delhi', defaults={'address':'Central Delhi, India'})
        screen, _ = Screen.objects.get_or_create(theater=theater, name='Screen 1', defaults={'rows':6,'columns':8})
        for row in 'ABCDEF':
            for number in range(1,9):
                Seat.objects.get_or_create(screen=screen,row=row,number=number,defaults={'category':'REGULAR','price':180 if row in 'AB' else 220})
        start = timezone.now() + timedelta(days=1)
        slots = [10, 14, 18, 22]
        for index, movie in enumerate(Movie.objects.filter(is_active=True).order_by('title')[:12]):
            begins = (start + timedelta(days=index // 4)).replace(hour=slots[index % 4],minute=0,second=0,microsecond=0)
            Show.objects.get_or_create(movie=movie,screen=screen,starts_at=begins,defaults={'ends_at':begins+timedelta(minutes=movie.duration_minutes+25),'is_active':True})
        self.stdout.write(self.style.SUCCESS(f'Demo catalogue ready. {created} new movies added; existing records preserved.'))
