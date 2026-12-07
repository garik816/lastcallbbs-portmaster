using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

public static class PortMasterGraphics
{
    private const string Sdl = "libSDL2-2.0.so.0";
    private const string Gles = "libGLESv2.so.2";
    private static readonly string CapturePath = Environment.GetEnvironmentVariable("LCBBS_CAPTURE");
    private static readonly int CaptureFrame = FrameNumber("LCBBS_CAPTURE_FRAME", 240);
    private static readonly int QuitFrame = FrameNumber("LCBBS_QUIT_AFTER_FRAME", 0);
    private static int frames;

    [DllImport(Sdl, EntryPoint = "SDL_GL_CreateContext")]
    private static extern IntPtr CreateContext(IntPtr window);

    [DllImport(Sdl, EntryPoint = "SDL_GL_SwapWindow")]
    private static extern void SwapWindow(IntPtr window);

    [DllImport(Sdl)]
    private static extern IntPtr SDL_GetError();

    [DllImport(Sdl)]
    private static extern IntPtr SDL_GetCurrentVideoDriver();

    [DllImport(Sdl, EntryPoint = "SDL_GL_GetProcAddress")]
    private static extern IntPtr GetProcAddress(string name);

    [DllImport(Sdl)]
    private static extern void SDL_GL_GetDrawableSize(IntPtr window, out int width, out int height);

    [DllImport(Sdl)]
    private static extern int SDL_PushEvent(byte[] input);

    [DllImport(Gles)]
    private static extern void glClearDepthf(float depth);

    [DllImport(Gles)]
    private static extern void glDepthRangef(float near, float far);

    [DllImport(Gles)]
    private static extern void glDrawBuffers(int count, ref uint buffer);

    [DllImport(Gles)]
    private static extern void glGetIntegerv(uint name, out int value);

    [DllImport(Gles)]
    private static extern void glGetTexLevelParameteriv(uint target, int level, uint name, out int value);

    [DllImport(Gles)]
    private static extern void glGenFramebuffers(int count, out uint framebuffer);

    [DllImport(Gles)]
    private static extern void glBindFramebuffer(uint target, uint framebuffer);

    [DllImport(Gles)]
    private static extern void glFramebufferTexture2D(uint target, uint attachment, uint textureTarget, uint texture, int level);

    [DllImport(Gles)]
    private static extern uint glCheckFramebufferStatus(uint target);

    [DllImport(Gles)]
    private static extern void glDeleteFramebuffers(int count, ref uint framebuffer);

    [DllImport(Gles)]
    private static extern void glReadPixels(int x, int y, int width, int height, uint format, uint type, IntPtr pixels);

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate IntPtr GlString(uint token);

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate void ReadPixels(int x, int y, int width, int height, uint format, uint type, byte[] pixels);

    public static IntPtr SDL_GL_CreateContext(IntPtr window)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        var context = CreateContext(window);
        Console.WriteLine("Відеодрайвер SDL2 " + Marshal.PtrToStringAnsi(SDL_GetCurrentVideoDriver()));
        if (context == IntPtr.Zero)
            throw new InvalidOperationException("SDL_GL_CreateContext: " + Marshal.PtrToStringAnsi(SDL_GetError()));

