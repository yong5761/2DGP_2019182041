import random
from tokenize import group

from pico2d import load_image, load_font, draw_rectangle, clamp

import game_framework
import game_world

# 좀비 달리기 속력: km/h -> 픽셀/초
PIXEL_PER_METER = (10.0 / 0.3)  # 10 pixel 30 cm
RUN_SPEED_KMPH = 10.0  # Km / Hour
RUN_SPEED_MPM = (RUN_SPEED_KMPH * 1000.0 / 60.0)
RUN_SPEED_MPS = (RUN_SPEED_MPM / 60.0)
RUN_SPEED_PPS = (RUN_SPEED_MPS * PIXEL_PER_METER)

# 좀비 애니메이션 속도: 0.5초에 10프레임
TIME_PER_ACTION = 0.5
ACTION_PER_TIME = 1.0 / TIME_PER_ACTION
FRAMES_PER_ACTION = 10

MIN_X, MAX_X = 800, 1600  # 좀비가 오가는 구간


class Zombie:
    images = None
    font = None
    
    def load_images(self):
        if Zombie.images is None:
            Zombie.images = {
                'Walk': [load_image(f'./zombie/Walk ({i}).png') for i in range(1, 11)]
            }
            Zombie.font = load_font('ENCR10B.TTF', 40)
            

    def __init__(self):
        
        self.load_images()
        self.x, self.y = random.randint(MIN_X, MAX_X), 150
        self.frame = random.randint(0, 9)
        self.dir = random.choice([-1, 1])
        self.ball_count = 0

    def update(self):
        dt = game_framework.frame_time
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * dt) % FRAMES_PER_ACTION
        self.x += self.dir * RUN_SPEED_PPS * dt
        if self.x > MAX_X:
            self.dir = -1
        elif self.x < MIN_X:
            self.dir = 1
        self.x = clamp(MIN_X, self.x, MAX_X)

    def draw(self):
        image = Zombie.images['Walk'][int(self.frame)]

        if self.ball_count==0:
            if self.dir < 0:
                image.composite_draw(0, 'h', self.x, self.y, 200, 200)
            else:
                image.draw(self.x, self.y, 200, 200)
            draw_rectangle(*self.get_bb())
        if self.ball_count==1:
            if self.dir < 0:
                image.composite_draw(0, 'h', self.x, self.y-50, 100, 100)
            else:
                image.draw(self.x, self.y-50, 100, 100)
            draw_rectangle(*self.get_bb())
        
        Zombie.font.draw(self.x - 10, self.y + 60, f'{self.ball_count}', (0, 0, 255))
        

    def get_bb(self):
        if self.ball_count==0:
            return self.x - 100, self.y - 100, self.x + 100, self.y + 100
        if self.ball_count==1:
             return self.x - 50, self.y - 100, self.x + 50, self.y

    def handle_collision(self, group, other):
        image = Zombie.images['Walk'][int(self.frame)]
        if group == 'zombie:ball':
            self.ball_count += 1
            if self.ball_count == 1:
                image.draw(self.x, self.y, 200, 200)
            elif self.ball_count == 2:
                game_world.remove_object(self)



