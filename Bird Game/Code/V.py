import pygame, sys, random, math, time
from collections import deque
from enum import Enum

try:
    import numpy as np
    HAVE_NUMPY = True
except Exception:
    HAVE_NUMPY = False

pygame.init()
try:
    pygame.mixer.init(frequency=22050)
except Exception:
    pass


W, H = 480, 760
SCREEN = pygame.display.set_mode((W, H))
pygame.display.set_caption("Flappy HD v2.2 — Themes Edition (Improved)")
CLOCK = pygame.time.Clock()
FPS = 60

GRAVITY = 0.48
FLAP_POWER = -9.0
BASE_SPEED = 3.0
PIPE_GAP = 160
PIPE_W = 78
PIPE_SPAWN_INTERVAL = 1600
GROUND_H = 80
BIRD_X = 95
HIGH_SCORE_FILE = "highscore_v2.txt"

THEMES = [
    {"name":"Day","sky_top":(90,180,255),"sky_bottom":(20,100,180),
     "hill_far":(20,90,30),"hill_mid":(46,120,50),"hill_near":(34,139,34),
     "pipe":(45,200,90),"pipe_edge":(14,100,30),"pipe_cap":(50,50,50),
     "ground":(220,180,130),"ground_line":(160,100,60),"text":(255,250,240)},
    {"name":"Night","sky_top":(10,20,50),"sky_bottom":(40,50,90),
     "hill_far":(5,25,10),"hill_mid":(10,35,15),"hill_near":(15,45,20),
     "pipe":(80,100,140),"pipe_edge":(30,40,60),"pipe_cap":(40,40,40),
     "ground":(60,50,40),"ground_line":(90,80,70),"text":(255,250,240)},
    {"name":"Sunset","sky_top":(255,120,30),"sky_bottom":(200,40,80),
     "hill_far":(40,20,10),"hill_mid":(60,30,20),"hill_near":(80,40,30),
     "pipe":(100,110,100),"pipe_edge":(40,45,40),"pipe_cap":(50,50,50),
     "ground":(100,80,60),"ground_line":(130,110,90),"text":(255,250,240)},
    {"name":"Forest","sky_top":(100,200,100),"sky_bottom":(40,140,60),
     "hill_far":(20,60,30),"hill_mid":(30,80,40),"hill_near":(40,100,50),
     "pipe":(100,180,80),"pipe_edge":(40,110,50),"pipe_cap":(60,60,60),
     "ground":(140,100,70),"ground_line":(100,70,40),"text":(255,250,240)}
]
current_theme = random.choice(THEMES)
TEXT_COLOR = (255, 250, 240)

class GameState(Enum):
    MENU = 1
    PLAYING = 2
    PAUSED = 3
    GAME_OVER = 4

def load_highscore():
    try:
        with open(HIGH_SCORE_FILE, "r") as f:
            return int(f.read().strip() or 0)
    except Exception:
        return 0

def save_highscore(v):
    try:
        with open(HIGH_SCORE_FILE, "w") as f:
            f.write(str(int(v)))
    except Exception:
        pass

def make_sound(freq=440.0, length=0.12, volume=0.5):
    if not HAVE_NUMPY:
        return None
    sr = 22050
    t = np.linspace(0, length, int(sr * length), False)
    wave = 0.5 * np.sin(2 * math.pi * freq * t) * (np.exp(-3 * t))
    audio = (wave * 32767).astype(np.int16)
    stereo = np.column_stack((audio, audio))
    sound = pygame.mixer.Sound(stereo)
    sound.set_volume(volume)
    return sound

FLAP_SOUND = make_sound(750, 0.08, 0.4) if HAVE_NUMPY else None
SCORE_SOUND = make_sound(1000, 0.12, 0.5) if HAVE_NUMPY else None
HIT_SOUND = make_sound(180, 0.6, 0.6) if HAVE_NUMPY else None
PAUSE_SOUND = make_sound(300, 0.1, 0.3) if HAVE_NUMPY else None
THEME_SOUND = make_sound(1200, 0.1, 0.4) if HAVE_NUMPY else None

