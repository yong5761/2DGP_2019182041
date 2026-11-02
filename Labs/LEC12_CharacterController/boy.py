from pico2d import SDLK_LEFT, SDLK_RIGHT, SDLK_SPACE, SDL_KEYDOWN, SDL_KEYUP, get_time, load_image
from transitions import Machine

IDLE_DURATION = 5
MOVE_SPEED = 5
LEFT_BOUNDARY = 50
RIGHT_BOUNDARY = 750


class Boy:
    def __init__(self):
        self.x, self.y = 400, 90
        self.frame = 0
        self.face_dir = 1  # 1=오른쪽, -1=왼쪽
        self.image = load_image('animation_sheet.png')
        self.idle_start = get_time()

        self.machine = Machine(
            model=self,
            states=['IDLE', 'SLEEP', 'RUN'],
            initial='IDLE',
            auto_transitions=False,
        )
        self.machine.add_transition('go_to_sleep', 'IDLE', 'SLEEP')
        self.machine.add_transition('go_to_idle', ['SLEEP', 'RUN'], 'IDLE', after='reset_timer')
        self.machine.add_transition('go_to_run', 'IDLE', 'RUN')

    def reset_timer(self):
        self.idle_start = get_time()

    def update(self):
        if self.state == 'IDLE':
            self.frame = (self.frame + 1) % 8
            if get_time() - self.idle_start > IDLE_DURATION:
                self.go_to_sleep()
        elif self.state == 'RUN':
            self.frame = (self.frame + 1) % 8
            self.x += MOVE_SPEED * self.face_dir
            self.x = max(LEFT_BOUNDARY, min(RIGHT_BOUNDARY, self.x))

    def handle_event(self, event):
        if event.type == SDL_KEYDOWN:
            if event.key == SDLK_SPACE and self.state == 'SLEEP':
                self.go_to_idle()
            elif event.key == SDLK_RIGHT and self.state == 'IDLE':
                self.face_dir = 1
                self.go_to_run()
            elif event.key == SDLK_LEFT and self.state == 'IDLE':
                self.face_dir = -1
                self.go_to_run()
        elif event.type == SDL_KEYUP and event.key in (SDLK_RIGHT, SDLK_LEFT) and self.state == 'RUN':
            self.go_to_idle()

    def draw(self):
        if self.state == 'IDLE':
            row = 300 if self.face_dir == 1 else 200
            self.image.clip_draw(self.frame * 100, row, 100, 100, self.x, self.y)
        elif self.state == 'SLEEP':
            if self.face_dir == 1:
                self.image.clip_composite_draw(0, 300, 100, 100, -90, '', self.x, self.y - 25, 100, 100)
            else:
                self.image.clip_composite_draw(0, 200, 100, 100, 90, '', self.x, self.y - 25, 100, 100)
        elif self.state == 'RUN':
            row = 100 if self.face_dir == 1 else 0
            self.image.clip_draw(self.frame * 100, row, 100, 100, self.x, self.y)
