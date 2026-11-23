# 좀비 AI 이동 참고자료 (LEC18_AI)

빈칸은 `zombie.py`의 `update()` 안 `# 여기를 채우시오.` 한 곳이다.
이미 깔려 있는 재료는 다음과 같다.

| 이름 | 뜻 | 초기값 |
|---|---|---|
| `self.x, self.y` | 좀비 위치 | 랜덤 (또는 생성 인자) |
| `self.dir` | 이동 방향, **라디안** | 0.0 |
| `self.speed` | 이동 속력 (픽셀/초) | 0.0 |
| `self.state` | 애니메이션 이름 | `'Idle'` |
| `self.tx, self.ty` | 목표 위치 | 1000, 1000 |
| `self.ball_count` | 주운 공 개수 | 0 |
| `RUN_SPEED_PPS` | 10km/h를 픽셀/초로 바꾼 값 | 상수 |

`draw()`는 `self.state`로 애니메이션 시트를 고르고, `math.cos(self.dir) < 0`이면
좌우를 반전한다. 그래서 **`dir`만 제대로 넣으면 바라보는 방향은 자동**이다.
목표 위치에는 손가락 마커가 자동으로 그려진다.

---

## 1. 기본형 — 목표 지점으로 이동

가장 많이 나오는 형태다. 세 줄이면 된다.

```python
    def update(self):
        dt = game_framework.frame_time
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * dt) % FRAMES_PER_ACTION

        # 목표까지의 거리
        distance = math.sqrt((self.tx - self.x) ** 2 + (self.ty - self.y) ** 2)

        if distance > 5:                       # 아직 멀다 -> 걸어간다
            self.state = 'Walk'
            self.dir = math.atan2(self.ty - self.y, self.tx - self.x)
            self.speed = RUN_SPEED_PPS
            self.x += self.speed * math.cos(self.dir) * dt
            self.y += self.speed * math.sin(self.dir) * dt
        else:                                  # 도착했다 -> 멈춘다
            self.state = 'Idle'
            self.speed = 0.0
```

### 왜 이렇게 쓰는가

- `math.atan2(dy, dx)` — 가로 차이와 세로 차이를 주면 **그 방향의 각도(라디안)**
  를 돌려준다. 인자 순서가 **세로가 먼저**다. `atan2(dx, dy)`로 쓰면 방향이
  90도 틀어진다. 가장 흔한 실수다.
- `cos(dir)`은 그 방향의 가로 성분, `sin(dir)`은 세로 성분이다. 둘 다 -1~1
  사이이고, 속력을 곱하면 대각선으로 가도 속력이 일정해진다.
- `distance > 5` — 정확히 0이 되는 일은 없으므로 여유를 둬야 한다. 안 두면
  목표 위에서 좌우로 떨리면서 멈추지 않는다.
- `dt`를 반드시 곱한다. 안 곱하면 컴퓨터 속도에 따라 빨라진다.

**제곱근 없이 쓰는 방법.** 거리를 비교만 할 거면 제곱근을 안 써도 된다.
`math.dist`를 쓸 수도 있다.

```python
        distance2 = (self.tx - self.x) ** 2 + (self.ty - self.y) ** 2
        if distance2 > 5 * 5:
```

```python
        distance = math.dist((self.x, self.y), (self.tx, self.ty))
```

---

## 2. 도착하면 새 목표로 — 랜덤 배회

위의 `else` 쪽만 바꾼다.

```python
        else:
            self.state = 'Idle'
            self.speed = 0.0
            self.tx = random.randint(100, get_canvas_width() - 100)
            self.ty = random.randint(100, get_canvas_height() - 100)
```

`get_canvas_width`, `get_canvas_height`는 이미 import돼 있다.
`random`도 이미 import돼 있다.

**잠시 쉬었다 가게 하려면** 대기 시간을 센다. `__init__`에 `self.wait = 0.0`을
넣고:

