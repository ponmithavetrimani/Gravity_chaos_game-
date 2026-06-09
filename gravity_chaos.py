import cv2
import numpy as np
import random
import math
import time

WIDTH, HEIGHT = 700, 700
FPS_TARGET = 60

BALL_TYPES = {
    "normal":   {"color": (80, 200, 255),  "gravity": 1.0,  "drift": 0.0,  "bounces": 0, "points": +10, "label": "CATCH",   "evil": False},
    "fast":     {"color": (50,  50,  255),  "gravity": 2.5,  "drift": 0.0,  "bounces": 0, "points": +25, "label": "FAST!",   "evil": False},
    "floaty":   {"color": (200, 255, 100),  "gravity": 0.3,  "drift": 0.0,  "bounces": 0, "points": +15, "label": "FLOAT",   "evil": False},
    "sideways": {"color": (255, 180,  50),  "gravity": 0.5,  "drift": 3.5,  "bounces": 0, "points": +20, "label": "DRIFT",   "evil": False},
    "reverse":  {"color": (180,  80, 255),  "gravity":-1.0,  "drift": 0.0,  "bounces": 0, "points": +40, "label": "REVERSE", "evil": False},
    "bouncy":   {"color": (50,  255, 200),  "gravity": 1.2,  "drift": 0.0,  "bounces": 3, "points": +30, "label": "BOUNCE",  "evil": False},
    "evil":     {"color": (30,   30, 200),  "gravity": 1.5,  "drift": 0.0,  "bounces": 0, "points": -20, "label": "AVOID!",  "evil": True},
    "ghost":    {"color": (140, 140, 140),  "gravity": 0.8,  "drift": 1.0,  "bounces": 0, "points": +35, "label": "GHOST",   "evil": False},
}

SPAWN_WEIGHTS = [30, 15, 15, 12, 8, 10, 15, 8]  
BALL_NAMES    = list(BALL_TYPES.keys())

CATCHER_Y     = HEIGHT - 40
CATCHER_W     = 120
CATCHER_H     = 18

class Particle:
    def __init__(self, x, y, color):
        self.x  = float(x)
        self.y  = float(y)
        angle   = random.uniform(0, 2 * math.pi)
        speed   = random.uniform(2, 8)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.life = 1.0
        self.decay = random.uniform(0.04, 0.09)
        self.radius = random.randint(3, 7)
        self.color  = color

    def update(self):
        self.x    += self.vx
        self.y    += self.vy
        self.vy   += 0.25          # small gravity on particles
        self.life -= self.decay

    def draw(self, frame):
        if self.life <= 0:
            return
        alpha  = max(0.0, self.life)
        r, g, b = self.color
        col    = (int(b * alpha), int(g * alpha), int(r * alpha))   # BGR
        cv2.circle(frame, (int(self.x), int(self.y)), self.radius, col, -1)

