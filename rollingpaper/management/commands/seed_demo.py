"""시연·통합 테스트용 더미 데이터 (이슈 #32)

    python manage.py seed_demo          # 처음 한 번
    python manage.py seed_demo --reset  # 더미 회원을 지우고 다시 만들기

- 회원 5명을 만들고 서로 트리에 메시지를 단다.
- demo_santa는 메시지를 10개 받아서 트리가 2페이지가 된다 (한 화면 8개 확인용).
- demo_rudolph는 오너먼트 하나를 산 상태라 메시지 쓸 때 고를 게 하나 더 있다.
- 메시지 내용은 전부 지어낸 문장이다. 실제 책 문장을 인용하지 않는다.

아이디는 모두 demo_로 시작한다. --reset은 이 아이디만 지우니까 직접 만든 계정은 안 건드린다.
비밀번호는 아래 DEMO_PASSWORD. 시연용이니 실제 서비스 DB에서는 돌리지 않는다.
"""
import random
from datetime import timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from books.models import Book
from rollingpaper.models import Message
from shop.models import Item, UserItem

DEMO_PASSWORD = 'booktree-demo-1'

# (아이디, 닉네임, 포인트)
DEMO_USERS = [
    ('demo_santa', '산타', 30),
    ('demo_rudolph', '루돌프', 15),
    ('demo_snowman', '눈사람', 0),
    ('demo_elf', '요정', 45),
    ('demo_ginger', '진저', 5),
]

# (보내는 사람, 받는 사람, 개수)
DEMO_MESSAGES = [
    ('demo_rudolph', 'demo_santa', 3), ('demo_snowman', 'demo_santa', 3), ('demo_elf', 'demo_santa', 2), ('demo_ginger', 'demo_santa', 2),
    ('demo_santa', 'demo_rudolph', 2), ('demo_elf', 'demo_rudolph', 1),
    ('demo_santa', 'demo_snowman', 1), ('demo_ginger', 'demo_snowman', 1),
    ('demo_rudolph', 'demo_elf', 1),
]

CONTENTS = [
    '올해도 고생 많았어! 겨울에 읽기 좋은 책이라 골라 봤어.',
    '이 책 읽고 네 생각 많이 났어. 메리 크리스마스!',
    '연말에 천천히 읽어 봐. 따뜻한 연휴 보내!',
    '같이 읽고 이야기 나누고 싶어서 추천해.',
    '바쁜 한 해였지? 이 책으로 잠깐 쉬어 가.',
    '새해에도 잘 부탁해! 내가 좋아하는 책이야.',
]
QUOTE = '(시연용 예시 인용 문장)'

ORNAMENT_SNOWMAN = 11  # 상점 오너먼트 '눈사람' (items.json)


class Command(BaseCommand):
    help = '시연용 회원과 메시지를 만든다.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='더미 회원을 지우고 다시 만든다.')

    def handle(self, *args, reset, **options):
        usernames = [u for u, _, _ in DEMO_USERS]
        existing = User.objects.filter(username__in=usernames)
        if existing.exists():
            if not reset:
                raise CommandError('더미 회원이 이미 있어요. 다시 만들려면 --reset을 붙이세요.')
            existing.delete()  # 메시지, 보유 아이템도 CASCADE로 같이 지워진다.

        # 아이템, 도서 fixture가 없으면 먼저 넣는다.
        if not Item.objects.filter(is_default=True).exists() or not Book.objects.exists():
            call_command('loaddata', 'items', 'books', verbosity=0)

        with transaction.atomic():
            users = self.create_users()
            count = self.create_messages(users)

        self.stdout.write(self.style.SUCCESS(
            f'회원 {len(users)}명, 메시지 {count}개를 만들었어요. '
            f'아이디: {", ".join(usernames)} / 비밀번호는 seed_demo.py의 DEMO_PASSWORD'
        ))

    def create_users(self):
        topper = Item.objects.get(is_default=True, slot=Item.Slot.TOPPER)
        users = {}
        for username, nickname, points in DEMO_USERS:
            users[username] = User.objects.create_user(
                username, password=DEMO_PASSWORD, nickname=nickname, points=points, topper=topper,
            )
        UserItem.objects.create(user=users['demo_rudolph'], item=Item.objects.get(pk=ORNAMENT_SNOWMAN))
        return users

    def create_messages(self, users):
        rng = random.Random(25)  # 돌릴 때마다 같은 결과가 나오게 고정
        books = list(Book.objects.order_by('pk'))
        default_ornaments = list(Item.objects.filter(kind=Item.Kind.ORNAMENT, is_default=True).order_by('pk'))
        now = timezone.now()
        count = 0

        for sender, receiver, n in DEMO_MESSAGES:
            ornaments = default_ornaments[:]
            if sender == 'demo_rudolph':
                ornaments.append(Item.objects.get(pk=ORNAMENT_SNOWMAN))
            for _ in range(n):
                is_quote = rng.random() < 0.5
                message = Message.objects.create(
                    sender=users[sender], receiver=users[receiver], book=rng.choice(books),
                    kind=Message.Kind.QUOTE if is_quote else Message.Kind.RECOMMEND,
                    quote=QUOTE if is_quote else '',
                    content=rng.choice(CONTENTS),
                    ornament=rng.choice(ornaments),
                )
                # 작성 시각을 며칠에 걸쳐 흩어 놓는다. auto_now_add라 update로 바꾼다.
                count += 1
                written = now - timedelta(days=12 - count % 12, minutes=count)
                Message.objects.filter(pk=message.pk).update(created_at=written, updated_at=written)
        return count