```python
        else:
            self.state = 'Idle'
            self.speed = 0.0
            self.wait += dt
            if self.wait > 1.0:               # 1초 쉬고 새 목표
                self.wait = 0.0
                self.tx = random.randint(100, get_canvas_width() - 100)
                self.ty = random.randint(100, get_canvas_height() - 100)
```

---

## 3. 소년을 추적

`common.boy`로 소년에 접근한다. **`import common`을 파일 맨 위에 추가**해야 한다.
(`from common import boy`는 안 된다. import 시점의 `None`이 복사된다.)

```python
import common
```

목표를 소년 위치로 매 프레임 갱신하면 끝이다.

```python
    def update(self):
        dt = game_framework.frame_time
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * dt) % FRAMES_PER_ACTION

        if common.boy is None:
            return

        self.tx, self.ty = common.boy.x, common.boy.y
        distance = math.dist((self.x, self.y), (self.tx, self.ty))

        if distance > 5:
            self.state = 'Walk'
            self.dir = math.atan2(self.ty - self.y, self.tx - self.x)
            self.speed = RUN_SPEED_PPS
            self.x += self.speed * math.cos(self.dir) * dt
            self.y += self.speed * math.sin(self.dir) * dt
        else:
            self.state = 'Idle'
            self.speed = 0.0
```

소년이 20km/h, 좀비가 10km/h이므로 좀비는 절대 못 따라잡는다. 그게 의도다.

---

## 4. 가까이 오면 쫓고, 멀면 배회

`1`번과 `3`번을 합친 형태다. 시야 거리를 하나 둔다.

```python
SIGHT_RANGE = 400   # 파일 상단 상수로

    def update(self):
        dt = game_framework.frame_time
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * dt) % FRAMES_PER_ACTION

        # 소년이 시야 안에 있으면 목표를 소년으로 바꾼다
        if common.boy is not None:
            to_boy = math.dist((self.x, self.y), (common.boy.x, common.boy.y))
            if to_boy < SIGHT_RANGE:
                self.tx, self.ty = common.boy.x, common.boy.y

        distance = math.dist((self.x, self.y), (self.tx, self.ty))
        if distance > 5:
            self.state = 'Walk'
            self.dir = math.atan2(self.ty - self.y, self.tx - self.x)
            self.speed = RUN_SPEED_PPS
            self.x += self.speed * math.cos(self.dir) * dt
            self.y += self.speed * math.sin(self.dir) * dt
        else:
            self.state = 'Idle'
            self.speed = 0.0
            self.tx = random.randint(100, get_canvas_width() - 100)
            self.ty = random.randint(100, get_canvas_height() - 100)
```

---

## 5. 도망

방향만 뒤집으면 된다. `atan2`의 인자 순서를 바꾼다.

```python
            self.dir = math.atan2(self.y - self.ty, self.x - self.tx)
```

또는 각도에 180도(`math.pi`)를 더한다.

```python
            self.dir = math.atan2(self.ty - self.y, self.tx - self.x) + math.pi
```

화면을 벗어나지 않게 막으려면 `clamp`를 쓴다. `pico2d`에 있다.

```python
        self.x = clamp(50, self.x, get_canvas_width() - 50)
        self.y = clamp(50, self.y, get_canvas_height() - 50)
```

`clamp(최소, 값, 최대)` 순서다. 쓸 거면 import에 `clamp`를 추가한다.

---

## 6. 일정 거리를 유지

가까우면 물러나고 멀면 다가온다. 공격 전 간 보는 적에 쓴다.

```python
KEEP_DISTANCE = 200

        distance = math.dist((self.x, self.y), (self.tx, self.ty))
        angle = math.atan2(self.ty - self.y, self.tx - self.x)

        if distance > KEEP_DISTANCE + 20:
            self.state = 'Walk'
            self.dir = angle                      # 다가간다
        elif distance < KEEP_DISTANCE - 20:
            self.state = 'Walk'
            self.dir = angle + math.pi            # 물러난다
        else:
            self.state = 'Idle'
            self.speed = 0.0
            return                                # 이동하지 않는다

        self.speed = RUN_SPEED_PPS
        self.x += self.speed * math.cos(self.dir) * dt
        self.y += self.speed * math.sin(self.dir) * dt
```

