# menu.py — menu Pygame compatible ordinateur, tactile et Pygbag
import asyncio

import pygame

from config import FPS, MOBILE_WEB, VIRTUAL_H, VIRTUAL_W
from sprites import resource_path
from ui import render_text


MODE_SOLO_AI = "solo_ai"
MODE_TWO_PLAYERS = "two_players"
MODE_TRAINING = "solo_target"
MODE_TOUR = "tour"
MODE_DAILY = "daily"

DIFFICULTY_EASY = "easy"
DIFFICULTY_NORMAL = "normal"
DIFFICULTY_HARD = "hard"

MENU_START = "start"
MENU_QUIT = "quit"

MIN_WIN_SCORE = 1
MAX_WIN_SCORE = 9
BASE_CONTENT_W = 640
_MENU_PANEL_CACHE = {}

MODE_OPTIONS = (
    (MODE_SOLO_AI, "SOLO", "IA prudente, agressive ou démolisseuse ?"),
    (MODE_TWO_PLAYERS, "DUEL", "Deux joueurs sur le même écran"),
    (MODE_TRAINING, "ENTRAÎNEMENT", "Cible immobile et vent fixe"),
    (MODE_TOUR, "CHAMPIONNAT", "Cinq villes, un point par ville"),
    (MODE_DAILY, "DÉFI DU JOUR", "Touche la cible en un minimum de tirs"),
)

DIFFICULTY_OPTIONS = (
    (DIFFICULTY_EASY, "FACILE"),
    (DIFFICULTY_NORMAL, "NORMAL"),
    (DIFFICULTY_HARD, "DIFFICILE"),
)


def _clamp(value, low, high):
    return max(low, min(high, value))


def _play_sound(game, name="click"):
    sound = getattr(game, "sound", None)
    play = getattr(sound, "play", None)
    if callable(play):
        play(name)


def _toggle_sound(game):
    sound = getattr(game, "sound", None)
    toggle = getattr(sound, "toggle", None)
    if callable(toggle):
        toggle()


def _screen_to_virtual(game, position):
    """Convertit un clic écran vers la surface virtuelle du jeu."""
    converter = getattr(game, "screen_to_virtual", None)
    if callable(converter):
        converted = converter(position)
        return None if converted is None else tuple(converted)

    viewport = getattr(game, "viewport_rect", None)
    if viewport is not None:
        rect = pygame.Rect(viewport)
        if not rect.collidepoint(position):
            return None
        return (
            (position[0] - rect.x) * VIRTUAL_W / max(1, rect.width),
            (position[1] - rect.y) * VIRTUAL_H / max(1, rect.height),
        )

    screen_w, screen_h = game.screen.get_size()
    return (
        position[0] * VIRTUAL_W / max(1, screen_w),
        position[1] * VIRTUAL_H / max(1, screen_h),
    )


def _event_virtual_position(game, event):
    if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        return _screen_to_virtual(game, event.pos)
    if event.type in (pygame.FINGERDOWN, pygame.FINGERUP):
        screen_w, screen_h = game.screen.get_size()
        return _screen_to_virtual(game, (event.x * screen_w, event.y * screen_h))
    return None


def _draw_center(surface, font, text, rect, color):
    image = render_text(font, text, color)
    surface.blit(image, image.get_rect(center=rect.center))


def _draw_panel(surface, rect, color=(5, 18, 39, 225), border=(61, 96, 145)):
    key = (rect.size, tuple(color), tuple(border))
    layer = _MENU_PANEL_CACHE.get(key)
    if layer is None:
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, color, layer.get_rect(), border_radius=12)
        pygame.draw.rect(layer, border, layer.get_rect(), width=1, border_radius=12)
        if len(_MENU_PANEL_CACHE) >= 24:
            _MENU_PANEL_CACHE.clear()
        _MENU_PANEL_CACHE[key] = layer
    surface.blit(layer, rect)


