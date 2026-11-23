# 충돌 처리 점검 + 코드 처방 (오프라인용, 표준 라이브러리만 사용)
#
#   python check_collision.py              현재 폴더 점검
#   python check_collision.py .            같음
#   python check_collision.py --recipe     넣을 수 있는 기능 목록 보기
#   python check_collision.py --recipe 반사    해당 기능 코드 출력
#
# 문제를 찾으면 "고치는 법"에 붙여 넣을 코드를 그대로 찍어 준다.

import ast
import os
import sys

PAIR_FUNC = 'add_collision_pair'
REMOVE_PAIR_FUNC = 'remove_collision_pair'

LINE = '=' * 64
THIN = '-' * 64


# ----------------------------------------------------------------------
# 고치는 코드 조각
# ----------------------------------------------------------------------

FIX_HANDLE_COLLISIONS = '''game_world.py 의 handle_collisions() 를 통째로 아래로 바꾼다.

def handle_collisions():
    for group, pairs in collision_pairs.items():
        for a in pairs[0][:]:
            for b in pairs[1][:]:
                if a is b:
                    continue
                if a not in pairs[0]:
                    break
                if b not in pairs[1]:
                    continue
                if collide(a, b):
                    a.handle_collision(group, b)
                    b.handle_collision(group, a)

왜 필요한가:
  충돌 처리 도중에 공이 지워지면서 목록이 줄어든다. 원본 목록을 돌고 있으면
  공을 건너뛰거나 터진다. [:] 로 복사본을 돌고, 그래도 복사본에는 지워진
  객체가 남아 있으므로 not in 으로 한 번 더 확인한다.'''

FIX_HANDLE_COLLISIONS_MISSING = '''game_world.py 에 아래 두 함수가 있어야 한다.

def collide(a, b):
    left_a, bottom_a, right_a, top_a = a.get_bb()
    left_b, bottom_b, right_b, top_b = b.get_bb()

    if left_a > right_b: return False
    if right_a < left_b: return False
    if top_a < bottom_b: return False
    if bottom_a > top_b: return False

    return True


def handle_collisions():
    for group, pairs in collision_pairs.items():
        for a in pairs[0][:]:
            for b in pairs[1][:]:
                if a is b:
                    continue
                if a not in pairs[0]:
                    break
                if b not in pairs[1]:
                    continue
                if collide(a, b):
                    a.handle_collision(group, b)
                    b.handle_collision(group, a)'''

FIX_NO_CALL = '''play_mode.py 의 update() 가 아래 형태여야 한다.

def update():
    game_world.update()
    game_world.handle_collisions()

왜 이 순서인가:
  모든 객체를 다 움직인 다음에 검사해야 한다. 중간에 검사하면 어떤 객체는
  이번 프레임 위치로, 어떤 객체는 지난 프레임 위치로 비교된다.'''

FIX_REMOVE_PAIR = '''game_world.py 에 아래 함수를 추가한다.

def remove_collision_pair(group, a, b):
    if group in collision_pairs:
        if a and a in collision_pairs[group][0]:
            collision_pairs[group][0].remove(a)
        if b and b in collision_pairs[group][1]:
            collision_pairs[group][1].remove(b)

언제 쓰는가:
  객체는 살려 두고 충돌만 끄고 싶을 때. 무적 시간, 이미 작동한 트리거 등.
  객체를 아예 없앨 때는 game_world.remove_object(o) 를 쓰면 그룹에서도
  자동으로 빠진다.'''


def fix_no_handle_collision(cls, fname):
    return f'''{fname} 의 class {cls} 안에 아래 메서드를 추가한다.

    def handle_collision(self, group, other):
        pass

왜 필요한가:
  충돌 그룹에 등록된 객체는 부딪힐 때 이 메서드가 불린다. 없으면
  AttributeError 로 터진다. 반응할 게 없어도 pass 로 만들어 둔다.

반응을 넣으려면 group 으로 분기한다. 예를 들면

    def handle_collision(self, group, other):
        if group == '{cls.lower()}:ball':
            self.ball_count += 1'''