class Ball:
    def __init__(self, level=1):
        kind        = random.choices(BALL_NAMES, weights=SPAWN_WEIGHTS)[0]
        self.kind   = kind
        cfg         = BALL_TYPES[kind]
        self.color  = cfg["color"]
        self.gravity_mul  = cfg["gravity"]
        self.drift        = cfg["drift"] * random.choice([-1, 1])
        self.bounces_left = cfg["bounces"]
        self.points       = cfg["points"]
        self.label        = cfg["label"]
        self.evil         = cfg["evil"]
        self.radius       = random.randint(10, 18)

        speed_scale = 1 + (level - 1) * 0.15

        if self.gravity_mul < 0:
            self.x  = float(random.randint(self.radius, WIDTH - self.radius))
            self.y  = float(HEIGHT - self.radius - 5)
            self.vy = -random.uniform(3, 6) * speed_scale
        else:
            self.x  = float(random.randint(self.radius, WIDTH - self.radius))
            self.y  = float(self.radius)
            self.vy = random.uniform(2, 5) * speed_scale

        self.vx   = self.drift
        self.alive = True
        self.trail: list[tuple] = []     
        self.age   = 0

    def update(self):
        self.age  += 1
        self.trail.append((int(self.x), int(self.y)))
        if len(self.trail) > 12:
            self.trail.pop(0)

        self.vy   += 0.18 * self.gravity_mul
        self.x    += self.vx
        self.y    += self.vy
        if self.x - self.radius < 0:
            self.x  = float(self.radius)
            self.vx = abs(self.vx)
        if self.x + self.radius > WIDTH:
            self.x  = float(WIDTH - self.radius)
            self.vx = -abs(self.vx)

        if self.y + self.radius >= CATCHER_Y and self.bounces_left > 0:
            self.vy = -abs(self.vy) * 0.85
            self.y  = float(CATCHER_Y - self.radius)
            self.bounces_left -= 1

    def is_out(self):
        """Ball left the playfield without being caught."""
        if self.gravity_mul < 0:
            return self.y < -self.radius * 2
        return self.y > HEIGHT + self.radius * 2

    def draw(self, frame):
        # Trail
        for i, (tx, ty) in enumerate(self.trail):
            alpha  = (i + 1) / len(self.trail)
            r = int(self.radius * alpha * 0.6)
            if r < 1:
                continue
            b, g, rv = self.color
            col = (int(b * alpha * 0.5), int(g * alpha * 0.5), int(rv * alpha * 0.5))
            cv2.circle(frame, (tx, ty), r, col, -1)

        cv2.circle(frame, (int(self.x), int(self.y)), self.radius + 4, self.color, 1)

        cv2.circle(frame, (int(self.x), int(self.y)), self.radius, self.color, -1)

        font_scale = 0.38
        text_size  = cv2.getTextSize(self.label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)[0]
        tx = int(self.x) - text_size[0] // 2
        ty = int(self.y) - self.radius - 6
        cv2.putText(frame, self.label, (tx, ty),
                    cv2.FONT_HERSHEY_SIMPLEX, font_scale, self.color, 1, cv2.LINE_AA)

class Catcher:
    def __init__(self):
        self.x = WIDTH // 2
        self.glow = 0.0     # flash when catching

    def draw(self, frame):
        hw  = CATCHER_W // 2
        x1, x2 = self.x - hw, self.x + hw
        y1, y2 = CATCHER_Y, CATCHER_Y + CATCHER_H

        # Glow when active
        if self.glow > 0:
            gv  = int(self.glow * 255)
            cv2.rectangle(frame, (x1 - 6, y1 - 6), (x2 + 6, y2 + 6),
                          (gv, gv, gv), 2)
            self.glow = max(0.0, self.glow - 0.06)

        # Main catcher bar — gradient-like using two rects
        cv2.rectangle(frame, (x1, y1), (x2, y2), (60, 220, 255), -1)
        cv2.rectangle(frame, (x1, y1), (x2, y1 + 5), (120, 255, 255), -1)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 160, 200), 2)

    def check_catch(self, ball: Ball):
        hw = CATCHER_W // 2
        bx, by = int(ball.x), int(ball.y)
        if (self.x - hw - ball.radius < bx < self.x + hw + ball.radius and
                CATCHER_Y - ball.radius - 4 < by < CATCHER_Y + CATCHER_H + ball.radius):
            self.glow = 1.0
            return True
        return False

