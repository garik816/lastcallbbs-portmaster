#!/usr/bin/env python3
import argparse
import ctypes as c
import sys

SDL = 'libSDL2-2.0.so.0'
REQUIRED = {
    SDL: ('SDL_Init', 'SDL_GL_CreateContext', 'SDL_GL_GetProcAddress'),
    'libSDL2_image-2.0.so.0': ('IMG_Init', 'IMG_Load'),
    'libvorbisfile.so.3': ('ov_fopen', 'ov_read', 'ov_clear'),
}
OPTIONAL = ('libSDL2_mixer-2.0.so.0', 'libEGL.so.1', 'libGLESv2.so.2', 'libGL.so.1',
            'libGLX.so.0', 'libgbm.so.1', 'libdrm.so.2')


def dependencies():
    ok = True
    for soname in (*REQUIRED, *OPTIONAL):
        try:
            library = c.CDLL(soname)
            for symbol in REQUIRED.get(soname, ()):
                getattr(library, symbol)
            print(f'  {soname}: завантажено')
        except (OSError, AttributeError) as error:
            print(f'  {soname}: {error}')
            ok &= soname not in REQUIRED
    print('Завантажені графічні бібліотеки:')
    try:
        with open('/proc/self/maps', encoding='utf-8') as maps:
            paths = {line.split()[-1] for line in maps
                     if any(name in line for name in ('libEGL', 'libGLES', 'libMali', 'libmali', 'libGLX', 'dri.so'))}
        print('\n'.join('  ' + path for path in sorted(paths)))
    except OSError as error:
        print(error)
    return ok


def signature(library, name, result, *arguments):
    func = getattr(library, name)
    func.restype, func.argtypes = result, arguments
    return func


def graphics(profile):
    sdl = c.CDLL(SDL)
    error = signature(sdl, 'SDL_GetError', c.c_char_p)
    window = signature(sdl, 'SDL_CreateWindow', c.c_void_p,
                       c.c_char_p, c.c_int, c.c_int, c.c_int, c.c_int, c.c_uint32)
    context = signature(sdl, 'SDL_GL_CreateContext', c.c_void_p, c.c_void_p)
    getproc = signature(sdl, 'SDL_GL_GetProcAddress', c.c_void_p, c.c_char_p)
    driver = signature(sdl, 'SDL_GetCurrentVideoDriver', c.c_char_p)
    name = signature(sdl, 'SDL_GetVideoDriver', c.c_char_p, c.c_int)
    print('Відеодрайвери SDL2:', ', '.join(name(i).decode() for i in range(sdl.SDL_GetNumVideoDrivers())))
    if sdl.SDL_Init(0x20):
        raise RuntimeError(error().decode())
    try:
        print('Активний відеодрайвер SDL2:', driver().decode(), flush=True)
        for attribute, value in ((17, 3), (18, 0 if profile == 'es' else 3), (21, 4 if profile == 'es' else 1)):
            if sdl.SDL_GL_SetAttribute(attribute, value):
                raise RuntimeError(error().decode())
        handle = window(b'Last Call BBS GL probe', 0, 0, 64, 64, 0x0A)
        if not handle:
            raise RuntimeError(error().decode())
        ctx = context(handle)
        if not ctx:
            raise RuntimeError(error().decode())
        try:
            proc = getproc(b'glGetString')
            if not proc:
                raise RuntimeError('SDL не повернула адресу glGetString')
            getstring = c.CFUNCTYPE(c.c_char_p, c.c_uint)(proc)
            for label, token in (('GL_VENDOR', 0x1F00), ('GL_RENDERER', 0x1F01),
                                 ('GL_VERSION', 0x1F02), ('GLSL', 0x8B8C)):
                print(f'{label} = {(getstring(token) or b"?").decode()}')
            width, height = c.c_int(), c.c_int()
            signature(sdl, 'SDL_GL_GetDrawableSize', None, c.c_void_p, c.POINTER(c.c_int),
                      c.POINTER(c.c_int))(handle, c.byref(width), c.byref(height))
            print(f'Поверхня SDL {width.value}×{height.value}')
        finally:
            signature(sdl, 'SDL_GL_DeleteContext', None, c.c_void_p)(ctx)
            signature(sdl, 'SDL_DestroyWindow', None, c.c_void_p)(handle)
    finally:
        sdl.SDL_Quit()


def main():
    parser = argparse.ArgumentParser(description='Перевірка залежностей і графіки Last Call BBS')
    parser.add_argument('--graphics', action='store_true', help='створити прихований контекст SDL2')
    parser.add_argument('--profile', choices=('desktop', 'es'), default='desktop')
    args = parser.parse_args()
    if not dependencies():
        return 1
    if args.graphics:
        try:
            graphics(args.profile)
        except (OSError, RuntimeError) as error:
            print(f'Помилка створення контексту {args.profile}: {error}', file=sys.stderr)
            return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