def draw_gradient(surface, top_color, bottom_color):
    h = surface.get_height()
    for y in range(h):
        t = y / h
        r = int(top_color[0] + (bottom_color[0] - top_color[0]) * t)
        g = int(top_color[1] + (bottom_color[1] - top_color[1]) * t)
        b = int(top_color[2] + (bottom_color[2] - top_color[2]) * t)
        pygame.draw.line(surface, (r, g, b), (0, y), (W, y))

def rounded_rect(surface, rect, color, radius):
    pygame.draw.rect(surface, color, rect, border_radius=int(radius))

def create_background_surface(theme):
    bg = pygame.Surface((W, H))
    draw_gradient(bg, theme["sky_top"], theme["sky_bottom"])
    return bg

def change_theme(hills_list, old_theme):
    global current_theme
    possible = [t for t in THEMES if t["name"] != old_theme["name"]]
    current_theme = random.choice(possible) if possible else random.choice(THEMES)
    hills_list[0].color = current_theme["hill_far"]
    hills_list[1].color = current_theme["hill_mid"]
    hills_list[2].color = current_theme["hill_near"]
    new_bg = create_background_surface(current_theme)
    if THEME_SOUND:
        try: THEME_SOUND.play()
        except: pass
    return current_theme, new_bg

class Cloud:
    def __init__(self):
        self.x = random.uniform(-100, W + 100)
        self.y = random.uniform(30, 260)
        self.s = random.uniform(0.5, 1.4)
        self.w = random.randint(60, 160)

    def update(self, dt):
        self.x -= 20 * self.s * dt
        if self.x < -self.w - 40:
            self.__init__()
            self.x = W + 40

    def draw(self, surf):
        o = pygame.Surface((self.w + 40, int(self.w * 0.6)), pygame.SRCALPHA)
        pygame.draw.ellipse(o, (255, 255, 255, 200), (0, 0, self.w + 40, int(self.w * 0.6)))
        pygame.draw.ellipse(o, (245, 245, 245, 200), (20, int(self.w*0.1), self.w, int(self.w*0.45)))
        surf.blit(o, (self.x, self.y))

clouds = [Cloud() for _ in range(7)]

class HillLayer:
    def __init__(self, color, speed, scale, y_offset):
        self.color = color
        self.speed = speed
        self.scale = scale
        self.y_offset = y_offset
        self.offset = 0
        self.points = []
        for i in range(-50, W + 150, 40):
            h = random.uniform(20, 80) * self.scale
            self.points.append((i, H - GROUND_H - h - self.y_offset))

    def update(self, dt):
        self.offset = (self.offset - self.speed * dt * 60) % 200

    def draw(self, surf):
        pts = []
        for (x, y) in self.points:
            pts.append((x + self.offset, y))
        pts = [(pts[0][0] - 200, H), *pts, (pts[-1][0] + 200, H)]
        pygame.draw.polygon(surf, self.color, pts)

hills = [
    HillLayer(current_theme["hill_far"], 0.15, 0.6, 60),
    HillLayer(current_theme["hill_mid"], 0.4, 0.9, 30),
    HillLayer(current_theme["hill_near"], 1.0, 1.2, 5),
]

class Particle:
    def __init__(self, x, y, vx, vy, life, color):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = life
        self.maxlife = life
        self.color = color

    def update(self, dt):
        self.life -= dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 30 * dt

    def draw(self, surf):
        if self.life <= 0: return
        a = max(0, min(255, int(255 * (self.life / self.maxlife))))
        pygame.draw.circle(surf, (*self.color, a), (int(self.x), int(self.y)),
                           max(1, int(4 * (self.life / self.maxlife))))

particles = []