여유 폭(`+20`, `-20`)을 안 두면 경계에서 앞뒤로 떨린다.

---

## 7. 방향을 부드럽게 꺾기

위 코드들은 방향이 즉시 바뀐다. 천천히 돌게 하려면 각도를 조금씩 좁힌다.

```python
TURN_SPEED = math.radians(180)   # 초당 180도

        target_dir = math.atan2(self.ty - self.y, self.tx - self.x)
        diff = (target_dir - self.dir + math.pi) % (2 * math.pi) - math.pi
        step = TURN_SPEED * dt
        if abs(diff) <= step:
            self.dir = target_dir
        else:
            self.dir += step if diff > 0 else -step
```

가운데 `diff` 줄은 각도 차이를 **-180도~180도 사이로 접는** 식이다. 이게 없으면
359도에서 1도로 갈 때 짧은 쪽(2도)이 아니라 긴 쪽(358도)으로 돈다.

---

## 8. 상태를 하나 더 추가 (Attack / Dead)

좀비 폴더에 `Attack`, `Dead` 시트가 있다. 쓰려면 `ANIMATION_NAMES`에 넣는다.

```python
ANIMATION_NAMES = ['Walk', 'Idle', 'Attack', 'Dead']
```

프레임 수가 다른 시트가 있으면 `range(1, 11)`을 그 시트 개수에 맞춰야 한다.
없는 번호를 읽으면 로딩에서 바로 터진다. 폴더에서 파일 개수를 먼저 확인할 것.

상태별로 프레임 수가 다르면 `% FRAMES_PER_ACTION` 대신 그 상태의 개수로 나눈다.

```python
        count = len(Zombie.images[self.state])
        self.frame = (self.frame + count * ACTION_PER_TIME * dt) % count
```

`Dead`처럼 **한 번만 재생하고 멈춰야 하는** 애니메이션은 나머지 연산을 쓰지 않는다.

```python
        self.frame += count * ACTION_PER_TIME * dt
        if self.frame >= count - 1:
            self.frame = count - 1          # 마지막 프레임에서 정지
```

---

## 9. 자주 나는 오류

| 증상 | 원인 |
|---|---|
| 방향이 90도 틀어짐 | `atan2` 인자 순서. 세로가 먼저다 |
| 목표에서 떨린다 | 도착 판정에 여유를 안 뒀다 (`> 5` 같은 값 필요) |
| 컴퓨터마다 속도가 다르다 | `dt`를 안 곱했다 |
| 좀비가 안 움직인다 | `self.state`를 `'Walk'`로 안 바꿨다 / 이동 줄이 `if` 밖에 없다 |
| 좌우 반전이 안 된다 | `self.dir`을 갱신하지 않았다. `draw`가 `cos(dir)`로 판단한다 |
| `KeyError: 'Attack'` | `ANIMATION_NAMES`에 없는 상태 이름을 넣었다 |
| `IndexError` (시트 읽기) | 시트 프레임 수와 `range(1, 11)`이 안 맞는다 |
| `NoneType has no attribute 'x'` | `common.boy`가 아직 `None`이다. `if common.boy is None: return` 필요 |
| `NameError: common` | `import common`을 안 했다 |
| `NameError: clamp` | `from pico2d import ... clamp` 에 추가 안 했다 |

---

## 10. 손대기 전 확인

- `from transitions import Machine` — 외부 라이브러리다. 없으면
  `pip install transitions`. **인터넷 끊기기 전에 확인할 것.**
- `import math`, `import random`은 `zombie.py`에 이미 있다.
- 커밋 로그는 채점 항목이다. 동작이 하나 될 때마다 커밋한다.