        var get = (GlString)Marshal.GetDelegateForFunctionPointer(SDL_GL_GetProcAddress("glGetString"), typeof(GlString));
        Console.WriteLine("GL_VENDOR " + Marshal.PtrToStringAnsi(get(0x1F00)));
        Console.WriteLine("GL_RENDERER " + Marshal.PtrToStringAnsi(get(0x1F01)));
        Console.WriteLine("GL_VERSION " + Marshal.PtrToStringAnsi(get(0x1F02)));
        Console.WriteLine("GLSL " + Marshal.PtrToStringAnsi(get(0x8B8C)));
        int width, height;
        SDL_GL_GetDrawableSize(window, out width, out height);
        Console.WriteLine("Поверхня SDL {0}×{1}", width, height);
        return context;
    }

    public static IntPtr SDL_GL_GetProcAddress(string name)
    {
        IntPtr result = GetProcAddress(name);
        if (Environment.GetEnvironmentVariable("LCBBS_GL_TRACE") == "1")
            Console.Error.WriteLine("GL {0} {1:X}", name, result.ToInt64());
        return result;
    }

    public static T GetFallback<T>(string name)
    {
        // Настільні виклики мають іншу сигнатуру, тому заміна адреси функції не підходить.
        switch (name)
        {
            case "glClearDepth": return Adapt<T>((Action<double>)(depth => glClearDepthf((float)depth)));
            case "glDepthRange": return Adapt<T>((Action<double, double>)((near, far) => glDepthRangef((float)near, (float)far)));
            case "glDrawBuffer": return Adapt<T>((Action<uint>)(buffer => glDrawBuffers(1, ref buffer)));
            case "glGetTexImage": return Adapt<T>((Action<uint, int, uint, uint, IntPtr>)ReadTexture);
            default: return default(T);
        }
    }

    private static T Adapt<T>(Delegate replacement)
    {
        return (T)(object)Delegate.CreateDelegate(typeof(T), replacement.Method);
    }

    private static void ReadTexture(uint target, int level, uint format, uint type, IntPtr pixels)
    {
        const uint texture2D = 0x0DE1, rgba = 0x1908, unsignedByte = 0x1401;
        const uint readFramebuffer = 0x8CA8, colorAttachment = 0x8CE0, complete = 0x8CD5;
        if (target != texture2D || format != rgba || type != unsignedByte || pixels == IntPtr.Zero)
            throw new NotSupportedException("GLES glGetTexImage: очікується 2D-текстура RGBA8.");

        int texture, previousFramebuffer, width, height;
        glGetIntegerv(0x8069, out texture); // GL_TEXTURE_BINDING_2D
        glGetIntegerv(0x8CAA, out previousFramebuffer); // GL_READ_FRAMEBUFFER_BINDING
        glGetTexLevelParameteriv(target, level, 0x1000, out width); // GL_TEXTURE_WIDTH
        glGetTexLevelParameteriv(target, level, 0x1001, out height); // GL_TEXTURE_HEIGHT
        uint framebuffer;
        glGenFramebuffers(1, out framebuffer);
        try
        {
            glBindFramebuffer(readFramebuffer, framebuffer);
            glFramebufferTexture2D(readFramebuffer, colorAttachment, target, (uint)texture, level);
            uint status = glCheckFramebufferStatus(readFramebuffer);
            if (status != complete || width <= 0 || height <= 0)
                throw new InvalidOperationException(String.Format("GLES читання текстури {0}×{1}, FBO 0x{2:X}.", width, height, status));
            glReadPixels(0, 0, width, height, format, type, pixels);
        }
        finally
        {
            glBindFramebuffer(readFramebuffer, (uint)previousFramebuffer);
            glDeleteFramebuffers(1, ref framebuffer);
        }
    }

    public static void SDL_GL_SwapWindow(IntPtr window)
    {
        if (!String.IsNullOrEmpty(CapturePath) || QuitFrame > 0)
            frames++;
        if (!String.IsNullOrEmpty(CapturePath) && frames == CaptureFrame)
        {
            try
            {
                int width, height;
                SDL_GL_GetDrawableSize(window, out width, out height);
                var read = (ReadPixels)Marshal.GetDelegateForFunctionPointer(SDL_GL_GetProcAddress("glReadPixels"), typeof(ReadPixels));
                var pixels = new byte[width * height * 4];
                read(0, 0, width, height, 0x1908, 0x1401, pixels);
                using (var output = File.Create(CapturePath))
                {
                    byte[] header = Encoding.ASCII.GetBytes(String.Format("P6\n{0} {1}\n255\n", width, height));
                    output.Write(header, 0, header.Length);
                    var row = new byte[width * 3];
                    for (int y = height - 1; y >= 0; y--)
                    {
                        for (int x = 0; x < width; x++)
                            Buffer.BlockCopy(pixels, (y * width + x) * 4, row, x * 3, 3);
                        output.Write(row, 0, row.Length);
                    }
                }
                Console.WriteLine("Записано кадр {0} до {1}", frames, CapturePath);
            }
            catch (Exception error) { Console.Error.WriteLine("Помилка запису кадру: " + error.Message); }
        }
        SwapWindow(window);
        if (QuitFrame > 0 && frames == QuitFrame)
        {
            // SDL_Event має розмір 56 байтів на aarch64. SDL_QUIT дорівнює 0x100.
            var input = new byte[56];
            Buffer.BlockCopy(BitConverter.GetBytes(0x100u), 0, input, 0, sizeof(uint));
            Console.WriteLine("Подія завершення SDL на кадрі {0}: {1}", frames, SDL_PushEvent(input));
        }
    }

    private static int FrameNumber(string variable, int fallback)
    {
        int frame;
        return Int32.TryParse(Environment.GetEnvironmentVariable(variable), out frame) && frame > 0 ? frame : fallback;
    }
}
