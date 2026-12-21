"""Détails dessinés une seule fois sur les façades et petites poses des joueurs."""
import pygame


def facade(mask, rect, style, index, shade, light, ink):
    x, y, w, h = rect
    left, right = x + 3, rect.right - 4
    if style == "paris":
        # Corniche et balcons en fer forgé.
        for top in range(y + 17, y + h - 4, 36):
            pygame.draw.line(mask, light, (left, top), (right, top), 2)
            pygame.draw.line(mask, ink, (left, top - 4), (right, top - 4))
            for col in range(left, right, 4):
                pygame.draw.line(mask, ink, (col, top - 3), (col, top - 1))
        pygame.draw.rect(mask, light, (left, y + 4, w - 6, 2))
        if w >= 34:
            for col in (x + 8, x + 21):
                if not mask.get_at((col, y - 4)).a:
                    continue
                pygame.draw.rect(mask, ink, (col, y - 9, 6, 9))
                pygame.draw.rect(mask, light, (col + 1, y - 7, 4, 5))
    elif style == "new_york" and index % 3 != 1:
        # Échelle en zigzag et paliers terminés par une rambarde.
        col = right - 13 if index % 2 else left
        for floor, top in enumerate(range(y + 18, y + h - 24, 24)):
            pygame.draw.rect(mask, ink, (col, top, 14, 2))
            pygame.draw.rect(mask, shade, (col, top - 4, 14, 5), 1)
            for i in range(10):
                dx = i if floor % 2 else 9 - i
                pygame.draw.rect(mask, ink, (col + dx, top + i * 2 + 2, 5, 2))
            pygame.draw.line(mask, ink, (col + (9 if floor % 2 else 0), top - 2),
                             (col + (0 if floor % 2 else 9), top + 21))
    elif style == "seaside":
        # Stores rayés et loggias claires.
        cloth = ((232, 122, 85), (54, 177, 174), (230, 169, 80))[index % 3]
        cloth = tuple((a + b) // 2 for a, b in zip(cloth, light))
        for top in range(y + 7, y + h - 13, 36):
            for col in range(left, right - 2, 4):
                color = cloth if (col - left) % 8 else light
                pygame.draw.rect(mask, color, (col, top, 4, 4))
            pygame.draw.rect(mask, shade, (left, top + 11, w - 6, 2))
            pygame.draw.rect(mask, light, (left, top + 9, w - 6, 2))
    elif style == "future":
        for top in range(y + 20, y + h - 2, 24):
            pygame.draw.line(mask, shade, (left, top), (right, top), 2)
            pygame.draw.line(mask, (99, 226, 243), (left, top), (left + w // 3, top))
    elif style == "tokyo" and index % 3 != 0:
        sign = pygame.Rect(left + 1, y + 19, 11, 37)
        neon = (250, 81, 147) if index % 2 else (86, 225, 238)
        pygame.draw.rect(mask, ink, sign)
        pygame.draw.rect(mask, neon, sign, 1)
        # Enseigne verticale バナナ.
        for i in range(3):
            px, py = sign.left + 2, sign.top + 4 + 11 * i
            if i == 0:
                pygame.draw.line(mask, neon, (px + 2, py + 1), (px, py + 6))
                pygame.draw.line(mask, neon, (px + 4, py + 1), (px + 6, py + 6))
                pygame.draw.line(mask, neon, (px + 5, py - 1), (px + 6, py - 1))
            else:
                pygame.draw.line(mask, neon, (px, py + 2), (px + 6, py + 2))
                pygame.draw.lines(mask, neon, False, [(px + 4, py), (px + 4, py + 4), (px + 2, py + 6)])
        return sign
    return None


def draw_cracks(mask, rect, impact, radius):
    """Ne recolore que la matière existante, sans reboucher le cratère."""
    x = min(rect.right - 6, max(rect.left + 6, int(impact[0])))
    y = int(impact[1]) + radius - 1
    for side in (-1, 1):
        cx = x
        for i in range(39):
            cx += side if i % 10 < 6 else -side
            cy = y + i
            if not rect.collidepoint(cx, cy):
                break
            for dx, color in ((1, (177, 135, 106)), (0, (25, 16, 33))):
                if rect.left < cx + dx < rect.right and mask.get_at((cx + dx, cy)).a:
                    mask.set_at((cx + dx, cy), color)


def gesture(surface, rect, kind, t, team):
    """Petits gestes, pieds toujours sur le toit."""
    x, y = rect.centerx, rect.top
    ink, fur, skin = (45, 20, 23), (111, 50, 16), (247, 158, 53)
    tint = (72, 179, 252) if not team else (255, 130, 59)
    if kind == "umbrella":
        pole = x - 19 if team == 0 else x + 19
        pygame.draw.line(surface, ink, (pole, y + 46), (pole, y - 10), 3)
        pygame.draw.line(surface, (217, 225, 239), (pole, y + 44), (pole, y - 9))
        top = y - 8
        pygame.draw.polygon(surface, ink, [(x - 34, top + 8), (x - 26, top - 4),
                            (x, top - 13), (x + 26, top - 4), (x + 34, top + 8)])
        for i in range(4):
            left = x - 32 + 16 * i
            pygame.draw.polygon(surface, tint if i % 2 == team else (235, 239, 213),
                                [(x, top - 11), (left, top + 6), (left + 8, top + 3),
                                 (left + 16, top + 6)])
        pygame.draw.circle(surface, ink, (x, top - 13), 2)
        return
    if kind == "taunt":
        mid = x + (4 if team == 0 else -4)
        pygame.draw.ellipse(surface, ink, (mid - 7, y + 21, 14, 6))
        pygame.draw.rect(surface, (255, 114, 118), (mid - 3, y + 24, 7, 6), border_radius=3)
        return
    if kind == "scared":
        gap, level = 5, y + 17
        x += 4 if not team else -4
    elif kind == "clap":
        gap, level = (4 if int(t * 9) % 2 else 13), y + 32
    elif kind == "watch":
        gap, level = 3, y + 36
    elif kind == "cling":
        gap, level = 15, y + 7
        pygame.draw.rect(surface, (37, 32, 54), (x - 24, y + 4, 48, 5))
        pygame.draw.line(surface, (164, 140, 124), (x - 23, y + 5), (x + 23, y + 5))
    else:
        return
    for side in (1, -1):
        wrist = (x + side * gap, level + (4 if kind == "watch" and side == 1 else 0))
        shoulder = (rect.centerx + side * 14, y + 30)
        elbow = (rect.centerx + side * 19, y + (26 if kind in ("scared", "cling") else 43))
        for color, radius in [(ink, 6), (fur, 5)]:
            pygame.draw.lines(surface, color, False, [shoulder, elbow, wrist], 2 * radius)
            pygame.draw.circle(surface, color, elbow, radius)
        pygame.draw.circle(surface, fur, shoulder, 5)
        pygame.draw.line(surface, (158, 73, 22), (elbow[0], elbow[1] - 3),
                         (wrist[0], wrist[1] - 3), 2)
        pygame.draw.circle(surface, ink, wrist, 6)
        pygame.draw.circle(surface, skin, wrist, 5)
        for k in (-2, 1):
            pygame.draw.line(surface, fur, (wrist[0] + k, wrist[1] + 1), (wrist[0] + k, wrist[1] + 4))
    if kind == "watch":
        dial = (x - 9, level + 2)
        pygame.draw.circle(surface, ink, dial, 7)
        pygame.draw.circle(surface, (250, 244, 215), dial, 5)
        pygame.draw.lines(surface, ink, False, [(x - 9, level - 2), dial, (x - 6, level + 2)], 2)
    elif kind == "clap" and gap == 4:
        for side in (-1, 1):
            pygame.draw.line(surface, (255, 217, 86), (x + side * 10, level - 5),
                             (x + side * 14, level - 10), 2)
