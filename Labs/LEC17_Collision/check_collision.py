# 충돌 처리 점검 스크립트 (오프라인용, 표준 라이브러리만 사용)
# 사용법:  python check_collision.py [폴더경로]
# 폴더를 생략하면 현재 폴더를 검사한다.

import ast
import os
import sys

PAIR_FUNC = 'add_collision_pair'
REMOVE_PAIR_FUNC = 'remove_collision_pair'


def parse_files(folder):
    trees = {}
    for name in sorted(os.listdir(folder)):
        if not name.endswith('.py'):
            continue
        if name == os.path.basename(__file__):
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
    # { 그룹이름 : [ (파일, 줄번호, a표현, b표현) ] }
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
            group = const_str(node.args[0])
            if group is None:
                group = '<상수가 아님>'
            a = ast.unparse(node.args[1]) if len(node.args) > 1 else '?'
            b = ast.unparse(node.args[2]) if len(node.args) > 2 else '?'
            found.setdefault(group, []).append((fname, node.lineno, a, b))
    return found


def collect_handled_groups(classes):
    # { 그룹이름 : [ 클래스명 ] }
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


def check_handle_collisions(trees):
    msgs = []
    fname, fn = find_function(trees, 'handle_collisions')
    if fn is None:
        msgs.append(('X', 'handle_collisions() 가 없다. game_world.py 에 만들어야 한다.'))
        return msgs

    has_copy = False
    for node in ast.walk(fn):
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            if node.slice.lower is None and node.slice.upper is None:
                has_copy = True

    not_in_count = 0
    for node in ast.walk(fn):
        if isinstance(node, ast.Compare):
            for op in node.ops:
                if isinstance(op, ast.NotIn):
                    not_in_count += 1

    if has_copy:
        msgs.append(('O', f'{fname}: 목록 복사본으로 순회하고 있다.'))
    else:
        msgs.append(('X', f'{fname}: 복사본 순회가 없다. pairs[0][:] / pairs[1][:] 로 돌아야 한다.'))

    if not_in_count >= 2:
        msgs.append(('O', f'{fname}: 생존 확인(not in)이 {not_in_count}군데 있다.'))
    else:
        msgs.append(('X', f'{fname}: 생존 확인이 {not_in_count}군데뿐이다. '
                          'if a not in pairs[0]: break / if b not in pairs[1]: continue 두 줄이 필요하다.'))

    has_self_skip = False
    for node in ast.walk(fn):
        if isinstance(node, ast.Compare) and any(isinstance(o, ast.Is) for o in node.ops):
            has_self_skip = True
    msgs.append(('-', f'{fname}: 자기 자신 제외(a is b) '
                      + ('있음' if has_self_skip else '없음 — ball:ball 같은 동종 그룹을 쓸 때만 필요'))) 
    return msgs


def check_get_bb(classes):
    msgs = []
    for cname, (fname, methods) in sorted(classes.items()):
        fn = methods.get('get_bb')
        if fn is None:
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.Return) and node.value is not None:
                if isinstance(node.value, ast.Tuple):
                    n = len(node.value.elts)
                    if n != 4:
                        msgs.append(('X', f'{fname} {cname}.get_bb: {n}개를 돌려준다. '
                                          '(left, bottom, right, top) 네 개여야 한다.'))
                else:
                    msgs.append(('!', f'{fname} {cname}.get_bb: 튜플을 직접 돌려주지 않는다. '
                                      '네 값이 맞는지 직접 확인할 것.'))
    return msgs


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else '.'
    if not os.path.isdir(folder):
        print(f'폴더가 없다: {folder}')
        return 1

    trees = parse_files(folder)
    if not trees:
        print(f'{folder} 에 .py 파일이 없다.')
        return 1

    print('=' * 60)
    print(f'충돌 처리 점검  —  {os.path.abspath(folder)}')
    print('=' * 60)

    bad = [(f, t) for f, t in trees.items() if isinstance(t, SyntaxError)]
    if bad:
        print('\n[구문 오류]')
        for f, e in bad:
            print(f'  X {f}:{e.lineno} {e.msg}')

    classes = collect_classes(trees)

    print('\n[클래스별 충돌 메서드]')
    print(f'  {"클래스":<12} {"파일":<18} {"get_bb":<8} {"handle_collision"}')
    for cname, (fname, methods) in sorted(classes.items()):
        has_bb = 'O' if 'get_bb' in methods else '-'
        has_hc = 'O' if 'handle_collision' in methods else '-'
        print(f'  {cname:<12} {fname:<18} {has_bb:<8} {has_hc}')

    registered = collect_registered_groups(trees)
    handled = collect_handled_groups(classes)

    print('\n[충돌 그룹 등록]')
    if not registered:
        print('  등록된 그룹이 없다.')
    for group, uses in sorted(registered.items()):
        print(f'  {group}')
        for fname, lineno, a, b in uses:
            print(f'      {fname}:{lineno}   a={a}  b={b}')

    print('\n[그룹 이름 대조]')
    only_reg = sorted(set(registered) - set(handled) - {'<상수가 아님>'})
    only_han = sorted(set(handled) - set(registered))
    both = sorted(set(registered) & set(handled))
    for g in both:
        print(f'  O {g}  — 등록되고 처리됨 ({", ".join(sorted(set(handled[g])))})')
    for g in only_reg:
        print(f'  X {g}  — 등록만 되고 handle_collision 에서 쓰이지 않는다. 오타일 수 있다.')
    for g in only_han:
        print(f'  X {g}  — handle_collision 에만 있고 등록되지 않았다. 오타일 수 있다.')

    print('\n[handle_collisions 안전성]')
    for mark, msg in check_handle_collisions(trees):
        print(f'  {mark} {msg}')

    print('\n[get_bb 반환값]')
    bb_msgs = check_get_bb(classes)
    if bb_msgs:
        for mark, msg in bb_msgs:
            print(f'  {mark} {msg}')
    else:
        print('  O 모두 네 개를 돌려준다.')

    print('\n[그 밖의 경고]')
    warned = False
    for cname, (fname, methods) in sorted(classes.items()):
        if 'get_bb' in methods and 'handle_collision' not in methods:
            print(f'  ! {fname} {cname}: get_bb 는 있는데 handle_collision 이 없다. '
                  '그룹에 넣는 순간 AttributeError 가 난다.')
            warned = True
        if 'handle_collision' in methods and 'get_bb' not in methods:
            print(f'  ! {fname} {cname}: handle_collision 은 있는데 get_bb 가 없다.')
            warned = True

    for fname, tree in trees.items():
        if isinstance(tree, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and call_name(node) == 'add_oject':
                print(f'  ! {fname}:{node.lineno}: add_oject 는 오타다. add_object 인지 확인할 것.')
                warned = True

    _, hcs = find_function(trees, 'handle_collisions')
    found_call = False
    for fname, tree in trees.items():
        if isinstance(tree, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and call_name(node) == 'handle_collisions':
                found_call = True
    if hcs is not None and not found_call:
        print('  ! handle_collisions() 를 어디에서도 부르지 않는다. '
              'play_mode.update() 에서 game_world.update() 다음에 불러야 한다.')
        warned = True

    if not warned:
        print('  없음')

    print()
    return 0


if __name__ == '__main__':
    sys.exit(main())