class ScorePop:
    def __init__(self, x, y, text, color):
        self.x    = float(x)
        self.y    = float(y)
        self.text = text
        self.color = color
        self.life  = 1.0

    def update(self):
        self.y   -= 1.2
        self.life -= 0.025

    def draw(self, frame):
        if self.life <= 0:
            return
        alpha = max(0.0, self.life)
        b, g, r = self.color
        col = (int(b * alpha), int(g * alpha), int(r * alpha))
        cv2.putText(frame, self.text, (int(self.x), int(self.y)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, col, 2, cv2.LINE_AA)

def draw_panel(frame, x1, y1, x2, y2, color=(20, 20, 30), alpha=0.6):
    overlay = frame.copy()
    cv2.rectangle(overlay, (x1, y1), (x2, y2), color, -1)
    cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
    cv2.rectangle(frame, (x1, y1), (x2, y2), (60, 60, 80), 1)

mouse_x = [WIDTH // 2]
def on_mouse(event, x, y, flags, param):
    mouse_x[0] = x

STARS = [(random.randint(0, WIDTH), random.randint(0, HEIGHT),
          random.uniform(0.3, 1.0)) for _ in range(120)]


def draw_background(frame, tick):
    frame[:] = (8, 5, 15)    # deep dark blue
    for sx, sy, brightness in STARS:
        twinkle = 0.6 + 0.4 * math.sin(tick * 0.05 + sx)
        v = int(brightness * twinkle * 180)
        cv2.circle(frame, (sx, sy), 1, (v, v, v), -1)


def draw_hud(frame, score, lives, level, combo, high_score):
    draw_panel(frame, 0, 0, WIDTH, 38)

    # Score
    cv2.putText(frame, f"SCORE  {score:06d}", (12, 26),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 220, 255), 1, cv2.LINE_AA)

    # High score
    cv2.putText(frame, f"BEST  {high_score:06d}", (WIDTH // 2 - 60, 26),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 100), 1, cv2.LINE_AA)

    # Level
    cv2.putText(frame, f"LVL {level}", (WIDTH - 130, 26),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 255, 160), 1, cv2.LINE_AA)

    # Lives as circles
    for i in range(lives):
        cv2.circle(frame, (WIDTH - 28 + i * 0 - (lives - 1 - i) * 18, 20), 7,
                   (80, 80, 255), -1)

    # Combo
    if combo > 1:
        draw_panel(frame, WIDTH // 2 - 55, 42, WIDTH // 2 + 55, 68, (40, 10, 10))
        cv2.putText(frame, f"x{combo} COMBO!", (WIDTH // 2 - 50, 62),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (80, 120, 255), 2, cv2.LINE_AA)

    # Zone line
    cv2.line(frame, (0, CATCHER_Y - 8), (WIDTH, CATCHER_Y - 8), (30, 30, 50), 1)


def draw_legend(frame):
    draw_panel(frame, 0, HEIGHT - 200, 165, HEIGHT, (10, 10, 20), 0.75)
    cv2.putText(frame, "BALL GUIDE", (8, HEIGHT - 185),
                cv2.FONT_HERSHEY_SIMPLEX, 0.38, (150, 150, 180), 1, cv2.LINE_AA)
    entries = [
        ("CATCH  +10",  BALL_TYPES["normal"]["color"]),
        ("FAST   +25",  BALL_TYPES["fast"]["color"]),
        ("FLOAT  +15",  BALL_TYPES["floaty"]["color"]),
        ("DRIFT  +20",  BALL_TYPES["sideways"]["color"]),
        ("BOUNCE +30",  BALL_TYPES["bouncy"]["color"]),
        ("REVERSE+40",  BALL_TYPES["reverse"]["color"]),
        ("GHOST  +35",  BALL_TYPES["ghost"]["color"]),
        ("AVOID! -20",  BALL_TYPES["evil"]["color"]),
    ]
    for i, (txt, col) in enumerate(entries):
        y = HEIGHT - 170 + i * 20
        cv2.circle(frame, (14, y - 3), 5, col, -1)
        cv2.putText(frame, txt, (24, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.33, col, 1, cv2.LINE_AA)

def game_over_screen(score, high_score, level):
    frame = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    frame[:] = (10, 5, 20)
    draw_panel(frame, WIDTH // 2 - 180, HEIGHT // 2 - 130,
               WIDTH // 2 + 180, HEIGHT // 2 + 130, (20, 10, 40), 0.9)

    cv2.putText(frame, "GAME  OVER", (WIDTH // 2 - 150, HEIGHT // 2 - 85),
                cv2.FONT_HERSHEY_DUPLEX, 1.0, (60, 80, 255), 2, cv2.LINE_AA)
    cv2.putText(frame, f"Score : {score}", (WIDTH // 2 - 100, HEIGHT // 2 - 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (80, 220, 255), 2, cv2.LINE_AA)
    cv2.putText(frame, f"Best  : {high_score}", (WIDTH // 2 - 100, HEIGHT // 2 + 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (200, 200, 80), 2, cv2.LINE_AA)
    cv2.putText(frame, f"Level : {level}", (WIDTH // 2 - 100, HEIGHT // 2 + 50),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (100, 255, 160), 2, cv2.LINE_AA)
    cv2.putText(frame, "R = Restart    Q = Quit", (WIDTH // 2 - 135, HEIGHT // 2 + 105),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (160, 160, 160), 1, cv2.LINE_AA)

    cv2.imshow("GRAVITY CHAOS", frame)


def run_game():
    cv2.namedWindow("GRAVITY CHAOS")
    cv2.setMouseCallback("GRAVITY CHAOS", on_mouse)

    high_score = 0

    while True:   # restart loop
        score      = 0
        lives      = 5
        level      = 1
        combo      = 0
        spawn_rate = 90          # frames between spawns
        tick       = 0
        balls: list[Ball]          = []
        particles: list[Particle]  = []
        pops: list[ScorePop]       = []
        catcher = Catcher()
        next_spawn = spawn_rate

        game_running = True

        while game_running:
            tick += 1
            frame = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)

            # Background
            draw_background(frame, tick)

            # Level up every 300 score
            level = max(1, score // 300 + 1)
            spawn_rate = max(25, 90 - (level - 1) * 8)

            # Spawn
            next_spawn -= 1
            if next_spawn <= 0:
                balls.append(Ball(level))
                next_spawn = spawn_rate + random.randint(-10, 10)
                # Occasionally spawn double
                if random.random() < 0.15 + level * 0.02:
                    balls.append(Ball(level))

            # Update catcher
            catcher.x = max(CATCHER_W // 2,
                            min(WIDTH - CATCHER_W // 2, mouse_x[0]))

            # Update balls
            for ball in balls[:]:
                ball.update()

                # Catch check
                if catcher.check_catch(ball):
                    balls.remove(ball)
                    if ball.evil:
                        combo  = 0
                        lives -= 1
                        color  = (30, 30, 220)
                        text   = f"-{abs(ball.points)}"
                        score  = max(0, score + ball.points)
                    else:
                        combo += 1
                        bonus  = combo // 3    # bonus per 3 combos
                        pts    = ball.points * max(1, combo // 3 + 1)
                        score += pts
                        color  = ball.color
                        text   = f"+{pts}" + (" COMBO" if combo > 1 else "")

                    pops.append(ScorePop(ball.x - 20, ball.y - 20, text, color))
                    for _ in range(20):
                        particles.append(Particle(ball.x, ball.y, ball.color))
                    continue

                # Out of bounds
                if ball.is_out():
                    balls.remove(ball)
                    if not ball.evil:
                        combo  = 0
                        lives -= 1
                        pops.append(ScorePop(ball.x, CATCHER_Y - 30, "MISS",
                                             (60, 60, 200)))
                    continue

                ball.draw(frame)

            # Particles
            for p in particles[:]:
                p.update()
                p.draw(frame)
                if p.life <= 0:
                    particles.remove(p)

            # Score pops
            for sp in pops[:]:
                sp.update()
                sp.draw(frame)
                if sp.life <= 0:
                    pops.remove(sp)

            # Catcher
            catcher.draw(frame)

            # HUD & legend
            draw_hud(frame, score, lives, level, combo, high_score)
            draw_legend(frame)

            cv2.imshow("GRAVITY CHAOS", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                cv2.destroyAllWindows()
                return
            if key == ord("r"):
                game_running = False    # restart

            if lives <= 0:
                high_score = max(high_score, score)
                game_over_screen(score, high_score, level)
                while True:
                    k = cv2.waitKey(30) & 0xFF
                    if k == ord("q"):
                        cv2.destroyAllWindows()
                        return
                    if k == ord("r"):
                        break
                game_running = False

        high_score = max(high_score, score)


if __name__ == "__main__":
    run_game()