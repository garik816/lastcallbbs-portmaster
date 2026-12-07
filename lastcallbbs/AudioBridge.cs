using System;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

public static class PortMasterAudio
{
    private const string Sdl = "libSDL2-2.0.so.0";
    private static readonly object MixerLock = new object();
    private static Action<IntPtr, IntPtr, int> mix;
    private static volatile bool running;
    private static Thread worker;
    private static uint audioDevice;

    [DllImport(Sdl)]
    private static extern void SDL_PauseAudioDevice(uint device, int pause);

    [DllImport(Sdl)]
    private static extern uint SDL_GetQueuedAudioSize(uint device);

    [DllImport(Sdl)]
    private static extern int SDL_QueueAudio(uint device, IntPtr buffer, uint bytes);

    [DllImport(Sdl)]
    private static extern IntPtr SDL_GetCurrentAudioDriver();

    [DllImport(Sdl)]
    private static extern IntPtr SDL_GetError();

    [DllImport(Sdl)]
    private static extern void SDL_CloseAudioDevice(uint device);

    [DllImport(Sdl)]
    private static extern void SDL_Quit();

    [DllImport("libc.so.6", EntryPoint = "_exit")]
    private static extern void ExitProcess(int status);

    public static void Configure(Delegate callback)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        mix = (Action<IntPtr, IntPtr, int>)Delegate.CreateDelegate(typeof(Action<IntPtr, IntPtr, int>), callback.Method);
    }

    public static void Pause(uint device, int pause, uint bytes)
    {
        if (device == 0 || bytes == 0 || bytes > 1024 * 1024)
            throw new InvalidOperationException("SDL_OpenAudioDevice: " + Marshal.PtrToStringAnsi(SDL_GetError()));
        Console.WriteLine("Аудіодрайвер SDL2 {0}, черга PCM ({1} байтів на буфер)",
            Marshal.PtrToStringAnsi(SDL_GetCurrentAudioDriver()), bytes);
        SDL_PauseAudioDevice(device, pause);
        if (pause != 0 || worker != null)
            return;
        audioDevice = device;
        running = true;
        worker = new Thread(() => Queue(device, bytes)) { IsBackground = true, Name = "PortMaster PCM" };
        worker.Start();
    }

    public static void SDL_LockAudioDevice(uint device) { Monitor.Enter(MixerLock); }

    public static void SDL_UnlockAudioDevice(uint device) { Monitor.Exit(MixerLock); }

    public static void Stop()
    {
        running = false;
        if (worker == null)
            return;
        worker.Join();
        worker = null;
        SDL_CloseAudioDevice(audioDevice);
        audioDevice = 0;
        Console.WriteLine("Чергу PCM завершено.");
        SDL_Quit();
        Console.WriteLine("Підсистеми SDL2 завершено.");
    }

    public static void Exit(int status)
    {
        Stop();
        Console.Out.Flush();
        Console.Error.Flush();
        // Гра вже зберегла профіль. Mono 6.12 на RK3566 падає під час примусової зупинки інших потоків у Environment.Exit.
        ExitProcess(status);
    }

    private static void Queue(uint device, uint bytes)
    {
        IntPtr buffer = Marshal.AllocHGlobal((int)bytes);
        var silence = new byte[bytes];
        try
        {
            while (running)
            {
                if (SDL_GetQueuedAudioSize(device) < bytes * 2)
                {
                    Marshal.Copy(silence, 0, buffer, silence.Length);
                    lock (MixerLock) mix(IntPtr.Zero, buffer, silence.Length);
                    if (SDL_QueueAudio(device, buffer, bytes) != 0)
                        throw new InvalidOperationException(Marshal.PtrToStringAnsi(SDL_GetError()));
                }
                else
                    Thread.Sleep(3);
            }
        }
        catch (Exception error) { Console.Error.WriteLine("Помилка черги PCM: " + error); }
        finally { Marshal.FreeHGlobal(buffer); }
    }
}