def fix_no_get_bb(cls, fname):
    return f'''{fname} 의 class {cls} 안에 아래 메서드를 추가한다.

    def get_bb(self):
        return self.x - 50, self.y - 50, self.x + 50, self.y + 50

주의:
  반환 순서는 (left, bottom, right, top) 고정이다.
  pico2d 는 아래가 0, 위로 갈수록 커진다. top 이 bottom 보다 크다.
  숫자는 그림 크기에 맞게 바꾸고, draw_rectangle 로 그려서 확인한다.'''


def fix_group_only_registered(group):
    return f''''{group}' 그룹이 등록만 되고 아무도 처리하지 않는다.

둘 중 하나다.
  1) 철자가 다르다. add_collision_pair 에 쓴 이름과
     handle_collision 의 if group == '...' 이름을 글자 그대로 맞춘다.
  2) 처리를 아직 안 썼다. 해당 클래스에 아래를 넣는다.

    def handle_collision(self, group, other):
        if group == '{group}':
            pass          # 여기에 반응을 쓴다'''


def fix_group_only_handled(group):
    return f''''{group}' 그룹을 처리하는 코드는 있는데 등록한 곳이 없다.

play_mode.py 의 init() 에 아래처럼 등록한다.
(a 쪽에 하나, b 쪽에 여럿인 경우)

    game_world.add_collision_pair('{group}', 어떤객체, None)
    for 상대 in 상대목록:
        game_world.add_collision_pair('{group}', None, 상대)

실행 중에 새로 만들어지는 객체라면, 만드는 자리에서 바로 등록한다.

    game_world.add_collision_pair('{group}', None, 새객체)'''


def fix_get_bb_count(cls, fname, n):
    return f'''{fname} 의 {cls}.get_bb() 가 {n}개를 돌려준다. 네 개여야 한다.

    def get_bb(self):
        return self.x - 50, self.y - 50, self.x + 50, self.y + 50

순서는 (left, bottom, right, top) 이다.'''


# ----------------------------------------------------------------------
# 기능 레시피
# ----------------------------------------------------------------------