def _draw_button(surface, font, rect, label, selected=False, hovered=False, disabled=False):
    if disabled:
        fill = (26, 42, 64)
        border = (50, 67, 88)
        text_color = (109, 124, 143)
    elif selected:
        fill = (45, 86, 133)
        border = (255, 205, 75)
        text_color = (255, 242, 199)
    elif hovered:
        fill = (31, 61, 99)
        border = (105, 154, 211)
        text_color = (255, 255, 255)
    else:
        fill = (20, 43, 74)
        border = (64, 99, 142)
        text_color = (220, 232, 245)

    pygame.draw.rect(surface, fill, rect, border_radius=9)
    pygame.draw.rect(surface, border, rect, width=2 if selected else 1, border_radius=9)
    _draw_center(surface, font, label, rect, text_color)


def draw_menu_background(game):
    """Dessine le fond partagé par l'intro et le menu."""
    surface = game.vsurf
    background = getattr(game, "_menu_background", None)
    if background is None:
        background = getattr(getattr(game, "spr", None), "menu_background", None)
        try:
            if background is None:
                background = pygame.image.load(
                    resource_path("assets/menu_background.png")
                ).convert()
            if background.get_height() != VIRTUAL_H:
                target_width = round(
                    background.get_width() * VIRTUAL_H / background.get_height()
                )
                background = pygame.transform.smoothscale(
                    background, (target_width, VIRTUAL_H)
                )
            if background.get_width() < VIRTUAL_W:
                expanded = pygame.Surface((VIRTUAL_W, VIRTUAL_H))
                offset = (VIRTUAL_W - background.get_width()) // 2
                expanded.blit(background, (offset, 0))
                # Prolonger seulement le ciel et les immeubles, sans cloner
                # les gorilles sur les téléphones larges.
                for side in (0, 1):
                    edge = background.get_width() - 24 if side else 0
                    strip = background.subsurface((edge, 0, 24, VIRTUAL_H))
                    tile = pygame.transform.flip(strip, True, False)
                    for j in range(0, offset, 24):
                        x = offset + background.get_width() + j if side else offset - j - 24
                        expanded.blit(strip if j % 48 else tile, (x, 0))
                background = expanded
        except (OSError, pygame.error):
            background = False
        game._menu_background = background

    if background:
        surface.blit(background, (0, 0))
        shade = getattr(game, "_menu_shade", None)
        if shade is None or shade.get_size() != (VIRTUAL_W, VIRTUAL_H):
            shade = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
            shade.fill((2, 11, 28, 46))
            game._menu_shade = shade
        surface.blit(shade, (0, 0))
        return

    top = (10, 29, 62)
    bottom = (24, 105, 151)
    for y in range(0, VIRTUAL_H, 4):
        amount = y / VIRTUAL_H
        color = tuple(int(top[i] + (bottom[i] - top[i]) * amount) for i in range(3))
        pygame.draw.rect(surface, color, (0, y, VIRTUAL_W, 4))

    for x, y in ((58, 39), (104, 67), (157, 31), (465, 47), (539, 28), (587, 72)):
        pygame.draw.circle(surface, (178, 221, 238), (x, y), 1)

    skyline = (
        (0, 344, 58, 56),
        (52, 330, 70, 70),
        (114, 350, 54, 50),
        (158, 320, 78, 80),
        (228, 342, 62, 58),
        (281, 325, 75, 75),
        (348, 348, 51, 52),
        (391, 314, 84, 86),
        (467, 338, 69, 62),
        (527, 322, 72, 78),
        (592, 347, 48, 53),
    )
    for rect in skyline:
        pygame.draw.rect(surface, (7, 20, 38), rect)


def _normalise_mode(value):
    aliases = {
        "solo": MODE_SOLO_AI,
        "ia": MODE_SOLO_AI,
        "two": MODE_TWO_PLAYERS,
        "2": MODE_TWO_PLAYERS,
        "training": MODE_TRAINING,
        "target": MODE_TRAINING,
        "entrainement": MODE_TRAINING,
    }
    value = aliases.get(str(value or "").lower(), value)
    valid = {item[0] for item in MODE_OPTIONS}
    return value if value in valid else MODE_SOLO_AI