class Bird:
    def __init__(self):
        self.x = BIRD_X
        self.y = H//2
        self.v = 0.0
        self.angle = 0.0
        self.w, self.h = 38, 28
        self.frame = 0
        self.trail = deque(maxlen=8)
        self.alive = True

    def flap(self):
        self.v = FLAP_POWER
        self.spawn_particles(8, scale=1.0)
        if FLAP_SOUND:
            try: FLAP_SOUND.play()
            except: pass

    def update(self, dt):
        self.frame += 1
        self.v += GRAVITY
        self.y += self.v
        if self.y < 0:
            
            self.y = 0
            self.v = abs(self.v) * 0.25
        target_angle = -25 if self.v < -2 else min(85, int(self.v * 6))
        self.angle += (target_angle - self.angle) * min(1, 12 * dt)
        self.trail.appendleft((self.x + self.w/2, self.y + self.h/2, self.angle))
        for p in particles[:]:
            p.update(dt)
            if p.life <= 0:
                particles.remove(p)

    def spawn_particles(self, count=6, scale=1.0):
        for _ in range(count):
            ang = random.uniform(-math.pi/2 - 0.6, -math.pi/2 + 0.6)
            s = random.uniform(80, 180) * scale
            vx = math.cos(ang) * s
            vy = math.sin(ang) * s
            color = (255, 200, random.randint(10, 40))
            particles.append(Particle(self.x + 8, self.y + self.h/2, vx, vy,
                                      random.uniform(0.4, 0.9), color))

    def rect(self):
        return pygame.Rect(self.x, self.y, self.w, self.h)

    def draw(self, surf):
        for i, (tx, ty, ta) in enumerate(list(self.trail)[::2]):
            a = max(0, 180 - i*18)
            s = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
            self._draw_bird_on(s, alpha=a, scale=1.0 - i*0.05)
            rot = pygame.transform.rotate(s, ta)
            r = rot.get_rect(center=(int(tx), int(ty)))
            surf.blit(rot, r.topleft)

        bsurf = pygame.Surface((self.w*2, self.h*2), pygame.SRCALPHA)
        self._draw_bird_on(bsurf, alpha=255, scale=1.0)
        rot = pygame.transform.rotate(bsurf, self.angle)
        r = rot.get_rect(center=(int(self.x + self.w/2), int(self.y + self.h/2)))
        surf.blit(rot, r.topleft)

    def _draw_bird_on(self, surface, alpha=255, scale=1.0):
        sw, sh = surface.get_width(), surface.get_height()
        cx, cy = sw//2, sh//2
        body_w = int(self.w * 1.0 * scale)
        body_h = int(self.h * 1.0 * scale)
        shadow = (0,0,0,max(1,int(alpha*0.08)))
        pygame.draw.ellipse(surface, shadow, (cx - body_w//2 + 6, cy + body_h//2, body_w, body_h//4))
        pygame.draw.ellipse(surface, (255,215,50,alpha), (cx - body_w//2, cy - body_h//2, body_w, body_h))
        pygame.draw.ellipse(surface, (255,160,20,alpha), (cx - body_w//2 + 6, cy - body_h//2 + 6, body_w - 10, body_h - 10))
        wing_y = cy - 2 + math.sin(self.frame * 0.35) * (6 * scale)
        pygame.draw.ellipse(surface, (255,180,0,alpha), (cx - 6, wing_y, int(body_w*0.6), int(body_h*0.6)))
        pygame.draw.circle(surface, (255,255,255,alpha), (cx + body_w//4, cy - body_h//6), max(2, int(3*scale)))
        pygame.draw.circle(surface, (0,0,0,alpha), (cx + body_w//4, cy - body_h//6), max(1, int(1*scale)))
        pygame.draw.polygon(surface, (255,140,30,alpha),
                            [(cx + body_w//2 - 6, cy), (cx + body_w//2 + 10, cy - 3), (cx + body_w//2 + 10, cy + 4)])

class Pipe:
    def __init__(self, x):
        self.x = x
        self.gap_y = random.randint(120, H - GROUND_H - 120 - PIPE_GAP)
        self.passed = False
        self.w = PIPE_W

    def update(self, dt, speed):
        self.x -= speed * dt * 60

    def rects(self):
        top = pygame.Rect(self.x, 0, self.w, self.gap_y)
        bottom = pygame.Rect(self.x, self.gap_y + PIPE_GAP, self.w,
                             H - (self.gap_y + PIPE_GAP) - GROUND_H)
        return top, bottom

    def draw(self, surf, theme):
        top, bottom = self.rects()
        cap_h = 22
        cap_w_adj = 8
        pipe_col = theme["pipe"]
        pipe_edge = theme["pipe_edge"]

        rounded_rect(surf, top, pipe_col, 14)
        rounded_rect(surf, bottom, pipe_col, 14)
        pygame.draw.rect(surf, pipe_edge, top, 4, border_radius=14)
        pygame.draw.rect(surf, pipe_edge, bottom, 4, border_radius=14)

        top_cap_rect = pygame.Rect(top.x - cap_w_adj//2, top.height - cap_h, self.w + cap_w_adj, cap_h)
        bottom_cap_rect = pygame.Rect(bottom.x - cap_w_adj//2, bottom.y, self.w + cap_w_adj, cap_h)
        rounded_rect(surf, top_cap_rect, pipe_col, 6)
        rounded_rect(surf, bottom_cap_rect, pipe_col, 6)
        pygame.draw.rect(surf, pipe_edge, top_cap_rect, 4, border_radius=6)
        pygame.draw.rect(surf, pipe_edge, bottom_cap_rect, 4, border_radius=6)

        
        highlight_w = max(6, int(self.w * 0.18))
        if top.height - 30 - cap_h > 0:
            o = pygame.Surface((highlight_w, max(20, top.height - 30 - cap_h)), pygame.SRCALPHA)
            o.fill((255,255,255,60))
            surf.blit(o, (top.x + 8, top.y + 12))
        if bottom.height - 30 - cap_h > 0:
            o2 = pygame.Surface((highlight_w, max(20, bottom.height - 30 - cap_h)), pygame.SRCALPHA)
            o2.fill((255,255,255,60))
            surf.blit(o2, (bottom.x + 8, bottom.y + 12 + cap_h))

class Ground:
    def __init__(self):
        self.offset = 0.0

    def update(self, dt, speed):
        self.offset = (self.offset - speed * dt * 60) % 60

    def draw(self, surf, theme):
        rect = pygame.Rect(0, H - GROUND_H, W, GROUND_H)
        pygame.draw.rect(surf, theme["ground"], rect)
        for i in range(-2, W//30 + 4):
            x = i*30 + int(self.offset)
            pygame.draw.line(surf, theme["ground_line"], (x, H - GROUND_H), (x+20, H), 3)

def draw_text(surf, txt, size, x, y, center=True, color=TEXT_COLOR, bold=False):
    font = pygame.font.SysFont(None, size, bold=bold)
    s = font.render(str(txt), True, color)
    if center:
        r = s.get_rect(center=(x, y))
    else:
        r = s.get_rect(topleft=(x, y))
    surf.blit(s, r)

def reset_game_state(hills_list):
    bird = Bird()
    pipes = []
    score = 0
    speed = BASE_SPEED
    last_spawn = pygame.time.get_ticks() - 200
    particles.clear()
    new_theme, new_bg = change_theme(hills_list, current_theme)
    return bird, pipes, score, speed, last_spawn, new_theme, new_bg

def main():
    global current_theme
    bird = Bird()
    pipes = []
    score = 0
    speed = BASE_SPEED
    last_spawn = 0
    ground = Ground()
    game_state = GameState.MENU
    highscore = load_highscore()
    current_theme, BACKGROUND_SURFACE = change_theme(hills, random.choice(THEMES))

    show_sound = True
    score_pop = 0.0
    score_pop_time = 0.25
    running = True

   
    btn_play = pygame.Rect(W//2 - 90, H//2 - 15, 180, 44)
    btn_quit = pygame.Rect(W//2 - 90, H//2 + 40, 180, 36)

    while running:
        dt = CLOCK.tick(FPS) / 1000.0
        if dt > 0.05:
            dt = 0.05

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_highscore(highscore)
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if game_state == GameState.PLAYING:
                        game_state = GameState.PAUSED
                        if PAUSE_SOUND and show_sound:
                            try: PAUSE_SOUND.play()
                            except: pass
                    elif game_state == GameState.PAUSED:
                        game_state = GameState.PLAYING
                        if PAUSE_SOUND and show_sound:
                            try: PAUSE_SOUND.play()
                            except: pass
                    elif game_state in (GameState.MENU, GameState.GAME_OVER):
                        save_highscore(highscore)
                        running = False

                if event.key == pygame.K_SPACE:
                    if game_state == GameState.MENU:
                        bird, pipes, score, speed, last_spawn, current_theme, BACKGROUND_SURFACE = reset_game_state(hills)
                        game_state = GameState.PLAYING
                        bird.flap()
                    elif game_state == GameState.PLAYING:
                        bird.flap()
                    elif game_state == GameState.GAME_OVER:
                        bird, pipes, score, speed, last_spawn, current_theme, BACKGROUND_SURFACE = reset_game_state(hills)
                        game_state = GameState.MENU

                if event.key == pygame.K_r and game_state == GameState.GAME_OVER:
                    bird, pipes, score, speed, last_spawn, current_theme, BACKGROUND_SURFACE = reset_game_state(hills)
                    game_state = GameState.MENU

                if event.key == pygame.K_m:
                    # toggle sounds
                    show_sound = not show_sound

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                if game_state == GameState.MENU:
                    if btn_play.collidepoint(mx, my):
                        bird, pipes, score, speed, last_spawn, current_theme, BACKGROUND_SURFACE = reset_game_state(hills)
                        game_state = GameState.PLAYING
                        bird.flap()
                    elif btn_quit.collidepoint(mx, my):
                        save_highscore(highscore)
                        running = False
                    else:
                        bird, pipes, score, speed, last_spawn, current_theme, BACKGROUND_SURFACE = reset_game_state(hills)
                        game_state = GameState.PLAYING
                        bird.flap()
                elif game_state == GameState.PLAYING:
                    bird.flap()
                elif game_state == GameState.GAME_OVER:
                    bird, pipes, score, speed, last_spawn, current_theme, BACKGROUND_SURFACE = reset_game_state(hills)
                    game_state = GameState.MENU

        SCREEN.blit(BACKGROUND_SURFACE, (0, 0))

        for c in clouds:
            c.update(dt)
            c.draw(SCREEN)
        for h in hills:
            if game_state != GameState.PAUSED:
                h.update(dt)
            h.draw(SCREEN)

        if game_state == GameState.PLAYING:
            now = pygame.time.get_ticks()
            if now - last_spawn > PIPE_SPAWN_INTERVAL:
                pipes.append(Pipe(W + 40))
                last_spawn = now

            for p in pipes:
                p.update(dt, speed)

            pipes = [p for p in pipes if p.x > -PIPE_W - 40]

            bird.update(dt)
            ground.update(dt, speed)

            for p in pipes:
                top, bottom = p.rects()
                if bird.rect().colliderect(top) or bird.rect().colliderect(bottom):
                    game_state = GameState.GAME_OVER
                    bird.spawn_particles(18, scale=1.4)
                    if HIT_SOUND and show_sound:
                        try: HIT_SOUND.play()
                        except: pass

                if not p.passed and p.x + p.w < bird.x:
                    p.passed = True
                    score += 1
                    score_pop = 1.0
                    if SCORE_SOUND and show_sound:
                        try: SCORE_SOUND.play()
                        except: pass
                    if score > highscore:
                        highscore = score
                        save_highscore(highscore)
                    speed = BASE_SPEED + min(4.0, score * 0.08)
                    if score > 0 and score % 10 == 0:
                        current_theme, BACKGROUND_SURFACE = change_theme(hills, current_theme)

            if bird.y + bird.h >= H - GROUND_H:
                game_state = GameState.GAME_OVER
                bird.spawn_particles(24, scale=1.6)
                if HIT_SOUND and show_sound:
                    try: HIT_SOUND.play()
                    except: pass

        elif game_state == GameState.GAME_OVER:
            if bird.y + bird.h < H - GROUND_H:
                bird.update(dt)
            ground.update(dt, speed)
        elif game_state == GameState.PAUSED:
            pass
        elif game_state == GameState.MENU:
            bird.y = H//2 + math.sin(time.time() * 2.5) * 10
            bird.angle = 0
            bird.v = 0
            ground.update(dt, speed)

        for p in pipes:
            p.draw(SCREEN, current_theme)

        ground.draw(SCREEN, current_theme)

        for p in particles:
            p.draw(SCREEN)

        bird.draw(SCREEN)

        draw_text(SCREEN, f"High: {highscore}", 22, 10, 10, center=False)

        if score_pop > 0:
            score_pop -= dt / score_pop_time
            pop_scale = 1.0 + 0.6 * score_pop
        else:
            pop_scale = 1.0

        if game_state in (GameState.PLAYING, GameState.PAUSED, GameState.GAME_OVER):
            font = pygame.font.SysFont(None, int(56 * pop_scale), bold=True)
            txt = font.render(str(score), True, TEXT_COLOR)
            SCREEN.blit(txt, (W//2 - txt.get_width()//2, 30))

        if game_state == GameState.MENU:
            overlay = pygame.Surface((W, H), pygame.SRCALPHA)
            overlay.fill((0,0,0,60))
            SCREEN.blit(overlay, (0,0))
            draw_text(SCREEN, "FLAPPY HD v2.2", 52, W//2, H//2 - 80, center=True, bold=True)
            pygame.draw.rect(SCREEN, (40,40,40,180), btn_play, border_radius=10)
            pygame.draw.rect(SCREEN, (30,30,30,160), btn_quit, border_radius=8)
            draw_text(SCREEN, "Play", 28, btn_play.centerx, btn_play.centery, bold=True)
            draw_text(SCREEN, "Quit", 22, btn_quit.centerx, btn_quit.centery)
            draw_text(SCREEN, "SPACE or Click to Fly | M = toggle sound", 18, W//2, H//2 + 100)
        elif game_state == GameState.GAME_OVER:
            overlay = pygame.Surface((W, H), pygame.SRCALPHA)
            overlay.fill((0,0,0,140))
            SCREEN.blit(overlay, (0,0))
            draw_text(SCREEN, "GAME OVER", 64, W//2, H//2 - 60, center=True, color=(255,100,100), bold=True)
            draw_text(SCREEN, f"Score: {score}", 34, W//2, H//2 + 0)
            draw_text(SCREEN, f"High: {highscore}", 22, W//2, H//2 + 44)
            draw_text(SCREEN, "Press SPACE or Click to return to Menu", 18, W//2, H//2 + 88)
        elif game_state == GameState.PAUSED:
            overlay = pygame.Surface((W, H), pygame.SRCALPHA)
            overlay.fill((0,0,0,140))
            SCREEN.blit(overlay, (0,0))
            draw_text(SCREEN, "PAUSED", 64, W//2, H//2 - 60, center=True, color=(100,100,255), bold=True)
            draw_text(SCREEN, "Press ESC to resume", 22, W//2, H//2 + 44)

        pygame.display.flip()

    save_highscore(highscore)
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