RECIPES = {
'반사': ('공이 바닥·벽에서 튕기게 하기', '''
ball.py 위쪽 상수에 추가

    BOUNCE = 0.7          # 튕긴 뒤 남는 속도 비율
    STOP_SPEED = 50.0     # 이보다 느리면 멈춘 것으로 본다

ball.py 의 update() 를 아래로 바꾼다
(원래 있던 "바닥에 닿으면 remove_object" 부분은 지운다. 튕기기와 겹친다)

    def update(self):
        if self.stopped:
            return
        dt = game_framework.frame_time
        self.x += self.velocity_x * dt
        self.y += self.velocity_y * dt
        self.velocity_y -= GRAVITY * dt

        if self.x - self.radius < 0:
            self.x = self.radius
            self.velocity_x = -self.velocity_x * BOUNCE
        elif self.x + self.radius > get_canvas_width():
            self.x = get_canvas_width() - self.radius
            self.velocity_x = -self.velocity_x * BOUNCE

ball.py 에 메서드 추가

    def bounce_on_ground(self):
        self.y = GROUND_Y + self.radius
        self.velocity_y = -self.velocity_y * BOUNCE
        self.velocity_x *= BOUNCE
        if abs(self.velocity_y) < STOP_SPEED:
            self.velocity_y = 0.0
            self.velocity_x = 0.0
            self.stopped = True

ball.py 의 handle_collision 에서 땅 분기를 바꾼다

    def handle_collision(self, group, other):
        if group == 'boy:ball':
            game_world.remove_object(self)
        elif group == 'grass:ball':
            self.bounce_on_ground()

빠뜨리면 안 되는 두 가지
  1) 파고든 위치를 먼저 꺼낸다 (self.y = GROUND_Y + self.radius).
     속도만 뒤집으면 다음 프레임에도 바닥 아래라 또 뒤집혀서 덜덜 떤다.
  2) 감쇠(BOUNCE)와 멈춤 조건이 없으면 영원히 같은 높이로 튄다.
'''),

'차기': ('플레이어가 닿으면 공을 차기', '''
ball.py 위쪽 상수에 추가

    KICK_SPEED_X = 600.0
    KICK_SPEED_Y = 400.0

ball.py 의 __init__ 에 추가

        self.kick_cooldown = 0.0

ball.py 의 update() 맨 앞에 추가

        if self.kick_cooldown > 0.0:
            self.kick_cooldown -= game_framework.frame_time

ball.py 에 메서드 추가

    def kicked_by(self, other):
        if self.kick_cooldown > 0.0:
            return
        self.kick_cooldown = 0.3
        self.stopped = False
        dx = self.x - other.x
        self.velocity_x = KICK_SPEED_X if dx >= 0 else -KICK_SPEED_X
        self.velocity_y = KICK_SPEED_Y

ball.py 의 handle_collision 을 바꾼다

    def handle_collision(self, group, other):
        if group == 'boy:ball':
            self.kicked_by(other)
        elif group == 'grass:ball':
            self.bounce_on_ground()

boy.py 의 handle_collision 에서 줍는 처리는 뺀다 (차면서 동시에 줍게 된다)

    def handle_collision(self, group, other):
        pass

중요
  방향은 플레이어가 보는 쪽이 아니라 "상대에서 나를 향하는 방향"으로 정한다.
  other 로 상대 객체가 넘어오므로 other.x 를 쓸 수 있다. 보는 방향을 쓰면
  공이 뒤에 있어도 앞으로 날아가 어색하다.

  쿨다운이 꼭 필요하다. handle_collisions 는 매 프레임 돌기 때문에,
  공이 사라지지 않으면 겹쳐 있는 동안 계속 차인다.
'''),

'좀비': ('좀비도 공을 줍게 하기', '''
zombie.py 의 __init__ 에 추가

        self.ball_count = 0

zombie.py 에 메서드 추가

    def handle_collision(self, group, other):
        if group == 'zombie:ball':
            self.ball_count += 1

ball.py 의 handle_collision 에 분기 추가

    def handle_collision(self, group, other):
        if group == 'boy:ball':
            game_world.remove_object(self)
        elif group == 'zombie:ball':
            game_world.remove_object(self)
        elif group == 'grass:ball':
            self.stopped = True

play_mode.py 의 init() 에 등록 추가

    for zombie in zombies:
        game_world.add_collision_pair('zombie:ball', zombie, None)
    for ball in balls:
        game_world.add_collision_pair('zombie:ball', None, ball)

boy.py 의 fire_ball() 에도 한 줄 추가 (던진 공도 좀비가 줍게)

        game_world.add_collision_pair('zombie:ball', None, ball)

주운 개수를 화면에 보이려면 zombie.py 에

    from pico2d import load_image, load_font, draw_rectangle, clamp

    class Zombie:
        images = None
        font = None

        def load_images(self):
            if Zombie.images is None:
                Zombie.images = {
                    'Walk': [load_image(f'./zombie/Walk ({i}).png') for i in range(1, 11)]
                }
                Zombie.font = load_font('ENCR10B.TTF', 40)

    draw() 안에
        Zombie.font.draw(self.x - 10, self.y + 60, f'{self.ball_count}', (0, 0, 255))
'''),

'공끼리': ('공끼리 부딪히게 하기', '''
play_mode.py 의 init() 에 등록

    for ball in balls:
        game_world.add_collision_pair('ball:ball', ball, None)
        game_world.add_collision_pair('ball:ball', None, ball)

game_world.py 의 handle_collisions 안에 자기 자신 제외가 있어야 한다

                if a is b:
                    continue

ball.py 의 handle_collision 에 분기 추가

    def handle_collision(self, group, other):
        if group == 'ball:ball':
            if id(self) < id(other):
                return
            self.velocity_x, other.velocity_x = other.velocity_x, self.velocity_x

함정 두 가지
  1) 같은 객체가 a 쪽과 b 쪽에 모두 들어가므로 자기 자신과도 검사된다.
  2) (공1,공2) 와 (공2,공1) 이 두 번 돈다. id 비교로 한쪽만 계산한다.
     안 그러면 반응이 두 번 적용돼 효과가 두 배가 된다.
'''),

'원': ('사각형 대신 원으로 정확히 검사하기', '''
game_world.py 에 추가

    def circle_collide(a, b):
        dx = a.x - b.x
        dy = a.y - b.y
        return dx * dx + dy * dy <= (a.radius + b.radius) ** 2

handle_collisions 안의 collide(a, b) 를 필요한 그룹에서만 바꿔 쓴다.

왜 제곱끼리 비교하는가
  거리를 구하려면 제곱근이 필요한데, 양쪽을 제곱한 채로 비교하면 결과가
  같고 더 빠르다.

언제 쓰는가
  박스는 사각형이라 원끼리는 모서리에서 닿지도 않았는데 충돌한다.
  공끼리 부딪히게 할 때 이걸 쓰면 정확해진다.
'''),

'쿨다운': ('같은 충돌이 매 프레임 반복되는 것 막기', '''
문제
  handle_collisions 는 매 프레임 돈다. 겹쳐 있는 동안 계속 호출된다.
  공을 줍고 바로 지우면 문제없지만, 사라지지 않는 객체는 계속 반응한다.

방법 1 - 쿨다운 (간단하고 실수가 적다)

    # __init__
        self.hit_cooldown = 0.0

    # update 맨 앞
        if self.hit_cooldown > 0.0:
            self.hit_cooldown -= game_framework.frame_time

    # handle_collision 맨 앞
        if self.hit_cooldown > 0.0:
            return
        self.hit_cooldown = 0.3

방법 2 - 한 번만 작동 (트리거 등)

    # __init__
        self.fired = False

    # handle_collision
        if self.fired:
            return
        self.fired = True
'''),

'트리거': ('특정 영역에 들어오면 이벤트 발생', '''
trigger.py 를 새로 만든다

    import game_world

    class Trigger:
        def __init__(self, left, bottom, right, top):
            self.left, self.bottom = left, bottom
            self.right, self.top = right, top
            self.fired = False

        def update(self):
            pass

        def draw(self):
            pass

        def get_bb(self):
            return self.left, self.bottom, self.right, self.top

        def handle_collision(self, group, other):
            if group == 'trigger:boy' and not self.fired:
                self.fired = True
                print('TRIGGER!')

play_mode.py 에서

    from trigger import Trigger

    trigger = Trigger(700, 50, 900, 300)
    game_world.add_object(trigger, 0)
    game_world.add_collision_pair('trigger:boy', trigger, boy)

boy.py 의 handle_collision 에 분기를 더해도 되고, 안 더해도 된다
(소년 쪽은 반응이 없어도 메서드만 있으면 된다).

self.fired 로 한 번만 작동하게 막는 것이 핵심이다.
'''),

'새객체': ('새 객체를 충돌에 넣을 때 할 일', '''
1. get_bb() 추가 - (left, bottom, right, top) 네 개

    def get_bb(self):
        return self.x - 50, self.y - 50, self.x + 50, self.y + 50

2. handle_collision() 추가 - 반응 없어도 pass

    def handle_collision(self, group, other):
        pass

3. play_mode.py 의 init() 에서 등록

    game_world.add_collision_pair('그룹이름', 객체, None)

4. 실행 중에 생기는 객체면 만드는 자리에서 등록

    game_world.add_collision_pair('그룹이름', None, 새객체)

5. 없앨 때는 game_world.remove_object(o)
   충돌 그룹에서도 자동으로 빠진다

6. 속도를 다루면 반드시 frame_time 을 곱한다

    self.x += self.velocity_x * game_framework.frame_time
'''),
}


