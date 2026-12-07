using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

internal static class RendererPatch
{
    private static string CalledMethod(Instruction instruction)
    {
        return instruction.OpCode == OpCodes.Call && instruction.Operand is MethodReference
            ? ((MethodReference)instruction.Operand).Name : "";
    }

    private static bool IsAttribute(Instruction call, sbyte attribute, OpCode value)
    {
        return CalledMethod(call) == "SDL_GL_SetAttribute" && call.Previous != null &&
            call.Previous.OpCode == value && call.Previous.Previous != null &&
            call.Previous.Previous.OpCode == OpCodes.Ldc_I4_S &&
            (sbyte)call.Previous.Previous.Operand == attribute;
    }

    public static int Main(string[] args)
    {
        try
        {
            using (var game = ModuleDefinition.ReadModule(args[0]))
            using (var bridge = ModuleDefinition.ReadModule(args[1]))
            {
                var methods = game.GetTypes().SelectMany(type => type.Methods).Where(method => method.HasBody).ToArray();
                var instructions = methods.SelectMany(method => method.Body.Instructions).ToArray();
                var profile = instructions.Single(call => IsAttribute(call, 21, OpCodes.Ldc_I4_1));
                var minor = instructions.Single(call => IsAttribute(call, 18, OpCodes.Ldc_I4_3));
                if (args[3] == "gles")
                {
                    // SDL_GL_CONTEXT_PROFILE_ES та OpenGL ES 3.2.
                    profile.Previous.OpCode = OpCodes.Ldc_I4_4;
                    minor.Previous.OpCode = OpCodes.Ldc_I4_2;
                }

                var hooks = bridge.GetType("PortMasterGraphics");
                if (args[3] == "gles") PatchDesktopFunctions(game, hooks, methods);
                foreach (var name in new[] { "SDL_GL_CreateContext", "SDL_GL_SwapWindow", "SDL_GL_GetProcAddress" })
                {
                    var original = instructions.Single(call => CalledMethod(call) == name);
                    var replacement = hooks.Methods.Single(method => method.Name == name);
                    original.Operand = game.ImportReference(replacement);
                }
                PatchAudio(game, bridge, methods);
                game.Write(args[2]);
            }
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine("Помилка адаптації графіки цієї збірки: " + error);
            return 1;
        }
    }

    private static void PatchDesktopFunctions(ModuleDefinition game, TypeDefinition hooks, MethodDefinition[] methods)
    {
        var resolver = methods.Single(method => method.HasGenericParameters &&
            method.Body.Instructions.Any(i => CalledMethod(i) == "SDL_GL_GetProcAddress"));
        var type = resolver.GenericParameters.Single();
        var fallback = new GenericInstanceMethod(game.ImportReference(hooks.Methods.Single(m => m.Name == "GetFallback")));
        fallback.GenericArguments.Add(type);
        var value = new VariableDefinition(type);
        resolver.Body.Variables.Add(value);
        var il = resolver.Body.GetILProcessor();
        var start = resolver.Body.Instructions[0];
        il.InsertBefore(start, il.Create(OpCodes.Ldarg, resolver.Parameters.Single()));
        il.InsertBefore(start, il.Create(OpCodes.Call, fallback));
        il.InsertBefore(start, il.Create(OpCodes.Stloc, value));
        il.InsertBefore(start, il.Create(OpCodes.Ldloc, value));
        il.InsertBefore(start, il.Create(OpCodes.Box, type));
        il.InsertBefore(start, il.Create(OpCodes.Brfalse, start));
        il.InsertBefore(start, il.Create(OpCodes.Ldloc, value));
        il.InsertBefore(start, il.Create(OpCodes.Ret));
    }

    private static void PatchAudio(ModuleDefinition game, ModuleDefinition bridge, MethodDefinition[] methods)
    {
        var method = methods.Single(item => item.Body.Instructions.Any(i => CalledMethod(i) == "SDL_OpenAudioDevice") &&
            item.Body.Instructions.Any(i => CalledMethod(i) == "SDL_PauseAudioDevice"));
        var open = method.Body.Instructions.Single(i => CalledMethod(i) == "SDL_OpenAudioDevice");
        var pause = method.Body.Instructions.Single(i => CalledMethod(i) == "SDL_PauseAudioDevice");
        var obtained = (VariableDefinition)open.Previous.Previous.Operand;
        var spec = obtained.VariableType.Resolve();
        var callback = spec.Fields.Single(field => field.Name == "callback");
        var setCallback = method.Body.Instructions.Single(i => i.OpCode == OpCodes.Stfld && i.Operand == callback);
        var audio = bridge.GetType("PortMasterAudio");
        var il = method.Body.GetILProcessor();
        // SDL використовує чергу PCM, а мікшер гра викликає з керованого потоку.
        il.InsertBefore(setCallback, il.Create(OpCodes.Call, game.ImportReference(audio.Methods.Single(m => m.Name == "Configure"))));
        il.InsertBefore(setCallback, il.Create(OpCodes.Ldnull));
        il.InsertBefore(pause, il.Create(OpCodes.Ldloca, obtained));
        il.InsertBefore(pause, il.Create(OpCodes.Ldfld, spec.Fields.Single(field => field.Name == "size")));
        pause.Operand = game.ImportReference(audio.Methods.Single(m => m.Name == "Pause"));
        var calls = methods.SelectMany(m => m.Body.Instructions).Where(i => i.OpCode == OpCodes.Call).ToArray();
        foreach (var name in new[] { "SDL_LockAudioDevice", "SDL_UnlockAudioDevice" })
        {
            var replacement = game.ImportReference(audio.Methods.Single(m => m.Name == name));
            foreach (var call in calls.Where(i => CalledMethod(i) == name))
                call.Operand = replacement;
        }
        foreach (var call in calls.Where(i => CalledMethod(i) == "Exit" &&
                     ((MethodReference)i.Operand).DeclaringType.FullName == "System.Environment"))
            call.Operand = game.ImportReference(audio.Methods.Single(m => m.Name == "Exit"));

        var stop = game.ImportReference(audio.Methods.Single(m => m.Name == "Stop"));
        var entry = game.EntryPoint.Body.GetILProcessor();
        foreach (var ret in game.EntryPoint.Body.Instructions.Where(i => i.OpCode == OpCodes.Ret).ToArray())
        {
            ret.OpCode = OpCodes.Call;
            ret.Operand = stop;
            entry.InsertAfter(ret, entry.Create(OpCodes.Ret));
        }
    }
}