def _normalise_difficulty(value):
    aliases = {
        "facile": DIFFICULTY_EASY,
        "moyen": DIFFICULTY_NORMAL,
        "normale": DIFFICULTY_NORMAL,
        "difficile": DIFFICULTY_HARD,
    }
    value = aliases.get(str(value or "").lower(), value)
    valid = {item[0] for item in DIFFICULTY_OPTIONS}
    return value if value in valid else DIFFICULTY_NORMAL


def get_menu_selection(game):
    """Renvoie ``(mode, difficulté, score)`` avec des valeurs sûres."""
    mode = _normalise_mode(getattr(game, "game_mode", MODE_SOLO_AI))
    difficulty = _normalise_difficulty(getattr(game, "ai_difficulty", DIFFICULTY_NORMAL))
    try:
        score = int(getattr(game, "win_score", 3))
    except (TypeError, ValueError):
        score = 3
    score = int(_clamp(score, MIN_WIN_SCORE, MAX_WIN_SCORE))
    return mode, difficulty, score


def apply_menu_selection(game, mode, difficulty, score, reset_match=True):
    """Applique le choix du menu au ``Game``.

    ``main.py`` peut appeler cette petite API sans connaître les détails du
    menu. Par défaut, une pression sur JOUER démarre une nouvelle partie.
    """
    mode = _normalise_mode(mode)
    difficulty = _normalise_difficulty(difficulty)
    try:
        score = int(score)
    except (TypeError, ValueError):
        score = 3
    score = int(_clamp(score, MIN_WIN_SCORE, MAX_WIN_SCORE))

    game.game_mode = mode
    game.ai_difficulty = difficulty
    game.win_score = score

    if len(getattr(game, "players", ())) >= 2:
        if mode in (MODE_SOLO_AI, MODE_TOUR):
            game.players[0].name = "Joueur"
            game.players[1].name = "IA"
        elif mode in (MODE_TRAINING, MODE_DAILY):
            game.players[0].name = "Joueur"
            game.players[1].name = "Cible"
        else:
            game.players[0].name = "Joueur 1"
            game.players[1].name = "Joueur 2"

        if reset_match:
            for player in game.players:
                player.score = 0
                player.state = "idle"

    if reset_match:
        game.current_player = 0
        game.other_player = 1
        game.ai_shots_taken = 0
        game.status_message = ""

    return mode, difficulty, score