# ----------------------------------------------------------------------
# 코드 분석
# ----------------------------------------------------------------------

def parse_files(folder):
    trees = {}
    me = os.path.basename(os.path.abspath(__file__))
    for name in sorted(os.listdir(folder)):
        if not name.endswith('.py') or name == me:
            continue
        path = os.path.join(folder, name)
        try:
            with open(path, encoding='utf-8') as f:
                trees[name] = ast.parse(f.read(), filename=name)
        except SyntaxError as e:
            trees[name] = e
    return trees


def collect_classes(trees):
    classes = {}
    for fname, tree in trees.items():
        if isinstance(tree, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                methods = {}
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        methods[item.name] = item
                classes[node.name] = (fname, methods)
    return classes


def call_name(node):
    func = node.func
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return None


def const_str(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def collect_registered_groups(trees):
    found = {}
    for fname, tree in trees.items():
        if isinstance(tree, SyntaxError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if call_name(node) not in (PAIR_FUNC, REMOVE_PAIR_FUNC):
                continue
            if not node.args:
                continue
            group = const_str(node.args[0]) or '<상수가 아님>'
            a = ast.unparse(node.args[1]) if len(node.args) > 1 else '?'
            b = ast.unparse(node.args[2]) if len(node.args) > 2 else '?'
            found.setdefault(group, []).append((fname, node.lineno, a, b))
    return found


def collect_handled_groups(classes):
    found = {}
    for cname, (fname, methods) in classes.items():
        fn = methods.get('handle_collision')
        if fn is None:
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.Compare):
                for operand in [node.left] + list(node.comparators):
                    s = const_str(operand)
                    if s:
                        found.setdefault(s, []).append(cname)
            elif hasattr(ast, 'MatchValue') and isinstance(node, ast.MatchValue):
                s = const_str(node.value)
                if s:
                    found.setdefault(s, []).append(cname)
    return found


def find_function(trees, name):
    for fname, tree in trees.items():
        if isinstance(tree, SyntaxError):
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == name:
                return fname, node
    return None, None


def has_call(trees, name):
    for fname, tree in trees.items():
        if isinstance(tree, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and call_name(node) == name:
                return True
    return False


# ----------------------------------------------------------------------
# 출력
# ----------------------------------------------------------------------

def show_problem(n, title, fix):
    print()
    print(THIN)
    print(f'[문제 {n}] {title}')
    print(THIN)
    for line in fix.splitlines():
        print('  ' + line if line else '')
    print()


def show_recipes(arg):
    if arg is None:
        print(LINE)
        print('넣을 수 있는 기능 — python check_collision.py --recipe <이름>')
        print(LINE)
        for key, (title, _) in RECIPES.items():
            print(f'  {key:<8} {title}')
        print()
        return 0
    if arg not in RECIPES:
        print(f"'{arg}' 는 없다. 목록은 --recipe 만 입력하면 나온다.")
        print('  ' + '  '.join(RECIPES))
        return 1
    title, body = RECIPES[arg]
    print(LINE)
    print(f'{arg} — {title}')
    print(LINE)
    print(body)
    return 0


def main():
    args = sys.argv[1:]
    if args and args[0] == '--recipe':
        return show_recipes(args[1] if len(args) > 1 else None)

    folder = args[0] if args else '.'
    if not os.path.isdir(folder):
        print(f'폴더가 없다: {folder}')
        return 1

    trees = parse_files(folder)
    if not trees:
        print(f'{folder} 에 .py 파일이 없다.')
        return 1

    print(LINE)
    print(f'충돌 처리 점검  —  {os.path.abspath(folder)}')
    print(LINE)

    classes = collect_classes(trees)
    registered = collect_registered_groups(trees)
    handled = collect_handled_groups(classes)

    # ---- 현재 상태 ----
    print()
    print('[클래스별 충돌 메서드]')
    print(f'  {"클래스":<12} {"파일":<18} {"get_bb":<8} handle_collision')
    for cname, (fname, methods) in sorted(classes.items()):
        print(f'  {cname:<12} {fname:<18} '
              f'{"O" if "get_bb" in methods else "-":<8} '
              f'{"O" if "handle_collision" in methods else "-"}')

    print()
    print('[충돌 그룹]')
    if not registered:
        print('  등록된 그룹이 없다.')
    for group, uses in sorted(registered.items()):
        who = ', '.join(sorted(set(handled.get(group, [])))) or '처리하는 곳 없음'
        print(f'  {group}   →  {who}')
        for fname, lineno, a, b in uses:
            print(f'      {fname}:{lineno}  a={a}  b={b}')

    # ---- 문제 모으기 ----
    problems = []

    fname_hc, fn_hc = find_function(trees, 'handle_collisions')
    if fn_hc is None:
        problems.append(('handle_collisions() 가 없다', FIX_HANDLE_COLLISIONS_MISSING))
    else:
        has_copy = any(
            isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice)
            and n.slice.lower is None and n.slice.upper is None
            for n in ast.walk(fn_hc))
        not_in = sum(
            1 for n in ast.walk(fn_hc) if isinstance(n, ast.Compare)
            for o in n.ops if isinstance(o, ast.NotIn))
        if not has_copy or not_in < 2:
            problems.append(
                (f'{fname_hc}: handle_collisions 에 삭제 안전 처리가 없다 '
                 f'(복사본 순회 {"있음" if has_copy else "없음"}, 생존 확인 {not_in}군데)',
                 FIX_HANDLE_COLLISIONS))
        if not has_call(trees, 'handle_collisions'):
            problems.append(('handle_collisions() 를 아무도 부르지 않는다', FIX_NO_CALL))

    if find_function(trees, REMOVE_PAIR_FUNC)[1] is None:
        problems.append((f'{REMOVE_PAIR_FUNC}() 가 없다 (당장 안 써도 되지만 있으면 편하다)',
                         FIX_REMOVE_PAIR))

    for cname, (fname, methods) in sorted(classes.items()):
        if 'get_bb' in methods and 'handle_collision' not in methods:
            problems.append((f'{fname} {cname}: handle_collision 이 없다 '
                             '— 그룹에 넣는 순간 터진다',
                             fix_no_handle_collision(cname, fname)))
        if 'handle_collision' in methods and 'get_bb' not in methods:
            problems.append((f'{fname} {cname}: get_bb 가 없다',
                             fix_no_get_bb(cname, fname)))
        fn = methods.get('get_bb')
        if fn is not None:
            for node in ast.walk(fn):
                if isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple):
                    n = len(node.value.elts)
                    if n != 4:
                        problems.append((f'{fname} {cname}.get_bb 가 {n}개를 돌려준다',
                                         fix_get_bb_count(cname, fname, n)))

    for g in sorted(set(registered) - set(handled) - {'<상수가 아님>'}):
        problems.append((f"'{g}' 그룹을 처리하는 곳이 없다 — 오타일 수 있다",
                         fix_group_only_registered(g)))
    for g in sorted(set(handled) - set(registered)):
        problems.append((f"'{g}' 그룹을 등록한 곳이 없다 — 오타일 수 있다",
                         fix_group_only_handled(g)))

    for fname, tree in trees.items():
        if isinstance(tree, SyntaxError):
            problems.append((f'{fname}:{tree.lineno} 구문 오류 — {tree.msg}',
                             '파이썬 문법이 틀렸다. 해당 줄과 그 윗줄을 확인한다.'))
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and call_name(node) == 'add_oject':
                problems.append((f'{fname}:{node.lineno} add_oject 는 오타다',
                                 'add_object 로 고친다. game_world.py 에 정의된 '
                                 '이름과 똑같이 써야 한다.'))

    # ---- 결과 ----
    print()
    print(LINE)
    if not problems:
        print('문제 없음. 이대로 진행하면 된다.')
        print(LINE)
    else:
        print(f'문제 {len(problems)}개. 아래 코드를 그대로 붙여 넣으면 된다.')
        print(LINE)
        for i, (title, fix) in enumerate(problems, 1):
            show_problem(i, title, fix)

    print(THIN)
    print('기능을 추가하려면:  python check_collision.py --recipe')
    print(THIN)
    print()
    return 0


if __name__ == '__main__':
    sys.exit(main())
