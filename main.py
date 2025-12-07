import math
import numpy as np
import tkinter as tk
import time

# ---------------------------
# Configuração básica
# ---------------------------
WIDTH, HEIGHT = 900, 700
BG_COLOR = "#080A12"
RAY_COLOR = "#F0F0FF"
BH_COLOR = "#0A0A0A"
TEXT_COLOR = "#C8DCFF"
AUX_COLOR = "#334466"

# Unidades normalizadas: c = 1
# Parâmetros do buraco negro
MASS = 1.0  # massa adimensional
G = 1.0     # constante gravitacional (normalizada)
C = 1.0     # velocidade da luz (normalizada)

# Escalas de conversão de coordenadas
SCALE = 120.0  # pixels por unidade de raio
CENTER = np.array([WIDTH // 2, HEIGHT // 2], dtype=float)

# Horizonte de eventos ~ 2GM/c^2 (Schwarzschild radius em unidades normalizadas)
r_s = 2.0 * G * MASS / (C*C)
# Fator visual para o raio desenhado do buraco negro (0.5 = metade)
BH_DRAW_FACTOR = 0.25

# Integração
DT = 0.002  # passo de integração no parâmetro afim
MAX_STEPS = 20000

# Controle
INITIAL_ANGULAR_VEL = 0.0  # componente angular inicial extra
RAY_SPAWN_COUNT = 16       # quantidade de raios por clique
RAY_MAX_LENGTH = 3000      # pontos máximos salvos por raio
MAX_TOTAL_RAYS = 2000      # limite global para evitar consumo excessivo
PAUSED = False

# ---------------------------
# Utilidades de coordenadas
# ---------------------------

def pol_to_cart(r, phi):
    x = r * math.cos(phi)
    y = r * math.sin(phi)
    return np.array([x, y], dtype=float)


def cart_to_screen(pos):
    return (CENTER + pos * SCALE).astype(int)

# ---------------------------
# Dinâmica do fóton (aproximação educativa)
# ---------------------------
# Integramos as equações de movimento qualitativas de um fóton em potencial efetivo Schwarzschild.
# Usamos uma forma simplificada: aceleração radial com termo de curvatura que cresce perto de r_s e um acoplamento
# angular tipo centrífugo ajustado para fóton (sem massa). Não é rigorosamente correto, mas produz
# curvaturas visuais plausíveis.


def photon_acceleration(r, phi, vr, vphi, mass):
    # Aproximação mais fiel inspirada no potencial efetivo de fótons em Schwarzschild
    # V_eff = L^2/r^2 - r_s * L^2 / r^3, com L ~ r^2 * vphi
    # -dV/dr => ar ~ vphi^2 * (2*r - 3*r_s)
    # Conservação do momento angular: d/dλ (r^2 vphi) = 0 => aphi = -2 * vr * vphi / r
    eps = 1e-6
    r_eff = max(r, r_s + 1e-4)
    ar = (vphi * vphi) * (2.0 * r_eff - 3.0 * r_s)
    aphi = -2.0 * vr * vphi / max(r_eff, eps)
    return ar, aphi


def rk4_step(state, mass, dt):
    # state = [r, phi, vr, vphi]
    r, phi, vr, vphi = state

    def deriv(s):
        r, phi, vr, vphi = s
        ar, aphi = photon_acceleration(r, phi, vr, vphi, mass)
        # dr/dλ = vr ; dphi/dλ = vphi
        return np.array([vr, vphi, ar, aphi], dtype=float)

    k1 = deriv(state)
    k2 = deriv(state + 0.5 * dt * k1)
    k3 = deriv(state + 0.5 * dt * k2)
    k4 = deriv(state + dt * k3)

    new_state = state + (dt/6.0) * (k1 + 2*k2 + 2*k3 + k4)
    return new_state

# ---------------------------
# Inicialização dos raios
# ---------------------------

class Ray:
    def __init__(self, start_pos, dir_phi, speed=1.0, vphi_extra=0.0):
        # Converte posição inicial cartesiana para polar
        x, y = start_pos
        r = math.hypot(x, y)
        phi = math.atan2(y, x)
        # Velocidade radial inicial (projeção na direção dir_phi relativa à posição)
        # Aproximação: alinhar vr com direção desejada
        heading = np.array([math.cos(dir_phi), math.sin(dir_phi)], dtype=float)
        radial_dir = np.array([math.cos(phi), math.sin(phi)], dtype=float)
        tangential_dir = np.array([-math.sin(phi), math.cos(phi)], dtype=float)

        vr = float(np.dot(heading, radial_dir)) * speed
        vphi = float(np.dot(heading, tangential_dir)) * speed / max(r, 1e-3) + vphi_extra

        self.state = np.array([r, phi, vr, vphi], dtype=float)
        self.alive = True
        self.points = []

    def step(self, mass, dt):
        if not self.alive:
            return
        self.state = rk4_step(self.state, mass, dt)
        r, phi, vr, vphi = self.state
        # Converter para cartesiano para renderização
        pos = pol_to_cart(r, phi)
        # Matar se caiu no horizonte ou saiu da tela
        if r <= r_s * 1.01:
            self.alive = False
        screen_pos = cart_to_screen(pos)
        if not (0 <= screen_pos[0] < WIDTH and 0 <= screen_pos[1] < HEIGHT):
            self.alive = False
        else:
            # Limita comprimento para performance
            if len(self.points) < RAY_MAX_LENGTH:
                self.points.append(tuple(screen_pos))

        # Sem tempo de vida: raios só morrem ao sair da tela ou cair no horizonte

# ---------------------------
# Setup de janela e loop
# ---------------------------

def draw_text(canvas, text, x, y):
    canvas.create_text(x, y, text=text, fill=TEXT_COLOR, anchor="nw", font=("Consolas", 12))


def main():
    global MASS, INITIAL_ANGULAR_VEL, PAUSED, r_s

    root = tk.Tk()
    root.title("Raios de Luz perto de um Buraco Negro (2D)")
    canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg=BG_COLOR, highlightthickness=0)
    canvas.pack()

    rays = []
    show_photon_sphere = True
    last_spawn_info = None  # (r0, b)
    fps_text = ""
    last_time = time.perf_counter()
    frame_accum = 0.0
    frame_count = 0
    spawn_mode = "radial"  # "radial" ou "to-center"
    left_down = False
    last_emit_time = 0.0
    EMIT_INTERVAL = 0.08  # s entre emissões contínuas

    # Posição inicial padrão: esquerda do centro
    launch_x = -WIDTH * 0.35 / SCALE
    launch_y = 0.0

    def on_key(event):
        nonlocal rays, show_photon_sphere
        global MASS, INITIAL_ANGULAR_VEL, PAUSED, r_s
        if event.keysym == "Escape":
            root.quit()
        elif event.keysym == "space":
            PAUSED = not PAUSED
        elif event.keysym.lower() == "r":
            rays.clear()
        elif event.keysym == "Up":
            MASS *= 1.1
            r_s = 2.0 * G * MASS / (C*C)
        elif event.keysym == "Down":
            MASS /= 1.1
            MASS = max(MASS, 0.1)
            r_s = 2.0 * G * MASS / (C*C)
        elif event.keysym == "Right":
            INITIAL_ANGULAR_VEL += 0.02
        elif event.keysym == "Left":
            INITIAL_ANGULAR_VEL -= 0.02
        elif event.keysym.lower() == "p":
            # alterna desenho da esfera de fótons
            show_photon_sphere = not show_photon_sphere
        elif event.keysym.lower() == "b":
            # alterna modo de emissão
            spawn_mode = "to-center" if spawn_mode == "radial" else "radial"

    def on_click(event):
        nonlocal last_spawn_info
        # Converte clique para coordenadas do mundo (centrado e escalado)
        mx, my = float(event.x), float(event.y)
        world = (np.array([mx, my]) - CENTER) / SCALE
        # Dispara um feixe radial de múltiplos raios em torno do ponto clicado
        new_rays = []
        r0 = float(math.hypot(world[0], world[1]))
        b_est = r0
        if spawn_mode == "radial":
            for i in range(RAY_SPAWN_COUNT):
                dir_phi = 2.0 * math.pi * (i / RAY_SPAWN_COUNT)
                new_rays.append(Ray(world, dir_phi, speed=1.0, vphi_extra=INITIAL_ANGULAR_VEL))
        else:  # to-center: todos apontam para o centro
            dir_phi = math.atan2(-world[1], -world[0])
            for _ in range(RAY_SPAWN_COUNT):
                new_rays.append(Ray(world, dir_phi, speed=1.0, vphi_extra=INITIAL_ANGULAR_VEL))
        last_spawn_info = (r0, b_est)
        # Respeita limite global
        total_after = len(rays) + len(new_rays)
        if total_after > MAX_TOTAL_RAYS:
            # Remove antigos para abrir espaço
            to_remove = total_after - MAX_TOTAL_RAYS
            # Remove os mais antigos (início da lista)
            del rays[:to_remove]
        rays.extend(new_rays)

    def on_right_click(event):
        # Clique direito: emite feixe para o centro, independente do modo
        nonlocal last_spawn_info
        mx, my = float(event.x), float(event.y)
        world = (np.array([mx, my]) - CENTER) / SCALE
        r0 = float(math.hypot(world[0], world[1]))
        b_est = r0
        dir_phi = math.atan2(-world[1], -world[0])
        new_rays = [Ray(world, dir_phi, speed=1.0, vphi_extra=INITIAL_ANGULAR_VEL) for _ in range(RAY_SPAWN_COUNT)]
        last_spawn_info = (r0, b_est)
        total_after = len(rays) + len(new_rays)
        if total_after > MAX_TOTAL_RAYS:
            del rays[:total_after - MAX_TOTAL_RAYS]
        rays.extend(new_rays)

    def on_button1(event):
        nonlocal left_down
        left_down = True
        on_click(event)

    def on_button1_release(event):
        nonlocal left_down
        left_down = False

    root.bind("<Key>", on_key)
    canvas.bind("<Button-1>", on_button1)
    canvas.bind("<ButtonRelease-1>", on_button1_release)
    canvas.bind("<Button-3>", on_right_click)

    def on_wheel(event):
        global RAY_SPAWN_COUNT
        delta = event.delta
        if delta > 0:
            RAY_SPAWN_COUNT = min(RAY_SPAWN_COUNT + 2, 128)
        else:
            RAY_SPAWN_COUNT = max(RAY_SPAWN_COUNT - 2, 1)
    canvas.bind("<MouseWheel>", on_wheel)

    def tick():
        nonlocal last_emit_time
        # Atualização
        if not PAUSED:
            for ray in rays:
                if ray.alive:
                    ray.step(MASS, DT)
            # Purga raios mortos periodicamente
            rays[:] = [r for r in rays if r.alive]

            # Emissão contínua com botão pressionado
            if left_down:
                now_t = time.perf_counter()
                if now_t - last_emit_time >= EMIT_INTERVAL:
                    try:
                        mx, my = canvas.winfo_pointerx() - canvas.winfo_rootx(), canvas.winfo_pointery() - canvas.winfo_rooty()
                        fake_event = type("evt", (), {"x": mx, "y": my})
                        on_click(fake_event)
                    except Exception:
                        pass
                    last_emit_time = now_t

        # Render
        canvas.delete("all")

        # Buraco negro (círculo do horizonte)
        canvas.create_oval(
            CENTER[0] - (r_s * BH_DRAW_FACTOR) * SCALE,
            CENTER[1] - (r_s * BH_DRAW_FACTOR) * SCALE,
            CENTER[0] + (r_s * BH_DRAW_FACTOR) * SCALE,
            CENTER[1] + (r_s * BH_DRAW_FACTOR) * SCALE,
            fill=BH_COLOR,
            outline=BH_COLOR
        )

        # Esfera de fótons (r = 1.5 r_s)
        if show_photon_sphere:
            r_ph = 1.5 * r_s
            canvas.create_oval(
                CENTER[0] - r_ph * SCALE,
                CENTER[1] - r_ph * SCALE,
                CENTER[0] + r_ph * SCALE,
                CENTER[1] + r_ph * SCALE,
                outline=AUX_COLOR,
                width=1
            )

        # Raios
        for ray in rays:
            if len(ray.points) > 1:
                # Desenhar polilinha
                coords = []
                for (x, y) in ray.points:
                    coords.extend([x, y])
                # Desenha linha principal
                canvas.create_line(*coords, fill=RAY_COLOR, width=2)
                # Efeito simples: brilho por linhas paralelas leves
                if len(coords) >= 4:
                    canvas.create_line(*coords, fill="#CCD4FF", width=1)

        # FPS
        nonlocal last_time, frame_accum, frame_count, fps_text
        now = time.perf_counter()
        dt_frame = now - last_time
        last_time = now
        frame_accum += dt_frame
        frame_count += 1
        if frame_accum >= 0.5:
            fps_text = f"FPS: {frame_count / frame_accum:.1f}"
            frame_accum = 0.0
            frame_count = 0

        # HUD
        alive_count = sum(1 for r in rays if r.alive)
        draw_text(canvas, f"{fps_text} | Massa: {MASS:.3f} | r_s: {r_s:.3f} | r_ph: {1.5*r_s:.3f}", 10, 10)
        draw_text(canvas, f"Raios: {alive_count} / {len(rays)} | spawn: {RAY_SPAWN_COUNT} | modo: {spawn_mode}", 10, 30)
        draw_text(canvas, f"vphi_extra: {INITIAL_ANGULAR_VEL:.3f} | PhotonSphere {'ON' if show_photon_sphere else 'OFF'}", 10, 50)

        # Mostrar posição do mouse em coordenadas do mundo
        try:
            mx, my = canvas.winfo_pointerx() - canvas.winfo_rootx(), canvas.winfo_pointery() - canvas.winfo_rooty()
            world = (np.array([mx, my]) - CENTER) / SCALE
            r_mouse = float(math.hypot(world[0], world[1]))
            draw_text(canvas, f"Mouse world: x={world[0]:.2f}, y={world[1]:.2f}, r={r_mouse:.2f}", 10, 70)
        except Exception:
            pass

        if last_spawn_info is not None:
            r0, b_est = last_spawn_info
            draw_text(canvas, f"Último spawn: r0={r0:.2f}, b~{b_est:.2f}", 10, 90)

        draw_text(canvas, "Controles: Clique/Segure feixe | R limpa | SPACE pausa | Up/Down massa | Left/Right vphi | MouseWheel spawn | B modo | P esfera", 10, HEIGHT - 24)

        root.after(16, tick)  # ~60 FPS

    tick()
    root.mainloop()


if __name__ == "__main__":
    main()