def _menu_rects():
    offset = max(0, (VIRTUAL_W - BASE_CONTENT_W) // 2)
    mode_rects = [
        pygame.Rect(offset + 22 + index * 120, 97, 116, 44)
        for index in range(len(MODE_OPTIONS))
    ]
    difficulty_rects = [
        pygame.Rect(offset + 228 + index * 88, 188, 83, 35)
        for index in range(len(DIFFICULTY_OPTIONS))
    ]
    return {
        "modes": mode_rects,
        "difficulties": difficulty_rects,
        "score_minus": pygame.Rect(offset + 317, 233, 43, 36),
        "score_plus": pygame.Rect(offset + 408, 233, 43, 36),
        "sound": pygame.Rect(offset + 24, 17, 64, 34),
        "play": pygame.Rect(offset + 216, 304, 208, 51),
    }


def _draw_menu(game, mode, difficulty, score, pointer):
    draw_menu_background(game)
    surface = game.vsurf
    rects = _menu_rects()
    if not hasattr(game, "title_font"):
        game.title_font = pygame.font.Font(None, 68)
    cx = VIRTUAL_W // 2

    def center(text, y, color=(225, 238, 255), font=game.font_small):
        image = render_text(font, text, color)
        surface.blit(image, image.get_rect(center=(cx, y)))

    for y, color in [(55, (20, 12, 42)), (51, (161, 67, 25)), (47, (255, 215, 77))]:
        center("GORILLAS", y, color, game.title_font)
    for side in (-1, 1):
        for j in range(3):
            x = cx + side * (153 + 9 * j)
            pygame.draw.polygon(surface, (255, 199, 61),
                                [(x, 51), (x + 5, 42), (x + 9, 42), (x + 4, 51)])

    muted = getattr(getattr(game, "sound", None), "muted", False)
    _draw_button(surface, game.font_small, rects["sound"],
                 "MUET" if muted else "SON", selected=not muted)
    for rect, (option, label, description) in zip(rects["modes"], MODE_OPTIONS):
        _draw_button(surface, game.font_small, rect, label, selected=mode == option,
                     hovered=pointer is not None and rect.collidepoint(pointer))
        if mode == option:
            pygame.draw.rect(surface, (255, 206, 80),
                             (rect.centerx - 16, rect.bottom - 4, 32, 3))

    _draw_panel(surface, pygame.Rect(cx - 190, 149, 380, 133), (8, 19, 42, 238))
    center(next(item[2] for item in MODE_OPTIONS if item[0] == mode),
           168, (255, 224, 138), game.font)
    if mode == MODE_SOLO_AI:
        surface.blit(render_text(game.font_small, "NIVEAU"), (cx - 170, 200))
        for rect, (option, label) in zip(rects["difficulties"], DIFFICULTY_OPTIONS):
            _draw_button(surface, game.font_small, rect, label,
                         selected=difficulty == option,
                         hovered=pointer is not None and rect.collidepoint(pointer))
    elif mode == MODE_TOUR:
        labels = ("MER", "PARIS", "TOKYO", "N.Y.", "NÉO")
        pygame.draw.line(surface, (72, 97, 134), (cx - 132, 199), (cx + 132, 199), 2)
        for i, label in enumerate(labels):
            x = cx + (i - 2) * 66
            tint = (255, 215 - i * 27, 85)
            pygame.draw.circle(surface, tint, (x, 199), 6)
            name = render_text(game.font_small, label, tint)
            surface.blit(name, name.get_rect(center=(x, 218)))
        center("Difficulté croissante  •  3 victoires pour gagner", 254)
    elif mode == MODE_DAILY:
        center("Une ville et un vent communs à tous", 206)
        center("Nouveau défi à minuit UTC", 246, (111, 217, 250))
    elif mode == MODE_TWO_PLAYERS:
        center("Même vent pour les deux joueurs à chaque tour", 205)
    else:
        center("Ajuste l’angle et la puissance après chaque essai", 205)

    if mode not in (MODE_TOUR, MODE_DAILY):
        surface.blit(render_text(game.font_small, "POINTS POUR GAGNER"), (cx - 170, 245))
        for key, label in (("score_minus", "−"), ("score_plus", "+")):
            rect = rects[key]
            _draw_button(surface, game.font, rect, label,
                         hovered=pointer is not None and rect.collidepoint(pointer))
        score_image = render_text(game.font_big, score, (255, 216, 86))
        surface.blit(score_image, score_image.get_rect(center=(cx + 64, 252)))

    play = rects["play"]
    hovered = pointer is not None and play.collidepoint(pointer)
    shadow = play.move(0, 4)
    pygame.draw.rect(surface, (116, 70, 3), shadow, border_radius=13)
    pygame.draw.rect(
        surface,
        (255, 222, 98) if hovered else (255, 194, 48),
        play,
        border_radius=13,
    )
    pygame.draw.rect(surface, (255, 238, 166), play, width=2, border_radius=13)
    _draw_center(surface, game.font_big, "JOUER", play, (17, 32, 52))

    hint = "Une spéciale par joueur   •   Explosive ou rebond"
    if not MOBILE_WEB:
        hint = "1 à 5   Mode      •      Entrée   Jouer      •      V   Banane spéciale"
    hint_image = render_text(game.font_small, hint, (212, 231, 254))
    bar = hint_image.get_rect(center=(cx, 379)).inflate(24, 10)
    _draw_panel(surface, bar, (6, 14, 33, 224), (38, 53, 86))
    surface.blit(hint_image, hint_image.get_rect(center=bar.center))


async def run_menu(game):
    """Affiche le menu principal.

    Retourne ``MENU_START`` après JOUER et ``MENU_QUIT`` après Échap/fermeture.
    Le mode, la difficulté et le score sont déjà appliqués au jeu au retour.
    """
    first_open = not hasattr(game, "ai_difficulty")
    mode, difficulty, score = get_menu_selection(game)
    if first_open and mode == MODE_TWO_PLAYERS:
        mode = MODE_SOLO_AI

    pointer = None
    while True:
        mouse_position = pygame.mouse.get_pos()
        pointer = _screen_to_virtual(game, mouse_position)

        for event in pygame.event.get():
            # SDL emet souvent FINGERUP puis un MOUSEBUTTONUP synthetique.
            # Le gerer deux fois double le score et annule le bouton muet.
            if (
                event.type == pygame.MOUSEBUTTONUP
                and getattr(event, "touch", False)
            ):
                continue
            if event.type == pygame.QUIT:
                game.quit_requested = True
                return MENU_QUIT
            if game.is_resize_event(event):
                game.resize_display(event)
                continue
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    game.quit_requested = True
                    return MENU_QUIT
                if event.key in (pygame.K_F11, pygame.K_f):
                    game.toggle_fullscreen()
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    _play_sound(game)
                    apply_menu_selection(game, mode, difficulty, score)
                    return MENU_START
                elif event.key in (pygame.K_1, pygame.K_KP1):
                    mode = MODE_SOLO_AI
                    _play_sound(game)
                elif event.key in (pygame.K_2, pygame.K_KP2):
                    mode = MODE_TWO_PLAYERS
                    _play_sound(game)
                elif event.key in (pygame.K_3, pygame.K_KP3):
                    mode = MODE_TRAINING
                    _play_sound(game)
                elif event.key in (pygame.K_4, pygame.K_KP4):
                    mode = MODE_TOUR
                    _play_sound(game)
                elif event.key in (pygame.K_5, pygame.K_KP5):
                    mode = MODE_DAILY
                    _play_sound(game)
                elif mode not in (MODE_TOUR, MODE_DAILY) and event.key in (pygame.K_MINUS, pygame.K_KP_MINUS, pygame.K_LEFT):
                    score = max(MIN_WIN_SCORE, score - 1)
                    _play_sound(game)
                elif mode not in (MODE_TOUR, MODE_DAILY) and event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS, pygame.K_RIGHT):
                    score = min(MAX_WIN_SCORE, score + 1)
                    _play_sound(game)
                elif event.key == pygame.K_d and mode == MODE_SOLO_AI:
                    values = [item[0] for item in DIFFICULTY_OPTIONS]
                    difficulty = values[(values.index(difficulty) + 1) % len(values)]
                    _play_sound(game)
                elif event.key == pygame.K_m:
                    _toggle_sound(game)

            if event.type in (pygame.MOUSEBUTTONUP, pygame.FINGERUP):
                position = _event_virtual_position(game, event)
                if position is None:
                    continue
                rects = _menu_rects()
                for index, rect in enumerate(rects["modes"]):
                    if rect.collidepoint(position):
                        mode = MODE_OPTIONS[index][0]
                        _play_sound(game)
                        break
                else:
                    if mode not in (MODE_TOUR, MODE_DAILY) and rects["score_minus"].collidepoint(position):
                        score = max(MIN_WIN_SCORE, score - 1)
                        _play_sound(game)
                    elif mode not in (MODE_TOUR, MODE_DAILY) and rects["score_plus"].collidepoint(position):
                        score = min(MAX_WIN_SCORE, score + 1)
                        _play_sound(game)
                    elif rects["sound"].collidepoint(position):
                        _toggle_sound(game)
                    elif rects["play"].collidepoint(position):
                        _play_sound(game)
                        apply_menu_selection(game, mode, difficulty, score)
                        return MENU_START
                    elif mode == MODE_SOLO_AI:
                        for index, rect in enumerate(rects["difficulties"]):
                            if rect.collidepoint(position):
                                difficulty = DIFFICULTY_OPTIONS[index][0]
                                _play_sound(game)
                                break

        _draw_menu(game, mode, difficulty, score, pointer)
        game.blit_scaled()
        pygame.display.flip()
        game.clock.tick(FPS)
        await asyncio.sleep(0)
