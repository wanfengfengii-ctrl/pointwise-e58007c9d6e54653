from dataclasses import dataclass


def require_color_name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('a color name must be a nonblank string')
    value.encode('utf-8')
    return value


@dataclass(frozen=True)
class Palette:
    background: str
    colors: tuple[str, ...]

    def require_color(self, value):
        color = require_color_name(value)
        if color not in self.colors:
            raise ValueError(f'color {color!r} is not in the canvas palette')
        return color


def validate_palette(background, colors):
    if not isinstance(colors, (list, tuple)) or not colors:
        raise ValueError('palette must contain at least one color')
    names = tuple(require_color_name(color) for color in colors)
    if len(set(names)) != len(names):
        raise ValueError('palette color names must be distinct')
    palette = Palette(require_color_name(background), names)
    palette.require_color(background)
    return palette
